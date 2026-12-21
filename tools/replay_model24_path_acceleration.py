"""Audit acceleration-only candidates on accepted real scans and selected commands.

Counterfactual inference only; a changed command does not change the next scan.
Uses cached original-policy replay state and its known timestamp approximation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time
import numpy as np
import torch

ROOT=Path(__file__).resolve().parents[1]
RECORD=ROOT.parent/'drive_model24_exit_limit8_20261208_145201_analysis'
DATA=ROOT/'reports/data/model24_path_acceleration_20261208'

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--policy',type=Path,required=True);a=p.parse_args()
    torch.set_num_threads(1);m=torch.jit.load(str(a.policy),map_location='cpu').eval()
    original=m.original
    z=np.load(DATA/'recorded_evidence.npz');obs=z['obs'];indices=z['history_indices']
    u=dict(np.load(RECORD/'video_control_limits.npz'));f=dict(np.load(RECORD/'straight_gate_factors.npz'))
    memory=torch.zeros(1,1,3);rows=[];errors=[];latency=[];tic=time.monotonic()
    with torch.inference_mode(),torch.jit.optimized_execution(False):
        for i in range(len(obs)):
            dt=.025 if i==0 else (int(u['header_ns'][i])-int(u['header_ns'][i-1]))/1e9
            reset=i==0 or dt>.2
            if reset:base=torch.zeros(1,1,59);memory.zero_();previous=torch.tensor([[0.,-1.]]);dt=.025
            else:
                base=torch.from_numpy(u['hidden'][i-1])[None,None]
                selected=u['recorded_command'][i-1]
                previous=torch.tensor([[selected[0]/.48,selected[1]/4.-1.]],dtype=torch.float32)
            x=torch.from_numpy(obs[indices[i]].reshape(1,4320));seconds=torch.tensor([[dt]],dtype=torch.float32)
            start=time.perf_counter();out,state=m(x,torch.cat([base,memory],2),previous,seconds)
            latency.append(time.perf_counter()-start)
            # Independent call checks original steering and response state are
            # preserved even when the speed command changes.
            ref,rs=original(x,base,previous,seconds)
            if float(state[0,0,60])==0.:
                assert torch.equal(out,ref),'Inactive acceleration branch must preserve original bits'
            errors.append([float(abs(out[:,0]-ref[:,0]).max()),float(abs(state[:,:,:59]-rs).max())])
            memory=state[:,:,59:].clone();v=float(out[0,1]);old_v=float((previous[0,1]+1)*4)
            acceleration=3.+3.*float(state[0,0,61]);clamped_dt=np.clip(dt,.001,.1)
            assert v>=float(ref[0,1])-1e-6
            assert old_v-6*clamped_dt-2e-6<=v<=old_v+acceleration*clamped_dt+2e-6
            assert 0<=v<=8.
            rows.append([v,float(ref[0,1]),float(state[0,0,60]),float(state[0,0,61]),acceleration])
            if i%2000==0:print('Fixed-record audit',i,'/',len(obs),'elapsed',round(time.monotonic()-tic,1),flush=True)
    rows=np.array(rows);errors=np.array(errors)
    assert errors.max()==0.,errors.max(0)
    regions={}
    for name,mask in [('all',np.ones(len(rows),bool)),('lower_x2to6',f['region_lower_x2to6']),('upper_straight',f['region_upper_straight'])]:
        regions[name]=dict(frames=int(mask.sum()),extra_mode_fraction=float(rows[mask,2].mean()),
            changed_speed_fraction=float(np.mean(rows[mask,0]>rows[mask,1]+1e-6)),
            mean_speed_command_increase_mps=float((rows[mask,0]-rows[mask,1]).mean()))
    result=dict(policy=str(a.policy),policy_sha256=hashlib.sha256(a.policy.read_bytes()).hexdigest(),frames=len(rows),
        max_same_input_steering_difference_rad=float(errors[:,0].max()),max_original_state_difference=float(errors[:,1].max()),
        unchanged_global_rates=dict(normal_acceleration=3.,straight_acceleration=6.,deceleration=6.),regions=regions,
        latency_ms=dict(zip(['median','p95','p99'],map(float,np.quantile(latency,[.5,.95,.99])*1000))),
        provenance=json.loads((RECORD/'video_control_limits.json').read_text()),
        scope='Counterfactual on fixed recorded scans and selected previous commands, NOT closed-loop or physical qualification')
    path=DATA/f'{a.policy.stem}_recorded_audit.json';path.write_text(json.dumps(result,indent=2)+'\n')
    np.savez_compressed(path.with_suffix('.npz'),t=u['t'],speed_commands=rows)
    print(json.dumps({k:v for k,v in result.items() if k!='provenance'},indent=2),flush=True)

if __name__=='__main__':main()
