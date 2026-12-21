"""Offline LiDAR-to-map localization of an extracted bag; never drives a vehicle.

Mapping-run scan descriptors and a periodic temporal alignment select a corridor.
Each new scan is registered against the map; old poses only initialize the fit.
Exported poses are estimates; quality scores do not measure absolute accuracy.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import map_coordinates
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src/f1tenth_ros/f1tenth_monitor'))
from f1tenth_monitor.core import MapData, transform_points


def wrap(x):
    return (x+np.pi) % (2*np.pi)-np.pi


class Localizer:
    def __init__(self, map_yaml):
        self.map = MapData(map_yaml)

    def field(self, points, field=None, outside=1.):
        m = self.map
        xy = transform_points(points-m.origin[:2], [0, 0, -m.origin[2]])
        uv = xy/m.resolution-.5
        return map_coordinates(m.distance if field is None else field,
                               [uv[:, 1], uv[:, 0]], order=1,
                               mode='constant', cval=outside, prefilter=False)

    def refine(self, points, initial, bound=.5, yaw_bound=.35, prior_weight=.04):
        initial = np.array(initial, dtype=float)
        initial[2] = wrap(initial[2])

        def fun(p):
            residual = self.field(transform_points(points, p))
            prior = (p-initial)*np.array([prior_weight, prior_weight, prior_weight*.5])
            return np.r_[residual, prior]

        result = least_squares(fun, initial, bounds=(initial-[bound, bound, yaw_bound],
                               initial+[bound, bound, yaw_bound]), loss='soft_l1',
                               f_scale=.055, max_nfev=35,
                               ftol=1e-5, xtol=1e-5, gtol=1e-5)
        pose = result.x
        errors = self.field(transform_points(points, pose))
        return pose, dict(median_error_m=float(np.median(errors)),
                          p90_error_m=float(np.quantile(errors, .9)),
                          within_20cm=float(np.mean(errors<.2)),
                          score=float(np.mean(np.minimum(errors, .5)**2)))



def periodic_alignment(cost, speed, dt, step):
    """Offline MAP sequence with bounded progress; does not count race laps."""
    n = cost.shape[1]
    steps = np.arange(-2, max(15, int(np.ceil(1.5/step))))
    back = np.zeros(cost.shape, dtype=np.int16)
    value = cost[0].copy()
    states = np.arange(n)
    for j in range(1, len(cost)):
        expected = min(1.5, max(0., speed[j]*dt[j]))
        penalty = .04*((steps*step-expected)/.28)**2
        choices = np.array([np.roll(value,k)+p for k,p in zip(steps,penalty)])
        best = choices.argmin(0)
        back[j] = steps[best]
        value = choices[best,states]+cost[j]
        value -= value.min()
    path = np.zeros(len(cost),dtype=int)
    path[-1] = value.argmin()
    for j in range(len(cost)-1,0,-1):
        path[j-1] = (path[j]-back[j,path[j]])%n
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--analysis',type=Path,required=True)
    parser.add_argument('--map',type=Path,default=ROOT/'maps/qualifying_20261201/map.yaml')
    parser.add_argument('--reference-analysis',type=Path)
    parser.add_argument('--start',type=float)
    parser.add_argument('--stride',type=int,default=4)
    args = parser.parse_args()
    out = args.analysis
    z = dict(np.load(out/'extracted.npz'))
    info = json.loads((out/'extraction.json').read_text())
    summary = json.loads((out/'summary.json').read_text())
    mapping = json.loads((args.map.parent/'mapping_report.json').read_text())
    trajectory = args.map.parent/'trajectory.csv'
    if hashlib.sha256(trajectory.read_bytes()).hexdigest()!=mapping['sha256']['trajectory.csv']:
        raise ValueError('Reference map trajectory hash mismatch')
    reference = args.reference_analysis or ROOT.parent/(mapping['source_bag']+'_analysis')
    poses = np.load(reference/'final_graph_poses.npy')
    old_track = np.genfromtxt(trajectory,delimiter=',',names=True)
    if len(poses)!=len(old_track) or not np.allclose(poses[:,:2],
            np.c_[old_track['laser_x_m'],old_track['laser_y_m']]):
        raise ValueError('Mapping poses do not belong to this map')
    graph = json.loads((reference/'final_graph.json').read_text())
    closure = next(x for x in graph['anchor_matches'] if x['accepted'])
    route = poses[closure['a']:closure['b']].copy()
    route[:,2] = np.unwrap(route[:,2])
    s = np.r_[0.,np.cumsum(np.linalg.norm(np.diff(route[:,:2],axis=0),axis=1))]
    length = s[-1]+np.linalg.norm(route[-1,:2]-route[0,:2])
    n = int(np.ceil(length/.12)); step = length/n; ss = np.arange(n)*step
    xy = np.c_[np.interp(ss,s,route[:,0]),np.interp(ss,s,route[:,1])]
    yaw = np.interp(ss,s,route[:,2])
    features = np.c_[xy,.5*np.cos(yaw),.5*np.sin(yaw)]
    _, bins = cKDTree(features).query(np.c_[poses[:,:2],.5*np.cos(poses[:,2]),.5*np.sin(poses[:,2])])
    ref_sel = np.load(reference/'icp_odometry.npz')['sel']
    with np.load(reference/'extracted.npz') as f:
        ref_ranges = f['ranges'][ref_sel]
    desc_ref = np.log1p(np.clip(np.nan_to_num(ref_ranges,nan=12.,posinf=12.),.05,12.))[:,::8]
    start = summary['active_prediction_windows_bag_s'][0][0]-.3 if args.start is None else args.start
    selected = np.flatnonzero(z['t']>=start)[::args.stride]
    current = z['ranges'][selected]
    desc = np.log1p(np.clip(np.nan_to_num(current,nan=12.,posinf=12.),.05,12.))[:,::8]
    distance = cdist(desc,desc_ref,metric='cityblock')/desc.shape[1]
    cost = np.full((len(selected),n),1.)
    for b in range(n):
        ids = np.flatnonzero(bins==b)
        if len(ids):
            cost[:,b] = distance[:,ids].min(1)
    cost = np.minimum.reduce([np.roll(cost,k,axis=1)+abs(k)*.002 for k in range(-2,3)])
    motion = np.load(out/'lidar_motion.npy')
    times = z['t'][selected]
    speed = np.interp(times,motion[:,0],motion[:,8])
    dt = np.r_[.1,np.diff(times)]
    phase = periodic_alignment(cost,speed,dt,step)
    np.savez_compressed(out/'route_phase.npz',sel=selected,route_xy=xy,route_yaw=yaw,
                        phase=phase,phase_m=ss[phase],route_length=length,
                        cost=cost[np.arange(len(selected)),phase])
    loc = Localizer(args.map)
    meta = info['scan_metadata']
    angles = meta['angle_min']+np.arange(current.shape[1])*meta['angle_increment']
    rows = []
    local_scans = []
    for k,i in enumerate(selected):
        r = z['ranges'][i]
        v = float(np.interp(times[k],motion[:,0],motion[:,8]))
        w = float(np.interp(times[k],motion[:,0],motion[:,9]))
        if times[k]>summary['active_prediction_windows_bag_s'][-1][1]:
            v,w = 0.,0.
        scan_dt = np.arange(len(r))*meta['time_increment']-(len(r)-1)*meta['time_increment']/2
        good = np.isfinite(r)&(r>.15)&(r<12.)
        x,y = r*np.cos(angles)+.13,r*np.sin(angles)
        a = w*scan_dt
        points = np.c_[np.cos(a)*x-np.sin(a)*y+v*scan_dt-.13,
                        np.sin(a)*x+np.cos(a)*y][good][::3]
        initial = [*xy[phase[k]],yaw[phase[k]]]
        pose,q = loc.refine(points,initial,bound=.8,yaw_bound=.6,prior_weight=.5)
        base = pose[:2]-.13*np.array([np.cos(pose[2]),np.sin(pose[2])])
        accepted = q['within_20cm']>=.65 and q['median_error_m']<.10
        local_scans.append(points)
        rows.append(dict(scan_index=int(i),bag_time_s=float(times[k]),
                         laser_x_m=float(pose[0]),laser_y_m=float(pose[1]),yaw_rad=float(wrap(pose[2])),
                         base_x_m=float(base[0]),base_y_m=float(base[1]),accepted=bool(accepted),
                         route_phase_m=float(ss[phase[k]]),descriptor_error=float(cost[k,phase[k]]),
                         map_correction_m=float(np.linalg.norm(pose[:2]-initial[:2])),**q))
        if k%300==0:
            print(k,'/',len(selected),'t',round(times[k],2),pose.round(2),q,flush=True)
    with (out/'localized_trajectory.csv').open('w') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    # Ragged scans are stored in JSON by the replay exporter, not unsafe pickle.
    (out/'localized_scan_points.json').write_text(json.dumps([p.round(4).tolist() for p in local_scans],separators=(',',':')))
    report = dict(method='offline_periodic_scan_descriptor_alignment_then_robust_scan_to_map',
                  bag=info['bag'],database_sha256=info['database_sha256'],
                  reference_bag=mapping['source_bag'],reference_analysis=str(reference),
                  reference_trajectory_sha256=mapping['sha256']['trajectory.csv'],
                  map_yaml_sha256=hashlib.sha256(args.map.read_bytes()).hexdigest(),
                  map_image_sha256=loc.map.image_sha256,frames=len(rows),stride=args.stride,
                  accepted_fraction=float(np.mean([r['accepted'] for r in rows])),
                  median_endpoint_error_m=float(np.median([r['median_error_m'] for r in rows])),
                  p95_map_correction_m=float(np.quantile([r['map_correction_m'] for r in rows],.95)),
                  limits=['OFFLINE estimated poses with periodic mapping-route prior and future scans; not online AMCL or ground truth.',
                          'Reference poses initialize registration; each displayed pose is fitted to this new recording.',
                          'Assumes the same track topology and driving direction; not valid for arbitrary new maps.',
                          'Longitudinal position on parallel straight walls can be weakly observable.',
                          'Map changes, contacts, rolling-scan distortion and symmetry can bias poses even at high endpoint agreement.',
                          'Do not use frame-to-frame fitted pose changes as independent yaw/speed measurements; use local ICP for those.',
                          'A fit threshold is a display quality label, not a measured centimetre accuracy bound.'])
    (out/'localization.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__':
    main()


