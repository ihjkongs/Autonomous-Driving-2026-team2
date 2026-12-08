"""Apply predictive clearance ONLY in one known qualifying-track J-turn.

Map-derived past LiDAR landmarks identify the place. No simulator pose or future
scan is an input. Place uncertainty disables this additional correction. Outside
the estimated place, both command components pass through bit exactly.
"""
import argparse
import hashlib
import json
from pathlib import Path
from typing import Tuple

import numpy as np
import torch
from torch import nn

from model26_predictive_clearance import ROOT, REFERENCE_SHA

GLOBAL = ROOT/'reports/data/model26_wall_entry_20261208/candidates/vectorized18_h35.ts'
LANDMARKS = ROOT/('src/f1tenth/results/imitation/'
    '25_map_segment_hybrid_model24_1080_270_8mps_4frames/map_landmarks.npz')
START = 36.8
END = 42.0
N = 244
HIDDEN = 315
STATE = dict(correction_active=309, confirmation_s=310, region_probability=311,
             route_phase_m=312, route_spread_m=313, descriptor_error=314)


class CornerPlace(nn.Module):
    def __init__(self, templates, length: float, start: float=START, end: float=END,
                 entry_probability: float=.95, hold_probability: float=.80):
        super().__init__()
        self.register_buffer('templates',torch.tensor(templates,dtype=torch.float32))
        index=torch.linspace(0.,1079.,136)
        self.register_buffer('left',index.floor().long())
        self.register_buffer('right',index.ceil().long())
        self.register_buffer('fraction',index-index.floor())
        self.register_buffer('bins',torch.arange(N,dtype=torch.float32))
        phase=(torch.arange(N,dtype=torch.float32)+.5)*length/N
        self.register_buffer('region',(phase>=start)&(phase<end))
        self.length=length;self.ds=length/N;self.start=start;self.end=end
        self.entry_probability=entry_probability;self.hold_probability=hold_probability

    def forward(self, scan: torch.Tensor, memory: torch.Tensor,
                travel: torch.Tensor, seconds: torch.Tensor):
        clipped=scan.clamp(.05,12.)
        descriptor=torch.log1p(clipped[:,self.left]*(1.-self.fraction)+clipped[:,self.right]*self.fraction)
        costs=abs(descriptor[:,None,None,:]-self.templates[None]).mean(-1).amin(-1)
        prior=memory[:,:244]
        prior=torch.where(prior.sum(-1,keepdim=True)>.5,prior,torch.ones_like(prior)/244.)
        source=(self.bins[None]-travel[:,None]/self.ds)%244.
        lo=source.floor().long();hi=(lo+1)%244;part=source-source.floor()
        predicted=prior.gather(1,lo)*(1.-part)+prior.gather(1,hi)*part
        predicted=.98*predicted+.01*(torch.roll(predicted,1,1)+torch.roll(predicted,-1,1))
        predicted=(1.-1e-12)*predicted+1e-12/244.
        likelihood=torch.exp(-(costs-costs.amin(-1,keepdim=True))/.2)
        belief=(predicted*likelihood).clamp_min(1e-30)
        belief=belief/belief.sum(-1,keepdim=True)
        best=belief.argmax(-1)
        offsets=(self.bins[None]-best[:,None]+122.)%244.-122.
        mean=(belief*offsets).sum(-1)
        spread=((belief*(offsets-mean[:,None]).square()).sum(-1)).sqrt()*self.ds
        phase=((best.to(mean.dtype)+mean)%244.)*self.ds
        probability=(belief*self.region[None]).sum(-1)
        error=costs.gather(1,best[:,None]).squeeze(1)
        finite=((scan>.05)&(scan<29.9)).to(scan.dtype).mean(1)
        valid=(error<.25)&(spread<1.)&(finite>.35)&(phase>=self.start)&(phase<self.end)
        enter=valid&(probability>self.entry_probability)
        ready=torch.where(enter,memory[:,245]+seconds,torch.zeros_like(seconds))
        active=valid&torch.where(memory[:,244]>.5,probability>self.hold_probability,enter&(ready>=.075))
        diagnostic=torch.stack([active.to(seconds.dtype),ready.clamp_max(1.),probability,phase,spread,error],1)
        return torch.cat([belief,diagnostic],1)


