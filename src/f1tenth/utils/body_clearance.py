"""Whole-body distance to occupied raster squares, used only for scoring."""
from pathlib import Path

import numpy as np
from PIL import Image
import shapely
from shapely.geometry import box
from shapely.ops import unary_union
from ruamel.yaml import YAML


class RasterBodyClearance:
    def __init__(self,map_file,length=.57,width=.29):
        path=Path(map_file);spec=YAML(typ='safe').load(path.read_text())
        if abs(float(spec['origin'][2]))>1e-12:raise ValueError('Rotated map unsupported')
        image=np.asarray(Image.open(path.parent/spec['image']).convert('L'))[::-1]
        ox,oy=spec['origin'][:2];r=float(spec['resolution']);cells=[]
        for iy,row in enumerate(image<=128):
            edges=np.diff(np.r_[False,row,False].astype(int))
            for x0,x1 in zip(np.flatnonzero(edges==1),np.flatnonzero(edges==-1)):
                cells.append(box(ox+x0*r,oy+iy*r,ox+x1*r,oy+(iy+1)*r))
        bounds=box(ox,oy,ox+image.shape[1]*r,oy+image.shape[0]*r)
        outer=box(ox-100,oy-100,ox+image.shape[1]*r+100,oy+image.shape[0]*r+100)
        self.obstacles=unary_union(cells+[outer.difference(bounds)])
        self.corners=np.array([[length/2,width/2],[length/2,-width/2],[-length/2,-width/2],[-length/2,width/2]])

    def distance(self,xy,yaw):
        xy=np.asarray(xy);yaw=np.asarray(yaw)
        rotation=np.stack([np.cos(yaw),np.sin(yaw),-np.sin(yaw),np.cos(yaw)],-1).reshape(-1,2,2)
        points=np.matmul(self.corners[None,:,:],rotation)+xy[:,None,:]
        return np.asarray(shapely.distance(shapely.polygons(points),self.obstacles))

    def score(self,rows):
        episodes=[]
        for row in rows:
            trace=np.asarray(row['trace'])
            if len(trace)==0:continue
            d=self.distance(trace[:,1:3],trace[:,3]);i=int(np.argmin(d))
            episodes.append(dict(seed=row['seed'],outcome=row['outcome'],minimum_m=float(d[i]),
                time_at_minimum_s=float(trace[i,0]),speed_at_minimum_mps=float(trace[i,4]),
                fraction_below10cm=float(np.mean(d<.1)),fraction_below15cm=float(np.mean(d<.15)),
                overlapping_or_touching_poses=int(np.sum(d<=1e-9)),sampled_poses=len(d)))
        return dict(method='Filled oriented0.57x0.29m car against occupied5cm raster squares; map exterior occupied.',
            sampling_hz=10.,minimum_observed_m=min((e['minimum_m'] for e in episodes),default=None),
            episodes_with_overlap=sum(e['overlapping_or_touching_poses']>0 for e in episodes),
            episodes_below10cm=sum(e['minimum_m']<.1 for e in episodes),episodes=episodes,
            continuous_collision_certificate=False,physical_clearance_measured=False)
