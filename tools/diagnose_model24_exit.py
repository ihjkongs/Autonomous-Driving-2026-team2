"""Read-only J-turn/straight diagnosis; counterfactual inputs are NOT rollouts."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import median_filter
import torch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.policy_input import scan_to_observation


def statistics(x):
    return dict(min=float(np.min(x)),median=float(np.median(x)),
                p95=float(np.quantile(x,.95)),max=float(np.max(x)))


def steering_metrics(times,s):
    sign=np.sign(s[abs(s)>.02])
    return dict(variation_radps=float(abs(np.diff(s)).sum()/(times[-1]-times[0])),
                reversals=int(np.sum(sign[1:]*sign[:-1]<0)),
                min_rad=float(s.min()),max_rad=float(s.max()))


def interpolate_short_missing(raw,width):
    result=raw.copy();changed=0
    for row in result:
        missing=(~np.isfinite(row))|(row>30.)
        bounds=np.flatnonzero(np.diff(np.r_[False,missing,False])!=0).reshape(-1,2)
        for a,b in bounds:
            if a==0 or b==len(row) or b-a>width:continue
            # Diagnostic hypothesis: bounded missing strip bordered by nearby
            # similar returns. Does not prove the same surface spans the gap.
            if max(row[a-1],row[b])<12. and abs(row[a-1]-row[b])<.75:
                row[a:b]=np.linspace(row[a-1],row[b],b-a+2)[1:-1]
                changed+=int(b-a)
    return result,changed


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--analysis',type=Path,required=True)
    parser.add_argument('--role',required=True,choices=['primary','comparison'])
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.analysis
    z=dict(np.load(out/'extracted.npz'));obs=np.load(out/'observations.npz')['obs']
    r=dict(np.load(out/'policy_reconstruction.npz'));info=json.loads((out/'extraction.json').read_text())
    windows=json.loads((ROOT/'reports/model24_straight35_limit8_20261207.json').read_text())[args.role]['straight_entry_windows']
    pr=z['_agent_prediction'];ids=r['scan_indices'];clock=pr[:,0];meta=info['scan_metadata']
    raw=z['ranges'][ids];angles=meta['angle_min']+np.arange(raw.shape[1])*meta['angle_increment']
    missing=(raw>meta['range_max'])|(~np.isfinite(raw));entry=np.zeros(len(pr),bool)
    for w in windows:
        lo,hi=w['bag_s'];entry|=(clock>=lo)&(clock<=hi)
    gate_terms=dict(angle=np.clip((.22-np.maximum(abs(r['desired'][:,0]),abs(r['old'][:,0])))/.1,0,1),
                    front=np.clip((obs[ids,500:580].min(1)-2.)/1.5,0,1),
                    side=np.clip((np.minimum(obs[ids,160:300].min(1),obs[ids,780:920].min(1))-.25)/.25,0,1),
                    speed=np.clip(r['old'][:,1]-1.5,0,1))
    terms={name:dict(zero_fraction=float(np.mean(v[entry]<=0)),mean=float(v[entry].mean())) for name,v in gate_terms.items()}
    headers=z['_agent_prediction_headers'];start=info['start_unix_ns']
    lookup={int(h):t for h,t in zip(z['stamp'],z['t'])}
    arrival=clock-np.array([lookup[int(h)] for h in headers])
    hist=np.array([[ids[max(0,k-j)] for j in (3,2,1,0)] for k in range(len(ids))])
    model_path=ROOT/('src/f1tenth/results/imitation/'
        '24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real/'
        'driving_policy_decel6_straight35.ts')
    torch.set_num_threads(1);mod=torch.jit.load(str(model_path),map_location='cpu').eval()
    variants={'recorded_input':r['desired'][:,0]};changed={}
    modifications={}
    for width in (8,64):
        rr,count=interpolate_short_missing(z['ranges'],width)
        xx=np.array([scan_to_observation(row,**{k:meta[k] for k in ('angle_min','angle_increment','range_min','range_max')}) for row in rr])
        modifications['missing_interp%d'%width]=xx;changed['missing_interp%d'%width]=count
    modifications['spatial_median7']=median_filter(obs,size=(1,7),mode='nearest')
    modifications['repeat_current_scan4']=obs
    for name,xx in modifications.items():
        outputs=[]
        with torch.inference_mode(),torch.jit.optimized_execution(False):
            for k in range(0,len(ids),128):
                history=np.repeat(ids[k:k+128,None],4,axis=1) if name=='repeat_current_scan4' else hist[k:k+128]
                y,_=mod.original.base.targets(torch.from_numpy(xx[history].reshape(-1,4320)))
                outputs.append(np.clip(y[:,0].numpy()*1.12,-.48,.48))
        variants[name]=np.concatenate(outputs)
    metrics={}
    for name,s in variants.items():
        rows=[]
        for w in windows:
            a,b=w['bag_s'];k=(clock>=a)&(clock<=b)
            rows.append(dict(bag_s=[a,b],**steering_metrics(clock[k],s[k])))
        metrics[name]=dict(windows=rows,mean_variation_radps=float(np.mean([x['variation_radps'] for x in rows])),
            mean_reversals=float(np.mean([x['reversals'] for x in rows])),
            mean_abs_target_change_rad=float(np.mean(abs(s[entry]-variants['recorded_input'][entry]))))
    # Actual previous commands are held fixed; this only diagnoses arithmetic.
    dt=np.r_[.025,np.clip(np.diff(headers)/1e9,.001,.1)]
    fixed={}
    for name,s in variants.items():
        gate=np.clip((.22-np.maximum(abs(s),abs(r['old'][:,0])))/.1,0,1)
        for term in ('front','side','speed'):gate*=gate_terms[term]
        filtered=r['old'][:,0]+dt/(dt+.04*gate)*(s*(1-.35*gate)-r['old'][:,0])
        value=np.clip(filtered,r['old'][:,0]-3.5*dt,r['old'][:,0]+3.5*dt)
        fixed[name]=float(np.mean(abs(value[entry]-pr[entry,1])))
    report=dict(bag=info['bag'],database_sha256=info['database_sha256'],
        policy_sha256=hashlib.sha256(model_path.read_bytes()).hexdigest(),
        active_scan_arrival_to_prediction_s=statistics(arrival),
        actual_four_frame_span_s=statistics((headers[3:]-headers[:-3])/1e9),
        gate_terms_on_straight_entries=terms,mean_gate=float(r['gate'][entry].mean()),
        mean_nominal_attenuation=float(.35*r['gate'][entry].mean()),
        out_of_range_beams=dict(active_fraction_scans=float(np.mean(missing.any(1))),
            entry_fraction_scans=float(np.mean(missing[entry].any(1))),
            entry_counts=statistics(missing[entry].sum(1)),
            entry_front90_counts=statistics(missing[entry][:,abs(angles)<np.pi/4].sum(1)),
            entry_rear_side_counts=statistics(missing[entry][:,abs(angles)>np.pi/2].sum(1))),
        diagnostic_interpolated_points=changed,fixed_input_target_metrics=metrics,
        same_previous_state_command_mean_abs_change_rad=fixed,
        limits=['No counterfactual input changes were deployed or simulated as a changed trajectory.',
                'Smoother targets do not prove improved trajectories or collision avoidance.',
                'Interpolation of unreturned beams can erase real openings; these variants are diagnostic only.',
                'Repeated-current ablation removes trained temporal cues and is not a valid replacement policy.',
                'Activation regions depend on offline map topology alignment and are estimates.'])
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    np.savez_compressed(out/'exit_diagnostic_targets.npz',t=clock,entry=entry,**variants)
    print(json.dumps(dict(gate=terms,out_of_range=report['out_of_range_beams'],metrics=metrics),indent=2),flush=True)


if __name__=='__main__':
    main()
