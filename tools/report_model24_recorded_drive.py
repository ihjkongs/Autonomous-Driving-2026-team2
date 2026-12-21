"""Build a factual trial comparison, plots and a self-contained LiDAR replay."""
import argparse
import base64
from collections import Counter
import csv
import io
import json
from pathlib import Path
import sys

import numpy as np
from scipy.signal import find_peaks
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/f1tenth_ros/f1tenth_monitor'))
from f1tenth_monitor.core import MapData


def groups(mask):
    return np.flatnonzero(np.diff(np.r_[False,mask,False])!=0).reshape(-1,2)


def metric(t,steer):
    sign = np.sign(steer[abs(steer)>.02])
    return dict(min_rad=float(steer.min()),max_rad=float(steer.max()),
                reversals_over_0p02rad=int(np.sum(sign[1:]*sign[:-1]<0)),
                variation_radps=float(abs(np.diff(steer)).sum()/max(.001,t[-1]-t[0])))


def load(path):
    z = dict(np.load(path/'extracted.npz'))
    rec = dict(np.load(path/'policy_reconstruction.npz'))
    phase = dict(np.load(path/'route_phase.npz'))
    with (path/'localized_trajectory.csv').open() as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        for k,v in list(row.items()):
            row[k] = v=='True' if k=='accepted' else float(v)
    return dict(path=path,z=z,rec=rec,phase=phase,rows=rows,
                info=json.loads((path/'extraction.json').read_text()),
                summary=json.loads((path/'summary.json').read_text()),
                local=json.loads((path/'localization.json').read_text()),
                reconstruction=json.loads((path/'policy_reconstruction.json').read_text()),
                motion=np.load(path/'lidar_motion.npy'),
                observation=dict(np.load(path/'observations.npz')))


def inspect(run):
    z,rec,phase = run['z'],run['rec'],run['phase']
    pr=z['_agent_prediction']; core=z['core']; clock=z['t'][phase['sel']]
    xy=phase['route_xy'][phase['phase']]; yaw=phase['route_yaw'][phase['phase']]
    entry=(xy[:,0]>10)&(xy[:,0]<16)&(xy[:,1]>0)&(np.cos(yaw)<-.85)
    windows=[]
    for a,b in groups(entry):
        lo,hi=clock[a],clock[b-1]
        k=(pr[:,0]>=lo)&(pr[:,0]<=hi)
        if k.sum()<5:continue
        raw=rec['desired'][k,0]; applied=pr[k,1]; gate=rec['gate'][k]
        m=run['motion']; m=m[(m[:,0]>=lo)&(m[:,0]<=hi)&(m[:,5]<.04)&(m[:,7]<40)]
        windows.append(dict(bag_s=[float(lo),float(hi)],
            cnn_raw_steering=metric(pr[k,0],rec['raw'][k,0]),
            desired_before_bounds=metric(pr[k,0],raw),published=metric(pr[k,0],applied),
            gate_off_fraction=float(np.mean(gate<=0)),mean_gate=float(np.mean(gate)),
            raw_abs_over_0p22_fraction=float(np.mean(abs(raw)>=.22)),
            speed_command_minmax_mps=[float(pr[k,2].min()),float(pr[k,2].max())],
            local_icp_yaw_minmax_radps=[float(m[:,9].min()),float(m[:,9].max())] if len(m) else None))
    angle=run['info']['scan_metadata']['angle_min']+np.arange(z['ranges'].shape[1])*run['info']['scan_metadata']['angle_increment']
    rr=z['ranges'][phase['sel']]
    valid=np.isfinite(rr)&(rr>=.02)&(rr<30.)
    near=np.nanquantile(np.where(valid,rr,np.nan)[:,abs(angle)<np.pi/3],.02,axis=1)
    jmask=(xy[:,0]>14.5)&(xy[:,1]>-3.9)&(xy[:,1]<.6)
    candidates,_=find_peaks(-np.where(jmask,near,2.),distance=50,prominence=.02)
    selected=sorted(candidates,key=lambda i:near[i])[:4]
    events=[]
    for i in selected:
        t=float(clock[i]); pi=int(np.argmin(abs(pr[:,0]-t)))
        ci=int(np.argmin(abs(core[:,0]-t)))
        events.append(dict(bag_s=t,forward_120deg_range_p02_m=float(near[i]),
            map_estimate=[run['rows'][i]['base_x_m'],run['rows'][i]['base_y_m']],
            accepted_fit=run['rows'][i]['accepted'],
            command_speed_mps=float(pr[pi,2]),steering_rad=float(pr[pi,1]),
            erpm3350_mps=float(core[ci,8]/3350),motor_current_a=float(core[ci,3]),
            label='proximity candidate, not an impact timestamp'))
    crossings=np.flatnonzero(np.diff(phase['phase_m'])<-float(phase['route_length'])/2)+1
    gates=clock[crossings]
    active=run['summary']['active_prediction_windows_bag_s']
    ci=np.logical_or.reduce([(core[:,0]>=a)&(core[:,0]<=b) for a,b in active])
    counts=Counter(map(tuple,core[ci,1:]))
    mean_speed=run['summary']['statistics']['final_speed']['mean']
    dt=np.diff(pr[:,0])
    return dict(source=run['info']['bag'],summary=run['summary'],
        longest_straight_entry_region=dict(reference_map_x_m=[10.,16.],reference_heading='west',
            note='Corridor/phase identified using offline temporal alignment, not independent ground truth.'),
        straight_entry_windows=windows,jturn_proximity_candidates=events,
        inferred_reference_gate_crossings_bag_s=gates.tolist(),
        inferred_reference_gate_intervals_s=np.diff(gates).tolist(),
        inferred_reference_gate_mean_s=float(np.mean(np.diff(gates))),
        longest_identical_active_core_state_repeats=int(counts.most_common(1)[0][1]),
        prediction_gap_max_s=float(dt.max()),mean_command_mps=mean_speed,
        localization=run['local'],policy_reconstruction=run['reconstruction'])


