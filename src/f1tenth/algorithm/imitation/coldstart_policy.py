"""Reset-aware cold-start ramp inside a single policy; explicit structural bound.

This is not a learned neural layer. The base neural/CEM policy is unchanged.
Only elapsed time since reset is retained, with no pose/map/plant input.
"""
import json
from typing import Tuple
import torch
from torch import nn


class ColdStartPolicy(nn.Module):
    def __init__(self,base,base_hidden_size,duration,acceleration):
        super().__init__();self.base=base;self.base_hidden_size=int(base_hidden_size)
        self.duration=float(duration);self.acceleration=float(acceleration)
        if not 0.<=self.duration<=5. or not .1<=self.acceleration<=3.:raise ValueError('Invalid startup ramp')

    def forward(self,scans:torch.Tensor,hidden:torch.Tensor,previous:torch.Tensor,
                dt:torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        action,memory=self.base(scans,hidden[:,:,:self.base_hidden_size],previous,dt)
        seconds=dt.reshape(-1).clamp(.001,.1)
        elapsed=hidden[:,:,-1].reshape(-1)
        acceleration=torch.where(elapsed<self.duration,torch.full_like(elapsed,self.acceleration),torch.full_like(elapsed,3.))
        old_speed=(previous[:,1]+1.)*4.
        speed=torch.minimum(action[:,1],old_speed+acceleration*seconds)
        elapsed=(elapsed+seconds).clamp(max=self.duration+.1)
        return torch.stack([action[:,0],speed],1),torch.cat([memory,elapsed.reshape(1,-1,1)],2)


def export_coldstart(source,path,duration,acceleration):
    extra={'metadata.json':''};base=torch.jit.load(str(source),_extra_files=extra).eval()
    metadata=json.loads(extra['metadata.json']);old_size=metadata['hidden_size']
    actor=ColdStartPolicy(base,old_size,duration,acceleration).eval()
    metadata.update(hidden_size=old_size+1,internal_state='base policy memory plus elapsed time since reset',
        startup_ramp=dict(duration_s=duration,acceleration_mps2=acceleration,
            neural_layer=False,structural_command_bound=True),runtime_map=False,runtime_privileged_state=False)
    path.parent.mkdir(parents=True,exist_ok=True)
    torch.jit.save(torch.jit.script(actor),str(path),_extra_files={'metadata.json':json.dumps(metadata)})
    return metadata
