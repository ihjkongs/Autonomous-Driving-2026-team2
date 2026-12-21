"""Compact observation-dependent correction layer for evolutionary policy search.

Nine trainable coefficients multiply nonlinear LiDAR/base-action features.
This is a structured policy, not a claim that a new deep encoder was learned.
"""
from typing import Tuple
import torch
from torch import nn
from algorithm.imitation.clearance_policy import ClearancePolicy


class AdaptiveClearancePolicy(ClearancePolicy):
    def __init__(self):
        super().__init__()
        self.coefficients=nn.Parameter(torch.zeros(9))
        self.hidden_size=2

    def forward(self,scans:torch.Tensor,hidden:torch.Tensor,
                previous:torch.Tensor,dt:torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        _,base=self.encode(scans,previous)
        newest=scans.reshape(-1,4,1080)[:,-1].clamp(0.,30.)
        left=newest[:,850:950].amin(1);right=newest[:,130:230].amin(1)
        centering=(left-right)/(left+right+.05)
        left_front=newest[:,640:800].amin(1);right_front=newest[:,280:440].amin(1)
        preview=(left_front-right_front)/(left_front+right_front+.05)
        front=newest[:,420:660].amin(1)
        approach=(1.-front/4.).clamp(0.,1.)
        # Keep previous BASE output separately from the corrected command.
        # Otherwise lead feedback cancels the learned steady-state gain/bias.
        old_s=hidden[0,:,0];old_v=hidden[0,:,1]
        w=self.coefficients
        ds=w[0]*base[:,0]+w[1]+w[2]*(base[:,0]-old_s)+w[3]*centering+w[8]*preview
        dv=base[:,1]*(w[4]+w[5]*abs(base[:,0])/.48+w[6]*approach)+w[7]*(base[:,1]-old_v).clamp(-2.,2.)
        latent=torch.stack([torch.atanh((ds/.18).clamp(-.999,.999)),
                            torch.atanh((dv/3.).clamp(-.999,.999))],1)
        return self.apply_action(base,latent,previous,dt),base.unsqueeze(0)
