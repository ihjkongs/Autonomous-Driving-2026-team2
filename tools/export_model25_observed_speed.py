"""Observe end-wall closing speed in a confirmed corridor; guard speed mismatch.

Only LiDAR and selected-command history are used. No odometry/GPS/IMU, global
map or privileged simulator state. Missing or changing end-wall returns disable
the observer, rather than manufacturing a velocity measurement.
"""
import argparse
import hashlib
import json
from pathlib import Path
from typing import Tuple
import torch
from torch import nn


class ObservableSpeedGuard(nn.Module):
    def __init__(self,original):
        super().__init__();self.original=original
        self.register_buffer('offsets',torch.arange(-5,6))

    def forward(self,scans:torch.Tensor,hidden:torch.Tensor,previous:torch.Tensor,dt:torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        action,state=self.original(scans,hidden[:,:,:59],previous,dt)
        h=hidden[0];s=state[0];seconds=dt.reshape(-1).clamp(.001,.1)
        scan=scans.reshape(-1,4,1080)[:,-1]
        # Recover instantaneous corridor heading from the existing short-horizon
        # controller state: its stored heading subtracts omega*0.06s.
        phi=(s[:,52]+s[:,56]*.06).clamp(-.6,.6)
        center=torch.round((phi+2.35)*(1079./4.7)).long()
        ids=(center[:,None]+self.offsets[None,:]).clamp(0,1079)
        ranges=torch.gather(scan,1,ids)
        angle=-2.35+ids.to(scan.dtype)*(4.7/1079.)
        projected=ranges*torch.cos(angle-phi[:,None])
        distance=projected.sort(1).values[:,5]
        consistent=(ranges<29.9).sum(1)>=9
        consistent=consistent&((projected-distance[:,None]).square().mean(1).sqrt()<.20)
        consistent=consistent&(distance>1.)&(distance<25.)&(s[:,51]>.7)
        ds=torch.cat([torch.where(consistent,distance,torch.zeros_like(distance))[:,None],h[:,59:67]],1)[:,:8]
        ages=torch.cat([torch.zeros_like(seconds[:,None]),h[:,67:75]+seconds[:,None]],1)[:,:8]
        phis=torch.cat([phi[:,None],h[:,75:83]],1)[:,:8]
        observed=-(ds[:,0]-ds[:,4])/ages[:,4].clamp_min(.01)
        valid=consistent&(ds[:,4]>1.)&(ages[:,4]>.06)&(ages[:,4]<.18)
        valid=valid&(abs(phis[:,0]-phis[:,4])<.15)&(observed>.1)&(observed<10.)
        filtered=torch.where(valid,h[:,83]+seconds/(seconds+.12)*(observed-h[:,83]),h[:,83])
        confidence=(h[:,84]+torch.where(valid,seconds/.15,-seconds/.08)).clamp(0.,1.)
        # Respect a matched fitted response. The additional preview brake is
        # enabled only by persistent evidence of a larger closing speed.
        # The differenced observation averages0.1s and is filtered for0.12s.
        # Compensate only positive acceleration; retaining a high estimate while
        # braking is conservative when the real deceleration is weaker.
        positive_acceleration=((s[:,49]-h[:,49])/seconds).clamp(0.,3.5)
        closing_speed=(filtered+.17*positive_acceleration).clamp(0.,10.)
        mismatch=((closing_speed-s[:,49]-.25)/.5).clamp(0.,1.)
        guard=mismatch*confidence*valid.to(scan.dtype)*((s[:,49]-3.)/1.).clamp(0.,1.)
        at=2.7*.25
        bound=((at*at+2.8*2.8+5.4*(distance-1.4).clamp_min(0.)).sqrt()-at).clamp(0.,8.)
        speed=action[:,1]-torch.relu(action[:,1]-bound)*guard
        old=(previous[:,1]+1.)*4.
        speed=torch.maximum(old-6.*seconds,torch.minimum(old+6.*seconds,speed))
        new_state=torch.cat([s,ds,ages,phis,filtered[:,None],confidence[:,None],guard[:,None],closing_speed[:,None]],1)
        return torch.stack([action[:,0],speed],1),new_state[None]


def export(source,output):
    extra={'metadata.json':''};parent=torch.jit.load(str(source),_extra_files=extra).eval()
    metadata=json.loads(extra['metadata.json']);metadata.update(hidden_size=87,
        observable_speed_guard=dict(feature='end-wall closing distance along a confirmed corridor, four-sample0.1s difference',
            minimum_agreeing_rays=9,ray_count=11,projected_range_rmse_max_m=.2,
            observation='quality-gated LiDAR inference, not ground-speed truth',
            activation='persistent observed closing speed > fitted speed +0.25m/s',
            fallback='original candidate when observation unavailable',braking_preview_s=.25),
        controller_state_diagnostics=dict(fitted_speed_index=49,corridor_confidence_index=51,
            lidar_speed_ema_index=83,observer_confidence_index=84,braking_guard_index=85,closing_speed_index=86),
        observer_parent_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    output.parent.mkdir(parents=True,exist_ok=True)
    torch.jit.save(torch.jit.script(ObservableSpeedGuard(parent).eval()),str(output),_extra_files={'metadata.json':json.dumps(metadata)})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();export(a.source,a.output);print(a.output,flush=True)
