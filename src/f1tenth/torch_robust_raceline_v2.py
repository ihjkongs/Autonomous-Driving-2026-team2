"""Dense-body trajectory optimization initialized from the working racing line."""
import json
import time
import numpy as np
import torch
from torch.nn import functional as F
from PIL import Image
from scipy.ndimage import distance_transform_edt

from train_clearance_rl import ROOT,MAP
from torch_robust_raceline import interpolate
from utils.racing_line import Corridor,geometry
from utils.body_clearance import RasterBodyClearance
from utils.speed_profile import speed_profile
from search_clearance_policy import write


def main(maxima=None,output=None,initial_path=None,footprint_margin=.08,correlated_slip=False):
    torch.set_num_threads(1)
    run=output or ROOT/'results/differentiable_racelines_v2_20261205';run.mkdir(parents=True,exist_ok=True)
    corridor=Corridor(MAP.parent,'Qualifying_20261201')
    initial=np.load(initial_path or ROOT/'map_datasets/qualifying_20261201/racelines/base/Qualifying_20261201.npz')['points']
    raw=np.asarray(Image.open(MAP.parent/corridor.spec['image']).convert('L'))[::-1]>128
    signed=(distance_transform_edt(raw)-distance_transform_edt(~raw))*.05-.025
    dtype=torch.float64;field=torch.tensor(signed.copy(),dtype=dtype)[None,None]
    base=torch.tensor(initial,dtype=dtype);origin=torch.tensor(corridor.origin,dtype=dtype)
    size=torch.tensor([raw.shape[1]-1,raw.shape[0]-1],dtype=dtype)
    aa,bb=torch.meshgrid(torch.tensor([-.285,0.,.285],dtype=dtype),
                        torch.tensor([-.145,0.,.145],dtype=dtype),indexing='ij')
    corners=torch.stack([aa.flatten(),bb.flatten()],1);body_geometry=RasterBodyClearance(MAP)
    start=time.monotonic()
    betas=[-.02,0.,.02] if correlated_slip else [-.10,0.,.10]
    for maximum in maxima or [1.15,1.05,.98]:
        label=f'k{maximum:g}';directory=run/label
        if (directory/'optimization.json').exists():continue
        offset=torch.nn.Parameter(torch.zeros_like(base));opt=torch.optim.Adam([offset],lr=.003)
        schedule=torch.optim.lr_scheduler.MultiStepLR(opt,[1000,2000,3000],gamma=.4)
        best=None;best_key=None
        for step in range(1,4001):
            points=base+offset;dense=interpolate(points,8)
            a=dense-torch.roll(dense,1,0);b=torch.roll(dense,-1,0)-dense
            al=torch.linalg.vector_norm(a,dim=1);bl=torch.linalg.vector_norm(b,dim=1)
            k=2*(a[:,0]*b[:,1]-a[:,1]*b[:,0])/(al*bl*torch.linalg.vector_norm(a+b,dim=1)).clamp_min(1e-12)
            tangent=torch.roll(dense,-1,0)-torch.roll(dense,1,0)
            heading=torch.atan2(tangent[:,1],tangent[:,0]);distances=[]
            for beta in betas:
                yaw=heading+beta-(.30*torch.atan(.35*k) if correlated_slip else 0.)
                cs=torch.cos(yaw)[:,None];sn=torch.sin(yaw)[:,None]
                body=dense[:,None]+torch.stack([cs*corners[:,0]-sn*corners[:,1],
                    sn*corners[:,0]+cs*corners[:,1]],-1)
                grid=2*((body-origin)/.05-.5)/size-1
                distances.append(F.grid_sample(field,grid[None],align_corners=True,padding_mode='border').reshape(-1,9))
            gaps=torch.cat(distances,1);excess=(abs(k)-maximum).clamp_min(0.);lack=(footprint_margin-gaps).clamp_min(0.)
            loss=1000*excess.max().square()+5000*excess.square().mean()+5000*lack.max().square()+5000*lack.square().mean()
            loss=loss+.02*(k.square()*bl).sum()+.01*bl.sum()+.002*offset.square().sum()
            opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_([offset],20.);opt.step();schedule.step()
            with torch.no_grad():offset.clamp_(-.5,.5)
            if step%500==0 or step==1:
                print('[Optimize]',label,step,'loss',float(loss.detach()),'peak',float(abs(k).max()),
                      'gap',float(gaps.min()),'elapsed',time.monotonic()-start,flush=True)
            if step%100==0:
                xy=dense.detach().numpy();yaw=heading.detach().numpy()
                if correlated_slip:yaw=yaw-.30*np.arctan(.35*k.detach().numpy())
                gap=min(float(body_geometry.distance(xy,yaw+beta).min()) for beta in betas)
                peak=float(abs(k).max());key=(max(0.,peak-maximum)*10+max(0.,.055-gap)*30,float(loss.detach()))
                if best_key is None or key<best_key:
                    best_key=key;best=dict(points=points.detach().numpy().copy(),peak=peak,gap=gap,step=step)
        directory.mkdir(parents=True,exist_ok=True)
        work=dict(speed_cap=8.,min_speed=1.,vgain=1.,lateral_acceleration=8.,planning_acceleration=3.,braking_deceleration=3.,curvature_window=.75)
        _,k=geometry(best['points']);_,speed,kappa=speed_profile(best['points'],np.minimum(8.,np.sqrt(8./np.maximum(abs(k),1e-6))),work)
        np.savez_compressed(directory/'Qualifying_20261201.npz',points=best.pop('points'),speed=speed,curvature=kappa)
        write(directory/'optimization.json',dict(target_maximum_curvature=maximum,**best,plant_unchanged=True,
            correlated_slip_footprint=correlated_slip,requested_grid_margin_m=footprint_margin))
        print('[RouteDone]',label,json.dumps(best),flush=True)


if __name__=='__main__':main()
