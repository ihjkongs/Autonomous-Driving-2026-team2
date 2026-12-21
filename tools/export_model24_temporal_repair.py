"""Motion-compensated missing-return persistence around an unchanged Model24.

Twelve actual LiDAR scans are retained; four distinct, repaired scan frames go
to the original CNN. Current returns below29.9m are never overwritten. Restoration
requires agreeing returns in at least two other frames, in the correct frame.
"""
import argparse
import hashlib
import json
from pathlib import Path
from typing import Tuple
import torch
from torch import nn

from export_model24_exit import ExitPolicy,SOURCE


class TemporalRepair(nn.Module):
    def __init__(self,original,frames:int=12,max_age:float=.25):
        super().__init__();self.original=original;self.frames=frames;self.max_age=max_age
        angle=torch.linspace(-2.35,2.35,1080)
        self.register_buffer('cx',angle.cos());self.register_buffer('sy',angle.sin())

    @torch.jit.export
    def repair(self,scans:torch.Tensor,velocity:torch.Tensor,delta:torch.Tensor,ages:torch.Tensor):
        scans=scans.reshape(-1,self.frames,1080).clamp(0.,30.)
        omega=velocity*torch.tan(delta)/.35
        beta=.2508*delta
        repaired=[]
        for target in range(self.frames-4,self.frames):
            elapsed=ages[:,target,None]-ages
            theta=omega[:,None]*elapsed
            span=velocity[:,None]*elapsed
            dx=span*torch.cos(theta*.5+beta[:,None]);dy=span*torch.sin(theta*.5+beta[:,None])
            dx=dx+.13*(theta.cos()-1.);dy=dy+.13*theta.sin()
            px=scans*self.cx;py=scans*self.sy
            xx=px*theta.cos()[:,:,None]-py*theta.sin()[:,:,None]+dx[:,:,None]
            yy=px*theta.sin()[:,:,None]+py*theta.cos()[:,:,None]+dy[:,:,None]
            angle=torch.atan2(yy,xx);distance=(xx.square()+yy.square()).sqrt()
            index=torch.round((angle+2.35)*(1079./4.7)).long().clamp(0,1079)
            horizon=torch.where(abs(omega)>1.5,torch.full_like(omega,.12),torch.full_like(omega,self.max_age))
            valid=(scans>.08)&(scans<12.)&(abs(angle)<2.35)&(abs(elapsed)[:,:,None]<=horizon[:,None,None])
            valid[:,target,:]=False
            projected=torch.full_like(scans,30.).scatter_reduce(2,index,torch.where(valid,distance,torch.full_like(distance,30.)),reduce='amin',include_self=True)
            # One angular bin covers discretization holes in a reprojected wall.
            padded=torch.nn.functional.pad(projected,(1,1),value=30.)
            projected=torch.minimum(padded[:,:,:-2],torch.minimum(padded[:,:,1:-1],padded[:,:,2:]))
            sorted_ranges=projected.sort(dim=1).values
            count=(projected<12.).sum(1)
            middle=((count-1).clamp_min(0)//2).clamp_max(self.frames-1)
            consensus=torch.gather(sorted_ranges,1,middle[:,None,:]).squeeze(1)
            support=(abs(projected-consensus[:,None,:])<.12).sum(1)
            current=scans[:,target,:]
            use=(current>=29.9)&(count>=2)&(support>=2)&(consensus<12.)
            repaired.append(torch.where(use,consensus,current))
        return torch.stack(repaired,1)

    def forward(self,scans:torch.Tensor,hidden:torch.Tensor,previous:torch.Tensor,dt:torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        seconds=dt.reshape(-1).clamp(.001,.1);h=hidden[0,:,:59]
        ages_command=torch.cat([seconds[:,None],h[:,32:48]+seconds[:,None]],1)[:,:16]
        # Same uncertain fitted actuator model used by the exit controller.
        old_s=previous[:,0]*.48;old_v=(previous[:,1]+1.)*4.
        sh=torch.cat([old_s[:,None],h[:,:16]],1)[:,:16]
        vh=torch.cat([old_v[:,None],h[:,16:32]],1)[:,:16]
        sw=torch.softmax(-abs(ages_command-.08655)*120.,1);vw=torch.softmax(-abs(ages_command-.03740)*120.,1)
        delta=h[:,48]+((.90354*(sw*sh).sum(-1)-.02070-h[:,48])/.06128).clamp(-5.77,5.77)*seconds
        velocity=(h[:,49]+((.97623*(vw*vh).sum(-1)-.09591-h[:,49])/.26199).clamp(-5.,3.4468)*seconds).clamp(0.,8.)
        ages=torch.cat([ages_command[:,:self.frames-1].flip(1),torch.zeros_like(seconds[:,None])],1)
        repaired=self.repair(scans,velocity,delta,ages)
        count=hidden[0,:,59]+1.
        # Repeated initialization scans are not independent support frames.
        repaired=torch.where((count>=self.frames)[:,None,None],repaired,scans.reshape(-1,self.frames,1080)[:,-4:])
        action,state=self.original(repaired.reshape(-1,4320),hidden[:,:,:59],previous,dt)
        return action,torch.cat([state,count[None,:,None]],2)


class StartupEnvelope(nn.Module):
    def __init__(self,original,hidden_size:int,seconds:float):
        super().__init__();self.original=original;self.hidden_size=hidden_size;self.seconds=seconds

    def forward(self,scans:torch.Tensor,hidden:torch.Tensor,previous:torch.Tensor,dt:torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        action,state=self.original(scans,hidden[:,:,:self.hidden_size],previous,dt)
        elapsed=hidden[:,:,self.hidden_size]+dt.reshape(1,-1)
        cap=(1.5+(elapsed[0]-self.seconds).clamp_min(0.)*6.5/.5).clamp_max(8.)
        old=(previous[:,1]+1.)*4.;seconds=dt.reshape(-1).clamp(.001,.1)
        speed=torch.maximum(old-6.*seconds,torch.minimum(action[:,1],cap))
        return torch.stack([action[:,0],speed],1),torch.cat([state,elapsed[:,:,None]],2)


def export(output,blend=0.,envelope=0.,max_age=.25,cnn_file=None,startup=0.,straight_acceleration=3.):
    extra={'metadata.json':''};source=torch.jit.load(str(SOURCE),_extra_files=extra).eval()
    if cnn_file:source.base.load_state_dict(torch.jit.load(str(cnn_file)).base.state_dict())
    original=ExitPolicy(source,blend,.07,1.,0.,0.,.08,envelope,straight_acceleration).eval()
    controller=TemporalRepair(original,12,max_age).eval()
    module=torch.jit.script(StartupEnvelope(controller,60,startup).eval()) if startup else torch.jit.script(controller)
    metadata=json.loads(extra['metadata.json'])
    metadata.update(experiment='model24_temporal_return_repair',lidar_frames=12,obs_dim=12960,hidden_size=61 if startup else 60,
        cnn_input_frames=4,raw_history_frames=12,retrained=cnn_file is not None,runtime_map=False,runtime_expert=False,
        parent_policy_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),physical_vehicle_validated=False,
        temporal_repair=dict(max_age_s=max_age,turning_max_age_s=.12,agreement_m=.12,minimum_support_frames=2,
            replace='only returns >=29.9m; preserve every finite closer current return',
            method='reproject past LiDAR endpoints with command-response motion estimate; retain four distinct CNN frames'),
        experiment_parameters=dict(blend=blend,path_envelope_rad=envelope,startup_s=startup,
            neural_source_sha256=hashlib.sha256(Path(cnn_file).read_bytes()).hexdigest() if cnn_file else None,
            aligned_straight_acceleration_mps2=straight_acceleration),
        internal_command_rates=dict(steering_radps=3.5,acceleration_mps2=3.,deceleration_mps2=6.))
    output.parent.mkdir(parents=True,exist_ok=True)
    torch.jit.save(module,str(output),_extra_files={'metadata.json':json.dumps(metadata)})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--blend',type=float,default=0.);p.add_argument('--envelope',type=float,default=0.)
    p.add_argument('--max-age',type=float,default=.25)
    p.add_argument('--cnn-file',type=Path);p.add_argument('--startup',type=float,default=0.)
    p.add_argument('--straight-acceleration',type=float,default=3.)
    a=p.parse_args();export(a.output,a.blend,a.envelope,a.max_age,a.cnn_file,a.startup,a.straight_acceleration);print(a.output,flush=True)
