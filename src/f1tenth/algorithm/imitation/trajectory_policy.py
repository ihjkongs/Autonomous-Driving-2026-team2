"""LiDAR-only raw-target policy with supervised trajectory/motion auxiliaries.

Maps and physical states supervise training only. At inference the CNN estimates
all auxiliary quantities from four LiDAR frames. Previous commands are used
solely by explicit3/4m/s2 and3.5rad/s rate bounds, not as an action-copy feature.
"""
import json
import math
from typing import Tuple

import torch
from torch import nn
from torch.nn import functional as F

from algorithm.imitation.lidar_policy import TemporalLidarPolicy


class TrajectoryPolicy(nn.Module):
    def __init__(self):
        super().__init__()
        base=TemporalLidarPolicy(4)
        self.encoder=nn.Sequential(*list(base.encoder.children())[:-1])
        self.auxiliary=nn.Sequential(nn.Linear(128,128),nn.SiLU(),nn.Linear(128,16))
        self.action=nn.Sequential(nn.Linear(144,128),nn.SiLU(),nn.Linear(128,2))

    @torch.jit.ignore
    def initialize(self,model8):
        state=model8.actor.state_dict()
        self.encoder.load_state_dict({k[len('encoder.'):]:v for k,v in state.items()
            if k.startswith('encoder.') and k[len('encoder.'):] in self.encoder.state_dict()})

    @torch.jit.export
    def targets(self,raw):
        scans=raw.reshape(-1,4,1080).clamp(0.,30.)
        distance=torch.log1p(F.avg_pool1d(scans,4))/math.log(31.)
        motion=((distance[:,1:]-distance[:,:-1])*10.).clamp(-1.,1.)
        feature=self.encoder(torch.cat([distance,motion],1))
        auxiliary=self.auxiliary(feature)
        logits=self.action(torch.cat([feature,auxiliary],1))
        # Train the unbounded-by-rate target, never hide errors behind clipping.
        desired=torch.stack([.55*torch.tanh(logits[:,0]),8.*torch.sigmoid(logits[:,1])],1)
        return desired,auxiliary

    def forward(self,scans:torch.Tensor,hidden:torch.Tensor,
                previous:torch.Tensor,dt:torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        desired,_=self.targets(scans)
        seconds=dt.reshape(-1).clamp(.001,.1)
        old_s=previous[:,0]*.48;old_v=(previous[:,1]+1.)*4.
        target_s=desired[:,0].clamp(-.48,.48);target_v=desired[:,1].clamp(0.,8.)
        steering=torch.maximum(old_s-3.5*seconds,torch.minimum(old_s+3.5*seconds,target_s))
        speed=torch.maximum(old_v-4.*seconds,torch.minimum(old_v+3.*seconds,target_v))
        return torch.stack([steering,speed],1),hidden


def export_trajectory_policy(actor,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    metadata=dict(format='f1tenth-recurrent-lidar-v2',lidar_frames=4,obs_dim=4320,
        rays_per_frame=1080,fov_rad=4.7,max_range_m=30.,timestep_s=.025,
        max_steer=.48,min_speed=0.,max_speed=8.,hidden_size=1,
        internal_state='previous selected command, one-element ABI placeholder; no GRU',
        frame_order='oldest_to_newest',initial_history='repeat_first_scan',
        input='raw_lidar_metres',output=['steering_angle_rad','target_speed_mps'],
        auxiliary_predictions='seven local trajectory points, vehicle speed and effective steering',
        auxiliary_ground_truth_at_runtime=False,runtime_map=False,runtime_expert=False,
        external_response_compensation=False,physical_vehicle_validated=False,
        internal_command_rates=dict(steering_radps=3.5,acceleration_mps2=3.,deceleration_mps2=4.))
    actor=actor.cpu().eval()
    torch.jit.save(torch.jit.script(actor),str(path),_extra_files={'metadata.json':json.dumps(metadata)})
    return metadata
