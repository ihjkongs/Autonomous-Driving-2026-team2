import os
from pathlib import Path
import sys,json,time
import numpy as np
from PIL import Image
sys.path.insert(0,os.environ['F1_BREEZYSLAM_PYTHON'])
import pybreezyslam
from breezyslam.sensors import Laser
root=Path(os.environ['F1_MAPPING_WORKDIR']);z=np.load(root/'extracted.npz');raw=z['ranges'];all_t=z['t'];d=np.load(root/'icp_odometry.npz');sel=d['sel'];tt=d['t'];poses=np.load(root/'final_graph_poses.npy');o=z['odom'];v=np.maximum(0,np.interp(tt,z['core'][:,0],z['core'][:,1]/3350));w=np.interp(tt,o[:,0],o[:,-1]);angles=np.linspace(-np.pi*.75,np.pi*.75,raw.shape[1]);targets=angles[::2];dt=np.arange(len(angles))*1.736111516947858e-5-.009375
mp=pybreezyslam.Map(1000,50);scan=pybreezyslam.Scan(Laser(541,40,270,8000,0,0),3);tic=time.monotonic()
for k,(i,pose) in enumerate(zip(sel,poses)):
 rr=raw[i];valid=np.isfinite(rr)&(rr>=.15)&(rr<=30);limited=np.clip(np.nan_to_num(rr,nan=8,posinf=8),.15,8);px=limited*np.cos(angles)+.13;py=limited*np.sin(angles);co=np.cos(w[k]*dt);si=np.sin(w[k]*dt);xx=co*px-si*py+v[k]*dt-.13;yy=si*px+co*py;aa=np.arctan2(yy,xx);dist=np.hypot(xx,yy);order=np.argsort(aa);a=aa[order];nearest=np.clip(np.searchsorted(a,targets),1,len(a)-1);nearest=np.where(abs(a[nearest]-targets)<abs(a[nearest-1]-targets),nearest,nearest-1);j=order[nearest];mm=np.ones(541,dtype=np.int32);hit=valid[j]&(rr[j]<8);free=valid[j]&(rr[j]>=8);mm[hit]=np.rint(dist[j[hit]]*1000).astype('int32');mm[free]=0
 scan.update(scans_mm=mm.tolist(),hole_width_mm=200,velocities=(0.,0.),scan_angles_degrees=None);pos=pybreezyslam.Position((pose[0]+25)*1000,(pose[1]+25)*1000,np.rad2deg(pose[2]));mp.update(scan,pos,30,200)
pixels=bytearray(1000*1000);mp.get(pixels);grid=np.frombuffer(pixels,dtype=np.uint8).reshape(1000,1000).copy();np.save(root/'final_grid.npy',grid);Image.fromarray(np.flipud(grid)).save(root/'final_map_full.png');print('map',len(sel),'sec',time.monotonic()-tic,flush=True)
