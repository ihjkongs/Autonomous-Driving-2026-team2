"""Measure the whole oriented car against occupied pixel squares.

This audit is separate from the simulator's collision flag. Distances are exact
for the raster geometry at each queried pose, not physical-ground-truth gaps.
"""
import json
from datetime import datetime
import hashlib

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as PlotPolygon
import numpy as np
from PIL import Image
import shapely
from shapely.geometry import box,Polygon
from shapely.ops import unary_union,nearest_points
from ruamel.yaml import YAML

from train_response_policy import ROOT,REPO
from render_real_like_expert import rectangle


def distances(states,obstacles):
    points=np.array([rectangle(s[0],s[1],s[4]) for s in states])
    return np.asarray(shapely.distance(shapely.polygons(points),obstacles))


def stats(d,t,speed):
    i=int(np.argmin(d))
    return dict(minimum_m=float(d[i]),minimum_time_s=float(t[i]),speed_at_minimum_mps=float(speed[i]),
        queried_poses=len(d),overlap_or_touch_poses=int(np.sum(d<=1e-9)),
        fraction_below_10cm=float(np.mean(d<.1)),fraction_below_15cm=float(np.mean(d<.15)),
        percentile1_m=float(np.quantile(d,.01)),median_m=float(np.median(d)))


def main():
    directory=ROOT/'video/real_like_fast_expert_20261204'
    data=np.load(directory/'simulation.npz');state=data['state'];time=data['time_s']
    map_dir=ROOT/'installation/maps/Qualifying_20261201'
    map_file=map_dir/'Qualifying_20261201_map.yaml'
    spec=YAML(typ='safe').load(map_file.read_text())
    image=np.asarray(Image.open(map_dir/spec['image']).convert('L'))[::-1]
    occupied=image<=128;ox,oy=spec['origin'][:2];res=float(spec['resolution'])
    cells=[]
    for iy,row in enumerate(occupied):
        change=np.diff(np.r_[False,row,False].astype(int))
        for x0,x1 in zip(np.flatnonzero(change==1),np.flatnonzero(change==-1)):
            cells.append(box(ox+x0*res,oy+iy*res,ox+x1*res,oy+(iy+1)*res))
    bounds=box(ox,oy,ox+image.shape[1]*res,oy+image.shape[0]*res)
    outside=box(ox-100,oy-100,ox+image.shape[1]*res+100,oy+image.shape[0]*res+100).difference(bounds)
    obstacles=unary_union(cells+[outside])
    clearance=distances(state,obstacles)
    result=stats(clearance,time,state[:,3]);i=int(np.argmin(clearance))
    result.update(seconds_below_10cm=float(np.sum(clearance<.1)*.025),
        seconds_below_15cm=float(np.sum(clearance<.15)*.025),minimum_pose=state[i].tolist(),laps=[])
    for lap in range(5):
        ids=np.flatnonzero((data['progress_laps']>=lap)&(data['progress_laps']<lap+1))
        result['laps'].append(dict(lap=lap+1,**stats(clearance[ids],time[ids],state[ids,3])))
    # Query quarter-step interpolation as an extra check between40Hz snapshots.
    # This is an interpolation, not a rerun with different physics integration.
    fractions=np.arange(4)/4
    unwrapped=state.copy();unwrapped[:,4]=np.unwrap(unwrapped[:,4])
    dense=(unwrapped[:-1,None,:]*(1-fractions[None,:,None])+
           unwrapped[1:,None,:]*fractions[None,:,None]).reshape(-1,state.shape[1])
    dense_t=(time[:-1,None]*(1-fractions[None,:])+time[1:,None]*fractions[None,:]).reshape(-1)
    dense_d=distances(dense,obstacles)
    temporal=stats(dense_d,dense_t,dense[:,3])
    final={}
    folder=ROOT/'results/response_speed_routes_20261204/final'
    for world in ['training','raw8_erpm','raw8_lidar']:
        rows=json.loads((folder/world/'race_lat6_rates3.json').read_text());audited=[]
        for row in rows:
            trace=np.asarray(row['trace']);states=np.zeros((len(trace),7))
            states[:,:2]=trace[:,1:3];states[:,3]=trace[:,4];states[:,4]=trace[:,3]
            d=distances(states,obstacles)
            audited.append(dict(seed=row['seed'],simulator_outcome=row['outcome'],**stats(d,trace[:,0],trace[:,4])))
        final[world]=dict(episodes=audited,minimum_m=min(r['minimum_m'] for r in audited),
            episodes_with_touch_or_overlap=sum(r['overlap_or_touch_poses']>0 for r in audited),
            episodes_below_10cm=sum(r['minimum_m']<.1 for r in audited))
    report=dict(at=datetime.now().astimezone().isoformat(),
        method='Distance between filled oriented0.57x0.29m body polygon and union of occupied raster cell squares; map exterior also occupied.',
        geometry=dict(length_m=.57,width_m=.29,resolution_m=res,occupied_threshold_gray=128,
            image_sha256=hashlib.sha256((map_dir/spec['image']).read_bytes()).hexdigest()),
        video_40hz=result,interpolated_160hz=temporal,final_trials_10hz=final,
        safety_margin_gate_was_not_part_of_previous_selection=True,
        physical_vehicle_validated=False,
        interpretation=['No raster-body overlap found does not establish sufficient wall margin.',
            'The40Hz video,160Hz interpolated poses and10Hz final traces have different temporal sampling.',
            'Interpolation is not an exact continuous swept-body collision certificate.',
            'Map resolution is5cm; actual map reconstruction and vehicle response errors are not bounded by this audit.',
            'The previous180-lap claim concerned simulator collision flags, not a minimum body-clearance acceptance gate.'])
    dest=REPO/'reports/fast_expert_clearance_audit_20261204.json'
    dest.write_text(json.dumps(report,indent=2)+'\n')
    fig,(ax,history)=plt.subplots(1,2,figsize=(13,5.5),layout='constrained')
    extent=[ox,ox+image.shape[1]*res,oy,oy+image.shape[0]*res]
    ax.imshow(image,origin='lower',cmap='gray',extent=extent,vmin=0,vmax=255)
    x,y,_,v,yaw=state[i,:5];corners=rectangle(x,y,yaw);body=Polygon(corners)
    ax.add_patch(PlotPolygon(corners,facecolor='#ef8b38',alpha=.6,edgecolor='#9b3119',linewidth=2))
    a,b=nearest_points(body,obstacles)
    ax.plot([a.x,b.x],[a.y,b.y],color='#c52c28',lw=3)
    ax.scatter([a.x,b.x],[a.y,b.y],color='#c52c28',s=20)
    ax.annotate(f'{clearance[i]*100:.1f}cm',xy=((a.x+b.x)/2,(a.y+b.y)/2),
        xytext=(x-.9,y+.7),color='#a51d18',fontsize=14,arrowprops=dict(arrowstyle='->',color='#a51d18'))
    ax.set_xlim(x-1.1,x+1.1);ax.set_ylim(y-1.1,y+1.1);ax.set_aspect('equal')
    ax.set_title(f'Closest body-to-wall gap: t={time[i]:.3f}s, v={v:.2f}m/s')
    ax.set_xlabel('Map x (m)');ax.set_ylabel('Map y (m)')
    history.plot(time,clearance*100,color='#217b8c',lw=1)
    history.axhline(10,color='#c96d24',ls='--',label='10cm reference')
    history.fill_between(time,0,clearance*100,where=clearance<.1,color='#df684b',alpha=.55,label='Below10cm')
    history.scatter([time[i]],[clearance[i]*100],color='#c52c28',zorder=5)
    history.set_ylim(0,max(50,float(np.quantile(clearance,.99)*100)))
    history.set_xlim(0,float(time[-1]));history.set_xlabel('Simulation time (s)');history.set_ylabel('Whole-body clearance (cm)')
    history.set_title('Five-lap recording,40Hz body geometry');history.legend();history.grid(alpha=.25)
    fig.suptitle('Collision-free flag is insufficient: wall clearance is only a few centimetres',fontsize=14)
    fig.savefig(REPO/'reports/figures/fast_expert_clearance_audit_20261204.png',dpi=170);plt.close(fig)
    print(json.dumps(dict(video=result,interpolation=temporal,worlds={k:{a:b for a,b in val.items() if a!='episodes'} for k,val in final.items()}),indent=2))


if __name__=='__main__':main()
