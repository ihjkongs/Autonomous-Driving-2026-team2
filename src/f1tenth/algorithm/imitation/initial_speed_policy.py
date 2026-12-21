"""Explicit cold-start speed ceiling inside a frozen policy, no privileged input."""
import json
from typing import Tuple
import torch
from torch import nn

class InitialSpeedPolicy(nn.Module):
    def __init__(self,base,hidden_size,duration,speed):
        super().__init__();self.base=base;self.base_hidden_size=int(hidden_size)
        self.duration=float(duration);self.speed=float(speed)
        if not 0<=self.duration<=6 or not .1<=self.speed<=8:raise ValueError('Invalid initial speed ceiling')
    def forward(self,scans:torch.Tensor,hidden:torch.Tensor,previous:torch.Tensor,dt:torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        action,memory=self.base(scans,hidden[:,:,:self.base_hidden_size],previous,dt)
        elapsed=hidden[:,:,-1].reshape(-1);seconds=dt.reshape(-1).clamp(.001,.1)
        ceiling=torch.where(elapsed<self.duration,torch.full_like(elapsed,self.speed),torch.full_like(elapsed,8.))
        speed=torch.minimum(action[:,1],ceiling)
        elapsed=(elapsed+seconds).clamp(max=self.duration+.1)
        return torch.stack([action[:,0],speed],1),torch.cat([memory,elapsed.reshape(1,-1,1)],2)


def export_initial_speed(source,path,duration,speed):
    extra={'metadata.json':''};base=torch.jit.load(str(source),_extra_files=extra).eval();metadata=json.loads(extra['metadata.json'])
    old_size=metadata['hidden_size'];actor=InitialSpeedPolicy(base,old_size,duration,speed).eval()
    metadata.update(hidden_size=old_size+1,internal_state='base memory plus elapsed time since reset',
        cold_start_speed_ceiling=dict(duration_s=duration,speed_mps=speed,neural_layer=False,explicit_structural_rule=True),
        runtime_map=False,runtime_privileged_state=False)
    path.parent.mkdir(parents=True,exist_ok=True);torch.jit.save(torch.jit.script(actor),str(path),_extra_files={'metadata.json':json.dumps(metadata)})
    return metadata
