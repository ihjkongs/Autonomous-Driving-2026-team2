"""Observation-dependent evolutionary refinement of the trained fast Model14."""
from typing import Tuple
import json
import torch
from torch import nn


class FastClearancePolicy(nn.Module):
    def __init__(self,base):
        super().__init__();self.base=base
        for p in self.base.parameters():p.requires_grad_(False)
        self.coefficients=nn.Parameter(torch.zeros(10))

    def forward(self,scans:torch.Tensor,hidden:torch.Tensor,
                previous:torch.Tensor,dt:torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        target,aux=self.base.targets(scans)
        s=target[:,0];v=target[:,1];old=hidden[0];w=self.coefficients
        d=scans.reshape(-1,4,1080)[:,-1].clamp(0.,30.)
        left=d[:,850:950].amin(-1);right=d[:,130:230].amin(-1)
        balance=(left-right)/(left+right+.05)
        lf=d[:,640:800].amin(-1);rf=d[:,280:440].amin(-1)
        preview=(lf-rf)/(lf+rf+.05)
        approach=(1.-d[:,420:660].amin(-1)/4.).clamp(0.,1.)
        points=aux[:,:14].reshape(-1,7,2)*5.
        tangent=points[:,1]-points[:,0]
        heading=torch.atan2(tangent[:,1],tangent[:,0])
        intercept=(points[:,0,1]-torch.tan(heading.clamp(-1.,1.))*points[:,0,0]).clamp(-.6,.6)
        ds=w[0]*s+w[1]+w[2]*(s-old[:,0])+w[6]*balance+w[7]*preview+w[8]*intercept+w[9]*heading
        desired_s=(s+ds.clamp(-.15,.15)).clamp(-.48,.48)
        desired_v=(v*(1.+w[3]+w[4]*(abs(s)/.48).clamp(0.,1.)+w[5]*approach)).clamp(0.,8.)
        seconds=dt.reshape(-1).clamp(.001,.1);old_s=previous[:,0]*.48;old_v=(previous[:,1]+1.)*4.
        steering=torch.maximum(old_s-3.5*seconds,torch.minimum(old_s+3.5*seconds,desired_s))
        speed=torch.maximum(old_v-4.*seconds,torch.minimum(old_v+3.*seconds,desired_v))
        return torch.stack([steering,speed],1),torch.stack([s,v],1).unsqueeze(0)


def export_fast_clearance(actor,path):
    from algorithm.imitation.trajectory_policy import export_trajectory_policy
    metadata=export_trajectory_policy(actor,path)
    metadata.update(hidden_size=2,base_network='Model14, frozen',
        internal_state='previous raw base targets and selected command',
        optimization='CEM episodic search of10 observation-dependent correction coefficients',
        coefficients=actor.coefficients.detach().cpu().tolist(),
        deep_network_trained_in_this_refinement=False)
    module=torch.jit.load(str(path));torch.jit.save(module,str(path),_extra_files={'metadata.json':json.dumps(metadata)})
    return metadata