def response_fit(run):
    m=run['motion'];pr=run['z']['_agent_prediction']
    good=(m[:,5]<.04)&(m[:,7]<40)&(m[:,8]>2)&(m[:,8]<6.5)&(abs(m[:,9])<4)
    m=m[good];best=None;zero=None
    delays=np.arange(0.,.351,.005)
    commands=np.array([np.interp(m[:,0]-delay,pr[:,0],pr[:,1]) for delay in delays])
    # Keep identical samples for every delay hypothesis.
    keep=np.all(abs(commands)<.3,axis=0)
    for delay,steer in zip(delays,commands):
        x=m[keep,8]*np.tan(steer[keep])/.35;y=m[keep,9]
        gain=float(x@y/max(1e-9,x@x));rmse=float(np.sqrt(np.mean((gain*x-y)**2)))
        item=dict(delay_s=float(delay),gain=gain,yaw_rmse_radps=rmse,samples=int(keep.sum()))
        if zero is None:zero=item
        if best is None or rmse<best['yaw_rmse_radps']:best=item
    return dict(best=best,zero_delay_fit=zero,
        note='Exploratory closed-loop fit to undeskewed local LiDAR ICP at scan midpoint, using identical samples for every delay. Not a servo latency measurement or calibrated steering ratio; omitted dynamics and scan distortion confound interpretation.')


