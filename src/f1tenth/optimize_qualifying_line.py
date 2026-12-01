"""Qualifying-only dense spline refinement; retain curvature and footprint gates."""
import json,shutil
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import minimize
from train_small_map_policy import configuration
from utils.expert_config import ROOT
from utils.racing_line import Corridor,objective,envelope_time,geometry
from utils.speed_profile import speed_profile

def main():
    args=configuration(ROOT/'configs/experiment_qualifying_6mps.yaml');work=args.expert_parameters
    c=Corridor(ROOT/'installation/maps/Qualifying_20261201','Qualifying_20261201');center,normal,widths=c.sample(.4)
    bounds=c.bounds(center,normal,widths,args.width/2,.08);limit=np.tan(args.max_steer*.96)/(args.length_f+args.length_r)
    settings=tuple(work[k] for k in ['lateral_acceleration','planning_acceleration','braking_deceleration','speed_cap','curvature_window'])
    zero=np.zeros(len(center));first=minimize(objective,zero,args=(center,normal,0,*settings,limit),method='L-BFGS-B',bounds=bounds,options={'maxiter':400,'maxfun':100000,'eps':1e-5,'ftol':1e-11})
    print('point stage',first.fun,flush=True)
    def measurements(offset):
        p=center+normal*offset[:,None];closed=np.vstack([p,p[0]]);arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(closed,axis=0),axis=1))];spl=CubicSpline(arc,closed,bc_type='periodic');s=np.unique(np.r_[arc[:-1],np.linspace(0,arc[-1],int(arc[-1]/.05),endpoint=False)]);q=spl(s);d=spl(s,1);dd=spl(s,2);k=np.abs(d[:,0]*dd[:,1]-d[:,1]*dd[:,0])/np.linalg.norm(d,axis=1)**3;t=d/np.linalg.norm(d,axis=1,keepdims=True);n=np.c_[-t[:,1],t[:,0]]
        corners=np.concatenate([q+t*l+n*w for l in np.linspace(-args.length/2,args.length/2,5) for w in [-args.width/2,0.,args.width/2]])
        return p,k,c.clearance(corners)
    def cost(offset):
        p,k,wall=measurements(offset)
        return np.mean(k*k)+20000*np.mean(np.maximum(k-limit,0.)**2)+60000*np.mean(np.maximum(.105-wall,0.)**2)+.002*np.sum(np.linalg.norm(np.roll(p,-1,axis=0)-p,axis=1))
    refined=minimize(cost,first.x,method='L-BFGS-B',bounds=bounds,options={'maxiter':650,'maxfun':150000,'eps':1e-5,'ftol':1e-12,'maxls':40})
    points,k,wall=measurements(refined.x);actualwall=c.footprint_clearance(points,args.length,args.width)
    print('dense stage',refined.message,'peak',k.max(),'wall',actualwall,flush=True)
    report=dict(method='Bounded minimum-curvature followed by dense-spline curvature/footprint refinement. Local optimum only.',optimizer_success=bool(refined.success),message=str(refined.message),max_curvature=float(k.max()),curvature_limit=float(limit),minimum_footprint_clearance_m=actualwall,estimated_lap_s=float(envelope_time(points,*settings)),center_estimated_lap_s=float(envelope_time(center,*settings)))
    dest=ROOT/'results/racelines/qualifying_20261201_dense';dest.mkdir(exist_ok=True)
    (dest/'optimization.json').write_text(json.dumps(report,indent=2)+'\n')
    # Independently evaluate on a finer grid before accepting.
    close=np.vstack([points,points[0]]);arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(close,axis=0),axis=1))];spl=CubicSpline(arc,close,bc_type='periodic');s=np.arange(0,arc[-1],.01);d=spl(s,1);dd=spl(s,2);peak=np.max(abs(d[:,0]*dd[:,1]-d[:,1]*dd[:,0])/np.linalg.norm(d,axis=1)**3)
    np.savez_compressed(dest/'candidate.npz',points=points,offset=refined.x)
    print('independent fine curvature',peak,flush=True)
    if peak>limit*1.01 or actualwall<.06:raise RuntimeError('Dense path failed existing acceptance gates')
    _,curvature=geometry(points);_,speed,kappa=speed_profile(points,np.minimum(8.,np.sqrt(work['lateral_acceleration']/np.maximum(abs(curvature),1e-6))),work)
    np.savez_compressed(dest/'Qualifying_20261201.npz',points=points,speed=speed,offset=refined.x,curvature=kappa)
    published=ROOT/'map_datasets/qualifying_20261201/racelines';published.mkdir(exist_ok=True)
    base_dir=published/'base';base_dir.mkdir(exist_ok=True)
    shutil.copy2(dest/'Qualifying_20261201.npz',base_dir/'Qualifying_20261201.npz')
    shutil.copy2(dest/'optimization.json',published/'optimization.json')
    for lateral in [3.,4.,5.,5.3,6.,6.5]:
        work_variant=dict(work,lateral_acceleration=lateral)
        _,v,kappa=speed_profile(points,np.minimum(6.,np.sqrt(lateral/np.maximum(abs(curvature),1e-6))),work_variant)
        variant=published/('lat'+str(lateral).replace('.','p'));variant.mkdir(exist_ok=True)
        np.savez_compressed(variant/'Qualifying_20261201.npz',points=points,speed=v,curvature=kappa)
    print(json.dumps(report),flush=True)
if __name__=='__main__':main()
