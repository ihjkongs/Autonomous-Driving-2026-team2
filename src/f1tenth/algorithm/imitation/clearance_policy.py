"""LiDAR-only neural correction, optimized by closed-loop reinforcement learning.

The pretrained encoder is fixed, but the correction is a learned function of
observations and the previously selected command. Geometry/rewards are training
signals only. There is no runtime map, localization, expert or clearance rule.
"""
import math
from typing import Tuple

import torch
from torch import nn
from torch.nn import functional as F

from algorithm.imitation.lidar_policy import TemporalLidarPolicy


class ClearancePolicy(nn.Module):
    def __init__(self):
        super().__init__()
        base=TemporalLidarPolicy(4)
        self.encoder=nn.Sequential(*list(base.encoder.children())[:-1])
        self.base_head=base.encoder[-1]
        for p in self.encoder.parameters():p.requires_grad_(False)
        for p in self.base_head.parameters():p.requires_grad_(False)
        self.correction=nn.Sequential(nn.Linear(202,128),nn.Tanh(),
            nn.Linear(128,64),nn.Tanh(),nn.Linear(64,2))
        nn.init.zeros_(self.correction[-1].weight)
        nn.init.zeros_(self.correction[-1].bias)
        self.hidden_size=1  # Runner ABI; no recurrent hidden computation.
        self.max_speed=8.

    @torch.jit.ignore
    def initialize(self,module):
        state=module.actor.state_dict()
        self.encoder.load_state_dict({k[len('encoder.'):]:v for k,v in state.items()
            if k.startswith('encoder.') and k[len('encoder.'):] in self.encoder.state_dict()})
        self.base_head.load_state_dict({'weight':state['encoder.11.weight'],
                                       'bias':state['encoder.11.bias']})

    @torch.jit.export
    def encode(self,raw,previous):
        scans=raw.reshape(-1,4,1080).clamp(0.,30.)
        d=torch.log1p(F.avg_pool1d(scans,4))/math.log(31.)
        motion=((d[:,1:]-d[:,:-1])*10.).clamp(-1.,1.)
        feature=self.encoder(torch.cat([d,motion],1))
        # Extra conservative angular summaries keep local obstacle detail.
        sectors=torch.log1p(scans.reshape(-1,4,36,30).amin(-1))/math.log(31.)
        change=((sectors[:,-1]-sectors[:,-2])*10.).clamp(-1.,1.)
        inputs=torch.cat([feature,sectors[:,-1],change,previous],1)
        old=torch.tanh(self.base_head(feature))
        physical=torch.stack([old[:,0]*.48,1.+(old[:,1]+1.)*2.5],1)
        return inputs,physical

    @torch.jit.export
    def apply_action(self,base,latent,previous,dt):
        residual=torch.tanh(latent)
        target_s=(base[:,0]+.18*residual[:,0]).clamp(-.48,.48)
        target_v=(base[:,1]+3.*residual[:,1]).clamp(0.,8.)
        seconds=dt.reshape(-1).clamp(.001,.1)
        old_s=previous[:,0]*.48;old_v=(previous[:,1]+1.)*4.
        steering=torch.maximum(old_s-3.5*seconds,torch.minimum(old_s+3.5*seconds,target_s))
        speed=torch.maximum(old_v-4.*seconds,torch.minimum(old_v+3.*seconds,target_v))
        return torch.stack([steering,speed],1)

    def forward(self,scans:torch.Tensor,hidden:torch.Tensor,
                previous:torch.Tensor,dt:torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        feature,base=self.encode(scans,previous)
        return self.apply_action(base,self.correction(feature),previous,dt),hidden


def export_clearance_policy(actor,path):
    """Preserve the standalone runner's physical-unit interface."""
    import json
    path.parent.mkdir(parents=True,exist_ok=True)
    metadata=dict(format='f1tenth-recurrent-lidar-v2',lidar_frames=4,obs_dim=4320,
        rays_per_frame=1080,fov_rad=4.7,max_range_m=30.,timestep_s=.025,
        max_steer=.48,min_speed=0.,max_speed=8.,hidden_size=1,
        frame_order='oldest_to_newest',initial_history='repeat_first_scan',
        input='raw_lidar_metres',output=['steering_angle_rad','target_speed_mps'],
        internal_state='previous selected command; one-element hidden ABI placeholder, no GRU',
        runtime_expert=False,runtime_track_configuration=False,
        external_response_compensation=False,external_clearance_guard=False,
        learned_observation_dependent_correction=True,
        internal_command_rates=dict(steering_radps=3.5,acceleration_mps2=3.,deceleration_mps2=4.),
        physical_vehicle_validated=False)
    module=torch.jit.script(actor.cpu().eval())
    torch.jit.save(module,str(path),_extra_files={'metadata.json':json.dumps(metadata)})
    return metadata
