"""Fine LiDAR geometry plus a broad temporal context, raw-target trajectory BC."""
import json
import math
from typing import Tuple
import torch
from torch import nn
from torch.nn import functional as F
from algorithm.imitation.trajectory_policy import TrajectoryPolicy


class MultiscaleTrajectoryPolicy(nn.Module):
    def __init__(self):
        super().__init__();base=TrajectoryPolicy()
        self.encoder=base.encoder;self.auxiliary=base.auxiliary;self.action=base.action
        self.detail=nn.Sequential(nn.Conv1d(7,16,7,stride=3,padding=3),nn.SiLU(),
            nn.Conv1d(16,32,5,stride=3,padding=2),nn.SiLU(),
            nn.Conv1d(32,32,3,stride=2,padding=1),nn.SiLU(),
            nn.Flatten(),nn.Linear(32*60,128),nn.SiLU(),nn.Linear(128,64),nn.SiLU())
        self.detail_projection=nn.Linear(64,128)
        nn.init.zeros_(self.detail_projection.weight);nn.init.zeros_(self.detail_projection.bias)

    @torch.jit.ignore
    def initialize(self,source):
        self.encoder.load_state_dict(source.encoder.state_dict())
        self.auxiliary.load_state_dict(source.auxiliary.state_dict());self.action.load_state_dict(source.action.state_dict())

    @torch.jit.export
    def targets(self,raw):
        scans=raw.reshape(-1,4,1080).clamp(0.,30.)
        broad=torch.log1p(F.avg_pool1d(scans,4))/math.log(31.)
        full=torch.log1p(scans)/math.log(31.)
        f=self.encoder(torch.cat([broad,((broad[:,1:]-broad[:,:-1])*10.).clamp(-1.,1.)],1))
        detail=self.detail(torch.cat([full,((full[:,1:]-full[:,:-1])*10.).clamp(-1.,1.)],1))
        feature=f+self.detail_projection(detail)
        auxiliary=self.auxiliary(feature);logits=self.action(torch.cat([feature,auxiliary],1))
        desired=torch.stack([.55*torch.tanh(logits[:,0]),8.*torch.sigmoid(logits[:,1])],1)
        return desired,auxiliary

    def forward(self,scans:torch.Tensor,hidden:torch.Tensor,
                previous:torch.Tensor,dt:torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        desired,_=self.targets(scans);seconds=dt.reshape(-1).clamp(.001,.1)
        s=previous[:,0]*.48;v=(previous[:,1]+1.)*4.
        steering=torch.maximum(s-3.5*seconds,torch.minimum(s+3.5*seconds,desired[:,0].clamp(-.48,.48)))
        speed=torch.maximum(v-4.*seconds,torch.minimum(v+3.*seconds,desired[:,1]))
        return torch.stack([steering,speed],1),hidden


def export_multiscale(actor,path):
    from algorithm.imitation.trajectory_policy import export_trajectory_policy
    metadata=export_trajectory_policy(actor,path)
    metadata.update(lidar_spatial_branches=[1080,270],teacher='lateral-choice predictive expert on a smoother route',
        deep_network_trained=True,raw_target_supervision=True)
    module=torch.jit.load(str(path));torch.jit.save(module,str(path),_extra_files={'metadata.json':json.dumps(metadata)})
    return metadata
