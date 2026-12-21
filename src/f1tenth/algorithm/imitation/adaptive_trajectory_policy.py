"""History adaptation learns motion/response factors without privileged runtime inputs."""
import json
import math
from typing import Tuple
import torch
from torch import nn
from torch.nn import functional as F

from algorithm.imitation.trajectory_policy import TrajectoryPolicy


class AdaptiveTrajectoryPolicy(nn.Module):
    def __init__(self):
        super().__init__()
        base=TrajectoryPolicy()
        self.encoder=base.encoder;self.perception=base.auxiliary
        for p in self.encoder.parameters():p.requires_grad_(False)
        for p in self.perception.parameters():p.requires_grad_(False)
        self.memory=nn.GRU(146,128,batch_first=True)
        self.state_head=nn.Linear(128,16);self.response_head=nn.Linear(128,3)
        nn.init.zeros_(self.state_head.weight);nn.init.zeros_(self.state_head.bias)
        nn.init.zeros_(self.response_head.weight);nn.init.zeros_(self.response_head.bias)
        self.action=nn.Sequential(nn.Linear(147,128),nn.SiLU(),nn.Linear(128,2))

    @torch.jit.ignore
    def initialize(self,source):
        self.encoder.load_state_dict(source.encoder.state_dict())
        self.perception.load_state_dict(source.auxiliary.state_dict())
        weights=source.action.state_dict()
        with torch.no_grad():
            self.action[0].weight.zero_();self.action[0].weight[:,:144].copy_(weights['0.weight'])
            self.action[0].bias.copy_(weights['0.bias'])
            self.action[2].load_state_dict({'weight':weights['2.weight'],'bias':weights['2.bias']})

    @torch.jit.export
    def encode(self,raw):
        scans=raw.reshape(-1,4,1080).clamp(0.,30.)
        d=torch.log1p(F.avg_pool1d(scans,4))/math.log(31.)
        feature=self.encoder(torch.cat([d,((d[:,1:]-d[:,:-1])*10.).clamp(-1.,1.)],1))
        return torch.cat([feature,self.perception(feature)],1)

    @torch.jit.export
    def sequence(self,feature,previous,hidden):
        state,hidden=self.memory(torch.cat([feature,previous],-1),hidden)
        auxiliary=feature[...,128:]+self.state_head(state)
        factors=self.response_head(state)
        logits=self.action(torch.cat([feature[...,:128],auxiliary,factors],-1))
        desired=torch.stack([.55*torch.tanh(logits[...,0]),8.*torch.sigmoid(logits[...,1])],-1)
        return desired,auxiliary,factors,hidden

    def forward(self,scans:torch.Tensor,hidden:torch.Tensor,
                previous:torch.Tensor,dt:torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        desired,_,_,hidden=self.sequence(self.encode(scans).unsqueeze(1),previous.unsqueeze(1),hidden)
        desired=desired[:,0];seconds=dt.reshape(-1).clamp(.001,.1)
        old_s=previous[:,0]*.48;old_v=(previous[:,1]+1.)*4.
        steering=torch.maximum(old_s-3.5*seconds,torch.minimum(old_s+3.5*seconds,desired[:,0].clamp(-.48,.48)))
        speed=torch.maximum(old_v-4.*seconds,torch.minimum(old_v+3.*seconds,desired[:,1]))
        return torch.stack([steering,speed],1),hidden


def export_adaptive_trajectory(actor,path):
    from algorithm.imitation.trajectory_policy import export_trajectory_policy
    metadata=export_trajectory_policy(actor,path)
    metadata.update(hidden_size=128,internal_state='128-dimensional causal GRU and previous selected command',
        method='RMA-inspired supervised motion/response adaptation + raw-target DAgger; not original RMA RL',
        inferred_response_factors=['steering_gain','steering_bias','speed_gain'],
        privileged_response_at_runtime=False)
    module=torch.jit.load(str(path));torch.jit.save(module,str(path),_extra_files={'metadata.json':json.dumps(metadata)})
    return metadata
