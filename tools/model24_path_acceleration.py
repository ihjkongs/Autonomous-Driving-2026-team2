"""Separate LiDAR/path acceleration permission from the frozen steering gate.

Adds positive command slew permission only. Neural weights, steering output,
pre-rate speed target and braking of the exact exit_release policy are retained.
No map, pose, future observation or simulator state is supplied at inference.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Tuple

import torch
from torch import nn

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'src/f1tenth/results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real/driving_policy_exit_release.ts'
SHA='4e389ebf9ce19b8d012f124bb5641d3e07c1a1cf7b15b885ec35486c69ddbde4'


class PathAcceleration(nn.Module):
    def __init__(self,original,heading:float=.14,bend:float=.14,margin:float=.20,
                 braking:float=3.,delay:float=.30,confirmation:float=.075,minimum_preview:float=5.,yaw_rate:float=.15):
        super().__init__();self.original=original
        self.heading=heading;self.bend=bend;self.margin=margin
        self.braking=braking;self.delay=delay;self.confirmation=confirmation
        self.minimum_preview=minimum_preview
        self.yaw_rate=yaw_rate
        self.register_buffer('fractions',torch.linspace(0.,1.,17))
        self.register_buffer('lateral',torch.tensor([-.145-margin,0.,.145+margin]))

    @torch.jit.export
    def evidence(self,scan:torch.Tensor,points:torch.Tensor,velocity:torch.Tensor,
                 selected_speed:torch.Tensor,effective:torch.Tensor,steering:torch.Tensor):
        near=points[:,4]-points[:,2];far=points[:,6]-points[:,4]
        phi=torch.atan2(near[:,1],near[:,0]);far_phi=torch.atan2(far[:,1],far[:,0])
        delta=points[:,3:]-points[:,2:-1]
        tangent=torch.atan2(delta[:,:,1],delta[:,:,0])
        changes=torch.atan2(torch.sin(tangent-phi[:,None]),torch.cos(tangent-phi[:,None]))
        # An average far tangent can hide an S bend. Every predicted segment
        # from1.2 to5m must agree, not merely the two averaged tangents.
        turn=abs(changes).amax(-1)
        # Path points are supervised at arc distances .4,.8,1.2,1.8,2.5,3.5,5m.
        # They are estimates. A bent/folded or laterally displaced prediction
        # must not be accepted as proof of a long straight.
        cross=-points[:,2,0]*torch.sin(phi)+points[:,2,1]*torch.cos(phi)
        tangent_valid=(near[:,0]>.5)&(far[:,0]>.8)&((points[:,2:,0]-points[:,1:-1,0]).amin(-1)>.10)
        tangent_valid=tangent_valid&(abs(cross)<.25)
        # Use the larger of estimated speed and selected target as a conservative
        # speed proxy, not ground truth. b=3 and tau=.30 are design assumptions,
        # not the command deceleration6 or an identified physical guarantee.
        v=torch.maximum(velocity,selected_speed).clamp(0.,8.)
        required=(v*self.delay+(v.square()-9.).clamp_min(0.)/(2.*self.braking)+.5).clamp_min(self.minimum_preview)
        # Probe the complete width of a straight continuation in the near-path
        # direction. A finite return beyond a probe supports visible free space;
        # no-return30m cannot certify it. Check all finite endpoints as well, so
        # a thin obstacle between longitudinal probe stations is not skipped.
        distance=.6+(required[:,None]-.6)*self.fractions[None,:]
        fade=(distance/1.2).clamp(0.,1.)
        offset=cross[:,None]*fade
        xx=distance[:,:,None]*torch.cos(phi)[:,None,None]-(offset[:,:,None]+self.lateral[None,None,:])*torch.sin(phi)[:,None,None]
        yy=distance[:,:,None]*torch.sin(phi)[:,None,None]+(offset[:,:,None]+self.lateral[None,None,:])*torch.cos(phi)[:,None,None]
        xx=xx-.13
        angle=torch.atan2(yy,xx);radius=torch.sqrt(xx.square()+yy.square())
        index=torch.round((angle+2.35)*(1079./4.7)).long()
        bins=(index[:,:,:,None]+torch.arange(-1,2,device=scan.device)[None,None,None,:]).clamp(0,1079)
        observed=torch.gather(scan,1,bins.reshape(scan.shape[0],-1)).reshape(scan.shape[0],17,3,3)
        finite=(observed>.05)&(observed<29.9)
        supported=finite.sum(-1)>=2
        closest=torch.where(finite,observed,torch.full_like(observed,100.)).amin(-1)
        rays_clear=(supported&(closest>radius+.08)&(abs(angle)<2.35)).all(-1).all(-1)
        x=scan*self.original.cosines+.13;y=scan*self.original.sines
        along=x*torch.cos(phi)[:,None]+y*torch.sin(phi)[:,None]
        across=-x*torch.sin(phi)[:,None]+y*torch.cos(phi)[:,None]
        center=cross[:,None]*(along/1.2).clamp(0.,1.)
        obstacle=(scan>.05)&(scan<29.9)&(along>.35)&(along<required[:,None]+.3)&(abs(across-center)<.145+self.margin)
        current_body=(scan>.05)&(scan<29.9)&(abs(x)<.29+self.margin)&(abs(y)<.145+self.margin)
        obstacle=obstacle|current_body
        endpoints_clear=~obstacle.any(-1)
        free=tangent_valid&rays_clear&endpoints_clear
        estimated_yaw=abs(v*torch.tan(effective)/.35)
        enter=free&(abs(phi)<self.heading)&(abs(turn)<self.bend)&(abs(effective)<.08)&(abs(steering)<.10)&(estimated_yaw<self.yaw_rate)&(velocity>=2.)
        keep=free&(abs(phi)<self.heading+.07)&(abs(turn)<self.bend+.07)&(abs(effective)<.14)&(abs(steering)<.16)&(estimated_yaw<self.yaw_rate+.10)&(velocity>=1.5)
        return enter,keep,phi,turn,required,free

    def forward(self,scans:torch.Tensor,hidden:torch.Tensor,previous:torch.Tensor,dt:torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        action,state=self.original(scans,hidden[:,:,:59],previous,dt)
        raw,aux=self.original.base.targets(scans)
        scan=scans.reshape(-1,4,1080)[:,-1].clamp(0.,30.)
        seconds=dt.reshape(-1).clamp(.001,.1);h=hidden[0]
        old_v=(previous[:,1]+1.)*4.
        enter,keep,_,_,_,_=self.evidence(scan,aux[:,:14].reshape(-1,7,2)*5.,state[0,:,49],old_v,state[0,:,48],action[:,0])
        ready=torch.where(enter,h[:,59]+seconds,torch.zeros_like(seconds))
        active=torch.where(h[:,60]>.5,keep,enter&(ready>=self.confirmation))
        # Actual danger/insufficient observation exits immediately: no blind
        # fixed-duration hold through a new bend or missing forward returns.
        acc_gate=torch.maximum(state[0,:,54],active.to(seconds.dtype))
        acceleration=3.+3.*acc_gate
        target=(raw[:,1]*.97).clamp(0.,8.)
        front=scan[:,527:553].amin(-1)
        safe=(6.*(front-.9).clamp_min(0.)).sqrt().clamp(0.,8.)
        target=target+torch.relu(safe-target)*state[0,:,54]
        speed=torch.maximum(old_v-6.*seconds,torch.minimum(old_v+acceleration*seconds,target))
        # Preserve the exact deployed speed whenever no meaningful additional
        # slew is granted. Re-evaluating an algebraically equivalent baseline
        # formula can differ by a float ULP and confound a long paired rollout.
        increase=active&(speed>action[:,1]+1e-5)
        speed=torch.where(increase,speed,action[:,1])
        memory=torch.stack([ready.clamp_max(1.),active.to(seconds.dtype),acc_gate],1)
        return torch.stack([action[:,0],speed],1),torch.cat([state,memory.unsqueeze(0)],2)


def export(output,heading=.14,bend=.14,margin=.20,braking=3.,delay=.30,confirmation=.075,minimum_preview=5.,yaw_rate=.15):
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==SHA
    extra={'metadata.json':''};base=torch.jit.load(str(SOURCE),map_location='cpu',_extra_files=extra).eval()
    assert base.release_fast and base.boost==1. and base.straight_acceleration==6.
    if not all(math.isfinite(v) and v>0 for v in [heading,bend,margin,braking,delay,confirmation,minimum_preview,yaw_rate]):raise ValueError('Positive finite gate parameters required')
    metadata=json.loads(extra['metadata.json'])
    metadata.update(hidden_size=62,experiment='model24_separate_path_acceleration_permission',
        parent_policy_sha256=SHA,physical_vehicle_validated=False,neural_weights_unchanged=True,
        simulation_candidate_only=True,
        acceleration_permission=dict(heading_rad=heading,bend_rad=bend,body_margin_m=margin,
            planning_braking_assumption_mps2=braking,planning_delay_assumption_s=delay,
            entry_confirmation_s=confirmation,minimum_visible_preview_m=minimum_preview,
            estimated_yaw_rate_entry_radps=yaw_rate,estimated_yaw_rate_hold_radps=yaw_rate+.10,
            rolling_speed_entry_mps=2.,rolling_speed_hold_mps=1.5,
            path_shape='Every predicted path segment from1.2m to5m agrees with the near tangent; current footprint margin checked',
            gate='max(original_speed_gate,binary_path_permission)',
            free_space='Finite-return LiDAR probes across expanded vehicle width plus all endpoint collision checks; no-return is insufficient evidence',
            role='Positive command slew only; original steering gate, pre-rate speed target and braking retained'),
        inactive_path_bit_exact_passthrough=True,
        controller_state_indices=dict(metadata['controller_state_indices'],path_entry_duration=59,path_acceleration_mode=60,acceleration_gate=61))
    output.parent.mkdir(parents=True,exist_ok=True)
    module=torch.jit.script(PathAcceleration(base,float(heading),float(bend),float(margin),float(braking),float(delay),float(confirmation),float(minimum_preview),float(yaw_rate)).eval())
    torch.jit.save(module,str(output),_extra_files={'metadata.json':json.dumps(metadata)})
    return metadata

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--heading',type=float,default=.14);p.add_argument('--bend',type=float,default=.14);p.add_argument('--margin',type=float,default=.20)
    p.add_argument('--minimum-preview',type=float,default=5.)
    a=p.parse_args();export(a.output,a.heading,a.bend,a.margin,minimum_preview=a.minimum_preview);print(a.output)