class CornerClearance(nn.Module):
    def __init__(self,guard,locator):
        super().__init__();self.guard=guard;self.locator=locator

    @torch.jit.export
    def select(self, scan: torch.Tensor, base_state: torch.Tensor,
               command: torch.Tensor, previous: torch.Tensor, dt: torch.Tensor,
               place_memory: torch.Tensor):
        seconds=dt.reshape(-1).clamp(.001,.1)
        location=self.locator(scan,place_memory,base_state[:,49]*seconds,seconds)
        active=location[:,244]>.5
        diagnostic=torch.zeros(scan.shape[0],6,dtype=scan.dtype,device=scan.device)
        result=command
        if bool(active.any()):
            corrected,diagnostic=self.guard.correct(scan,base_state,command,previous,dt)
            result=torch.where(active[:,None],corrected,command)
            diagnostic=torch.where(active[:,None],diagnostic,torch.zeros_like(diagnostic))
        return result,diagnostic,location

    def forward(self,scans: torch.Tensor,hidden: torch.Tensor,
                previous: torch.Tensor,dt: torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        action,state=self.guard.original(scans,hidden[:,:,:59],previous,dt)
        scan=scans.reshape(-1,4,1080)[:,-1].clamp(0.,30.)
        result,diagnostic,location=self.select(scan,state[0],action,previous,dt,hidden[0,:,65:])
        return result,torch.cat([state,diagnostic[None],location[None]],2)


def export(output,start=START,end=END,entry_probability=.95,hold_probability=.80):
    if not all(np.isfinite([start,end,entry_probability,hold_probability])):
        raise ValueError('Nonfinite place options')
    data=np.load(LANDMARKS);length=float(data['length'])
    if not 0<=start<end<length or not .5<hold_probability<=entry_probability<1.:
        raise ValueError('Invalid region/confidence interval')
    templates=np.empty((N,10,136),np.float32)
    for i in range(N):
        rows=data['descriptors'][data['bins']//2==i]
        if not len(rows):raise ValueError('Missing landmark bin')
        templates[i]=rows[np.arange(10)%len(rows)]
    extra={'metadata.json':''}
    guard=torch.jit.load(str(GLOBAL),map_location='cpu',_extra_files=extra).eval()
    info=json.loads(extra['metadata.json'])
    assert info['parent_policy_sha256']==REFERENCE_SHA
    place=CornerPlace(templates,length,float(start),float(end),float(entry_probability),float(hold_probability))
    module=torch.jit.script(CornerClearance(guard,place).eval())
    info.update(hidden_size=HIDDEN,experiment='model26_single_jturn_predictive_clearance',
        track_specific=True,runtime_map=True,runtime_pose_sensor=False,
        global_correction_parent_sha256=hashlib.sha256(GLOBAL.read_bytes()).hexdigest(),
        region=dict(name='J-turn before longest upper straight',reference_start_m=start,reference_end_m=end,
            reference_length_m=length,entry_probability=entry_probability,hold_probability=hold_probability,
            confirmation_s=.075,maximum_phase_spread_m=1.,maximum_descriptor_error=.25,
            identity='Causal belief over independent Dec1 past mapping-run LiDAR descriptors',
            uncertain='No additional correction; exact original Model26 command',
            landmarks_sha256=hashlib.sha256(LANDMARKS.read_bytes()).hexdigest()),
        outside_estimated_region_bit_exact_passthrough=True,
        controller_state_indices=dict(info.get('controller_state_indices',{}),**STATE),
        physical_vehicle_validated=False,simulation_candidate_only=True)
    output.parent.mkdir(parents=True,exist_ok=True)
    torch.jit.save(module,str(output),_extra_files={'metadata.json':json.dumps(info)})
    output.with_suffix('.json').write_text(json.dumps(dict(policy=str(output),sha256=hashlib.sha256(output.read_bytes()).hexdigest(),metadata=info),indent=2)+'\n')
    return info


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--start',type=float,default=START);p.add_argument('--end',type=float,default=END)
    a=p.parse_args();torch.set_num_threads(1);export(a.output,a.start,a.end);print(a.output)
