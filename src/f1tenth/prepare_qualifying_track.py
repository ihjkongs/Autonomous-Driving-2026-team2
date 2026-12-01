"""Build a simulator track from repeated, loop-aligned base_link trajectories.

Occupancy is unchanged. Chronological real laps preserve the required left route.
"""
import hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d,map_coordinates,distance_transform_edt
from scipy.signal import find_peaks
from scipy.optimize import minimize
from ruamel.yaml import YAML
ROOT=Path(__file__).resolve().parent
NAME='Qualifying_20261201'

def main():
    source=ROOT.parents[1]/'maps/qualifying_20261201'
    target=ROOT/'installation/maps'/NAME;target.mkdir(exist_ok=True)
    spec=YAML(typ='safe').load((source/'map_sim.yaml').read_text())
    image=np.array(Image.open(source/'map_sim.png').convert('L'))
    free=image[::-1]>128;res=float(spec['resolution']);origin=np.array(spec['origin'][:2])
    distance=distance_transform_edt(np.pad(free,1))[1:-1,1:-1]*res
    def clearance(p):
        uv=(p-origin)/res-.5
        return map_coordinates(distance,[uv[:,1],uv[:,0]],order=1,mode='constant',cval=0.)
    trace=np.genfromtxt(source/'trajectory.csv',delimiter=',',names=True)
    xy=np.c_[trace['base_x_m'],trace['base_y_m']];t=trace['bag_time_s']
    ref=int(np.argmin(abs(t-85.)));d=np.linalg.norm(xy-xy[ref],axis=1)
    peaks,_=find_peaks(-d,distance=220,prominence=1);peaks=[i for i in peaks if d[i]<.12]
    loops=[]
    for begin,end in zip(peaks[:-1],peaks[1:]):
        pts=xy[begin:end+1];arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
        phase=np.linspace(0,arc[-1],600,endpoint=False)
        loops.append(np.column_stack([np.interp(phase,arc,pts[:,j]) for j in range(2)]))
    points=gaussian_filter1d(np.median(np.array(loops),axis=0),1.5,axis=0,mode='wrap')
    arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(np.vstack([points,points[0]]),axis=0),axis=1))]
    spline=CubicSpline(arc,np.vstack([points,points[0]]),bc_type='periodic')
    phase=np.arange(0,arc[-1],.15);points=spline(phase)
    tangent=spline(phase,1);tangent/=np.linalg.norm(tangent,axis=1,keepdims=True)
    normal=np.c_[-tangent[:,1],tangent[:,0]]
    # Shift the successful route locally away from pixel walls, preserving its
    # ordering and limiting any shift to 0.3m (never jump to another lane).
    reference=points.copy()
    def centering(offset):
        q=reference+normal*offset[:,None]
        unsafe=np.maximum(.34-clearance(q),0.)
        first=offset-np.roll(offset,1)
        second=offset-2*np.roll(offset,1)+np.roll(offset,2)
        return 1000*(unsafe**2).sum()+.1*(offset**2).sum()+20*(first**2).sum()+10*(second**2).sum()
    centered=minimize(centering,np.zeros(len(points)),method='L-BFGS-B',bounds=[(-.3,.3)]*len(points),options={'maxiter':250,'maxfun':200000,'ftol':1e-11})
    points=reference+normal*centered.x[:,None]
    tangent=np.roll(points,-1,axis=0)-np.roll(points,1,axis=0)
    tangent/=np.linalg.norm(tangent,axis=1,keepdims=True)
    normal=np.c_[-tangent[:,1],tangent[:,0]];widths=[]
    # CSV optimizer convention: first width negative normal, second positive.
    for sign in [-1.,1.]:
        width=np.zeros(len(points));active=np.ones(len(points),dtype=bool)
        for offset in np.arange(.025,4.,.025):
            active &= clearance(points+normal*(sign*offset))>.025
            width[active]=offset
        widths.append(width)
    assert len(loops)>=3 and clearance(points).min()>.20
    np.savetxt(target/(NAME+'_centerline.csv'),np.column_stack([points,*widths]),delimiter=',',fmt='%.8f')
    Image.fromarray(image).save(target/(NAME+'_map.png'))
    spec['image']=NAME+'_map.png';spec['width']=float(np.median(np.sum(widths,axis=0)))
    with (target/(NAME+'_map.yaml')).open('w') as f:YAML().dump(spec,f)
    report=dict(name=NAME,source='maps/qualifying_20261201',source_bag='qualifying_mapping_model5_leftassist_20261201_214851',base_link_not_laser=True,loops_aggregated=len(loops),loop_time_ranges_s=[[float(t[i]),float(t[j])] for i,j in zip(peaks[:-1],peaks[1:])],reference_length_m=float(arc[-1]),reference_points=len(points),minimum_reference_clearance_m=float(clearance(points).min()),route='Median chronological successful base_link loops; no topology inferred from nearest branches.',source_sha256={f:hashlib.sha256((source/f).read_bytes()).hexdigest() for f in ['trajectory.csv','map_sim.png','map_sim.yaml']})
    (target/'provenance.json').write_text(json.dumps(report,indent=2)+'\n')
    manifest=dict(maps=[dict(name=NAME,split='train',group='qualifying_real',files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in target.glob(NAME+'*')})])
    dest=ROOT/'map_datasets/qualifying_20261201';dest.mkdir(exist_ok=True)
    (dest/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