def export_run(run,cap,report):
    z,rec,phase=run['z'],run['rec'],run['phase']
    pr=z['_agent_prediction'];core=z['core'];drive=z['_drive']
    points=json.loads((run['path']/'localized_scan_points.json').read_text())
    packed=[];frames=[];offset=0
    for row,pp in zip(run['rows'],points):
        t=row['bag_time_s'];p=np.asarray(pp)
        pi=int(np.clip(np.searchsorted(pr[:,0],t,side='right')-1,0,len(pr)-1))
        ci=int(np.clip(np.searchsorted(core[:,0],t,side='right')-1,0,len(core)-1))
        di=int(np.clip(np.searchsorted(drive[:,0],t,side='right')-1,0,len(drive)-1))
        mm=run['motion'];mi=int(np.argmin(abs(mm[:,0]-t)))
        goodmotion=abs(mm[mi,0]-t)<.2 and mm[mi,5]<.04 and mm[mi,7]<40
        # Past-value telemetry is displayed only when a source sample is fresh.
        command=drive[di,1:].tolist() if 0<=t-drive[di,0]<.15 else [None,None]
        vehicle=(core[ci,[8,3,4,9,-1]]*np.array([1/3350,1,1,1,1])).tolist() if 0<=t-core[ci,0]<.15 else [None]*5
        prediction=pr[pi,1:].tolist() if 0<=t-pr[pi,0]<.15 else [None,None]
        f=dict(t=round(t,4),pose=[round(row[k],4) for k in ('base_x_m','base_y_m','yaw_rad')],
            laser=[round(row[k],4) for k in ('laser_x_m','laser_y_m','yaw_rad')],
            ok=row['accepted'],fit=round(row['within_20cm'],3),error=round(row['median_error_m'],3),
            command=command,prediction=prediction,vehicle=vehicle,
            desired=np.round(rec['desired'][pi],4).tolist(),gate=round(float(rec['gate'][pi]),3),
            yaw_rate=round(float(mm[mi,9]),3) if goodmotion else None,
            motion_speed=round(float(mm[mi,8]),3) if goodmotion else None,
            start=offset,count=len(p))
        frames.append(f);packed.append(np.rint(p*1000).astype('<i2'));offset+=len(p)
    payload=base64.b64encode(np.concatenate(packed).tobytes()).decode('ascii')
    raw_ranges=z['ranges'][phase['sel']]
    valid=np.isfinite(raw_ranges)&(raw_ranges>=.02)&(raw_ranges<30.)
    raw_mm=np.where(valid,np.rint(np.clip(raw_ranges,0,30)*1000),65535).astype('<u2')
    marks=[dict(t=w['bag_s'][0],label='직선 초입 %d'%(j+1)) for j,w in enumerate(report['straight_entry_windows'])]
    marks += [dict(t=e['bag_s']-1.,label='J턴 근접 후보 %d'%(j+1)) for j,e in enumerate(report['jturn_proximity_candidates'][:2])]
    return dict(name='상한 %d m/s'%cap,cap=cap,bag=run['info']['bag'],start_ns=run['info']['start_unix_ns'],
        frames=frames,points=payload,ranges=base64.b64encode(raw_mm.tobytes()).decode('ascii'),
        ray_count=raw_ranges.shape[1],scan_metadata=run['info']['scan_metadata'],bookmarks=marks,report=report,
        chart=dict(t=np.round(pr[:,0],4).tolist(),steer=np.round(pr[:,1],4).tolist(),
                   desired=np.round(rec['desired'][:,0],4).tolist(),speed=np.round(pr[:,2],3).tolist(),
                   desired_speed=np.round(rec['desired'][:,1],3).tolist(),gate=np.round(rec['gate'],3).tolist(),
                   core_t=np.round(core[:,0],4).tolist(),rotation=np.round(core[:,8]/3350,3).tolist(),
                   motion_t=np.round(run['motion'][:,0],4).tolist(),yaw=np.round(run['motion'][:,9],3).tolist()))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit8',type=Path,required=True)
    parser.add_argument('--limit6',type=Path,required=True)
    args=parser.parse_args()
    eight,six=load(args.limit8),load(args.limit6)
    report8,report6=inspect(eight),inspect(six)
    report8['exploratory_response_fit']=response_fit(eight)
    report=dict(date='2026-12-07',primary=report8,comparison=report6,
        plotted_target_transformation=dict(steering='clip(1.12 * raw CNN steering, -0.48, +0.48)',
            speed='clip(0.97 * raw CNN speed, 0, 8)',
            note='Existing Model24 base multipliers are included. Red curves precede straight35 damping and command rate bounds, not raw layer outputs.'),
        user_observations=dict(limit8='One reported contact in J-turn before longest straight; continued driving.',
                               limit6='Normal start, unchanged straight wobble, one contact in wobble section.'),
        interpretation=['Command chain matches; no recorded VESC fault codes or runtime inference timeouts in either active run.',
                        'CNN desired steering already alternates and can exceed 0.22rad in straight entry; straight-only correction then gates off.',
                        '35 percent is the maximum gated attenuation, not constant steering reduction.',
                        'Delayed/continued physical yaw during steering reversal is compatible with feedback overcorrection; exact mechanical cause is not identifiable.',
                        'Increasing speed cap from6 to8 was rarely binding; the policy mainly selected lower targets.',
                        'J-turn contact timestamp cannot be proven from range minima alone; proximity candidates are bookmarked.'],
        limitations=['No measured wheel angle, IMU yaw or independent ground truth trajectory.',
                     'No-contact success cannot be claimed: user reported contacts in both runs.',
                     'Offline map localization uses mapping-route topology and future samples; approximately90 percent fit acceptance is not90 percent absolute position accuracy.',
                     'Observed command/ERPM comparison is not a controlled proof of speed-cap causality.',
                     'Reference-gate timing is inferred from offline localization, not an official lap timer.'])
    report_path=ROOT/'reports/model24_straight35_limit8_20261207.json'
    report_path.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    # Static engineering figure, shared by the replay and the report.
    m=MapData(ROOT/'maps/qualifying_20261201/map.yaml')
    fig=plt.figure(figsize=(16,12));gs=fig.add_gridspec(4,2)
    ax=fig.add_subplot(gs[0,:]);extent=[m.origin[0],m.origin[0]+m.width*m.resolution,m.origin[1],m.origin[1]+m.height*m.resolution]
    ax.imshow(Image.open(ROOT/'maps/qualifying_20261201/map.pgm'),extent=extent,cmap='gray',vmin=0,vmax=255)
    rows=eight['rows'];x=np.array([r['base_x_m'] for r in rows]);y=np.array([r['base_y_m'] for r in rows]);ok=np.array([r['accepted'] for r in rows])
    ax.scatter(x[ok],y[ok],s=2,c='#2458a6',alpha=.5,label='Offline fitted poses');ax.scatter(x[~ok],y[~ok],s=4,c='#d97706',label='Uncertain fit')
    ax.set_aspect('equal');ax.set_title('Recorded Model24 straight35, cap8 | estimated map alignment, not ground truth');ax.legend(fontsize=8)
    pr=eight['z']['_agent_prediction'];r=eight['rec'];c=eight['z']['core'];motion=eight['motion']
    candidate=report8['jturn_proximity_candidates'][0]['bag_s']
    for col,(lo,hi,title) in enumerate([(78.7,81.8,'Longest-straight entry example'),(candidate-1.4,candidate+1.,'Closest J-turn candidate (not proven impact time)')]):
        k=(pr[:,0]>=lo)&(pr[:,0]<=hi)
        a=fig.add_subplot(gs[1,col]);a.plot(pr[k,0],r['desired'][k,0],label='CNN target before bounds',c='#c74440');a.plot(pr[k,0],pr[k,1],label='Published steer',c='#225bb5');a.axhline(.22,c='gray',ls=':',lw=.7);a.axhline(-.22,c='gray',ls=':',lw=.7);a.set_title(title);a.set_ylabel('Steer (rad)');a.legend(fontsize=7)
        a=fig.add_subplot(gs[2,col]);a.plot(pr[k,0],r['gate'][k],label='Straight gate 0..1',c='#8b5cf6');mm=motion[(motion[:,0]>=lo)&(motion[:,0]<=hi)&(motion[:,5]<.04)&(motion[:,7]<40)];a.plot(mm[:,0],mm[:,9],label='Local ICP yaw (rad/s)',c='#099f8d');a.set_ylabel('Gate / yaw');a.legend(fontsize=7)
        a=fig.add_subplot(gs[3,col]);ck=(c[:,0]>=lo)&(c[:,0]<=hi);a.plot(pr[k,0],pr[k,2],label='Speed command',c='#225bb5');a.plot(pr[k,0],r['desired'][k,1],label='NN speed target',c='#e38d25',alpha=.6);a.plot(c[ck,0],c[ck,8]/3350,label='ERPM/3350',c='#099f8d');a.set_xlabel('Bag seconds');a.set_ylabel('Speed (m/s)');a.legend(fontsize=7)
    for a in fig.axes:a.grid(alpha=.2)
    fig.tight_layout();figure=ROOT/'reports/figures/model24_straight35_limit8_20261207.png';fig.savefig(figure,dpi=150);plt.close(fig)
    dest=ROOT/'docs/model24_drive_replay_20261207';dest.mkdir(parents=True,exist_ok=True)
    buffer=io.BytesIO();Image.open(ROOT/'maps/qualifying_20261201/map.pgm').save(buffer,format='PNG')
    data=dict(map=dict(**m.metadata,png=base64.b64encode(buffer.getvalue()).decode('ascii')),
        runs=[export_run(eight,8,report8),export_run(six,6,report6)])
    template=(ROOT/'tools/templates/recorded_drive.html').read_text()
    payload=json.dumps(data,separators=(',',':'),ensure_ascii=False,allow_nan=False).replace('<','\\u003c')
    (dest/'index.html').write_text(template.replace('__REPLAY_DATA__',payload))
    print(json.dumps(dict(report=str(report_path),figure=str(figure),replay=str(dest/'index.html'),
        cap8_straight=report8['straight_entry_windows'][0],jturn=report8['jturn_proximity_candidates'][0],
        gate_intervals=report8['inferred_reference_gate_intervals_s'],
        response_fit=report8['exploratory_response_fit']),indent=2),flush=True)


if __name__=='__main__':
    main()
