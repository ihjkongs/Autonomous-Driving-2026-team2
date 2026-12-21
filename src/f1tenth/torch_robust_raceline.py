"""Differentiable dense-footprint/curvature optimization on the same fixed map."""
import json
import time

import numpy as np
import torch
from torch.nn import functional as F
from scipy.ndimage import distance_transform_edt
from PIL import Image

from train_clearance_rl import ROOT,MAP
from utils.racing_line import Corridor,geometry
from utils.speed_profile import speed_profile
from utils.body_clearance import RasterBodyClearance
from search_clearance_policy import write


def interpolate(points,factor=5):
    a=torch.roll(points,1,0);b=points;c=torch.roll(points,-1,0);d=torch.roll(points,-2,0)
    t=torch.arange(factor,dtype=points.dtype,device=points.device)[None,:,None]/factor
    curve=.5*((2*b)[:,None]+(-a+c)[:,None]*t+(2*a-5*b+4*c-d)[:,None]*t*t+
              (-a+3*b-3*c+d)[:,None]*t*t*t)
    return curve.reshape(-1,2)


def main():
    torch.set_num_threads(1);torch.manual_seed(14005)
    run=ROOT/'results/differentiable_racelines_20261205';run.mkdir(parents=True,exist_ok=True)
    corridor=Corridor(MAP.parent,'Qualifying_20261201')
    center,normal,widths=corridor.sample(.25)
    bounds=corridor.bounds(center,normal,widths,.145,.04)
    raw=np.asarray(Image.open(MAP.parent/corridor.spec['image']).convert('L'))[::-1]>128
    signed=(distance_transform_edt(raw)-distance_transform_edt(~raw))*.05-.025
    dtype=torch.float64
    field=torch.as_tensor(signed.copy(),dtype=dtype)[None,None]
    c=torch.as_tensor(center,dtype=dtype);n=torch.as_tensor(normal,dtype=dtype)
    lo=torch.as_tensor(bounds[:,0],dtype=dtype);hi=torch.as_tensor(bounds[:,1],dtype=dtype)
    origin=torch.tensor(corridor.origin,dtype=dtype);size=torch.tensor([raw.shape[1]-1,raw.shape[0]-1],dtype=dtype)
    longitudinal=torch.tensor([-.285,0.,.285],dtype=dtype)
    lateral=torch.tensor([-.145,0.,.145],dtype=dtype)
    aa,bb=torch.meshgrid(longitudinal,lateral,indexing='ij')
    corners=torch.stack([aa.flatten(),bb.flatten()],1)
    geometry_checker=RasterBodyClearance(MAP)
    start=time.monotonic()
    for maximum_curvature in [1.15,1.05,.98]:
        label=f'k{maximum_curvature:g}'
        if (run/label/'optimization.json').exists():continue
        offset=torch.nn.Parameter(torch.zeros(len(center),dtype=dtype))
        optimizer=torch.optim.Adam([offset],lr=.02)
        best=None;best_key=None
        for step in range(1,4001):
            actual=torch.maximum(lo,torch.minimum(hi,offset))
            points=c+n*actual[:,None]
            dense=interpolate(points)
            a=dense-torch.roll(dense,1,0);b=torch.roll(dense,-1,0)-dense
            al=torch.linalg.vector_norm(a,dim=1);bl=torch.linalg.vector_norm(b,dim=1)
            k=2*(a[:,0]*b[:,1]-a[:,1]*b[:,0])/(al*bl*torch.linalg.vector_norm(a+b,dim=1)).clamp_min(1e-12)
            tangent=torch.roll(dense,-1,0)-torch.roll(dense,1,0)
            tangent=tangent/torch.linalg.vector_norm(tangent,dim=1,keepdim=True)
            heading=torch.atan2(tangent[:,1],tangent[:,0])
            distances=[]
            for beta in [-.10,0.,.10]:
                yaw=heading+beta;cs=torch.cos(yaw)[:,None];sn=torch.sin(yaw)[:,None]
                body=dense[:,None,:]+torch.stack([cs*corners[:,0]-sn*corners[:,1],
                    sn*corners[:,0]+cs*corners[:,1]],-1)
                grid=2*((body-origin)/.05-.5)/size-1
                gap=F.grid_sample(field,grid[None],align_corners=True,padding_mode='border').reshape(-1,9)
                distances.append(gap)
            gaps=torch.cat(distances,1)
            excess=(abs(k)-maximum_curvature).clamp_min(0.)
            lack=(.075-gaps).clamp_min(0.)
            loss=8000*excess.square().mean()+8000*lack.square().mean()+.02*(k.square()*bl).sum()+.005*bl.sum()
            optimizer.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_([offset],5.)
            optimizer.step()
            with torch.no_grad():offset.clamp_(lo,hi)
            if step%500==0 or step==1:
                record=dict(step=step,loss=float(loss.detach()),max_curvature=float(abs(k).max()),
                    minimum_grid_clearance=float(gaps.min()),elapsed_s=time.monotonic()-start)
                print('[Optimize]',label,json.dumps(record),flush=True)
            if step%100==0:
                with torch.no_grad():
                    xy=dense.detach().numpy();yaw=heading.detach().numpy()
                full_gap=min(float(geometry_checker.distance(xy,yaw+beta).min()) for beta in [-.10,0.,.10])
                peak=float(abs(k).max())
                key=(max(0.,peak-maximum_curvature)*10+max(0.,.06-full_gap)*20,float(loss.detach()))
                if best_key is None or key<best_key:
                    best_key=key;best=dict(points=points.detach().numpy().copy(),
                        peak=peak,gap=full_gap,step=step,loss=float(loss.detach()))
        directory=run/label;directory.mkdir(parents=True,exist_ok=True)
        work=dict(speed_cap=8.,min_speed=1.,vgain=1.,lateral_acceleration=8.,
            planning_acceleration=3.,braking_deceleration=3.,curvature_window=.75)
        _,curvature=geometry(best['points'])
        _,speed,kappa=speed_profile(best['points'],np.minimum(8.,np.sqrt(8./np.maximum(abs(curvature),1e-6))),work)
        np.savez_compressed(directory/'Qualifying_20261201.npz',points=best.pop('points'),speed=speed,curvature=kappa)
        write(directory/'optimization.json',dict(target_maximum_curvature=maximum_curvature,
            dense_body_clearance_with_yaw_variation_m=best['gap'],**best,plant_unchanged=True))
        print('[RouteDone]',label,json.dumps(best),flush=True)


if __name__=='__main__':main()
