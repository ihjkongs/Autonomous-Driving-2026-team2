import sys
from pathlib import Path
from typing import Tuple
import numpy as np
import torch
from torch import nn

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from export_model25_observed_speed import ObservableSpeedGuard


class KnownResponse(nn.Module):
    def __init__(self,velocity:float):super().__init__();self.velocity=velocity
    def forward(self,scans:torch.Tensor,hidden:torch.Tensor,previous:torch.Tensor,dt:torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        state=hidden.clone();state[0,:,49]=self.velocity;state[0,:,51]=1.
        return torch.tensor([[0.,7.]]),state


def corridor(distance):
    a=np.linspace(-2.35,2.35,1080)
    wall=.8/np.maximum(abs(np.sin(a)),1e-8)
    front=np.where(np.cos(a)>0,distance/np.maximum(np.cos(a),1e-8),30.)
    return np.minimum(wall,front).clip(0,30).astype(np.float32)


def run(fitted,actual):
    model=torch.jit.script(ObservableSpeedGuard(KnownResponse(float(fitted))))
    h=torch.zeros(1,1,87);previous=torch.tensor([[0.,.75]])
    outputs=[]
    for i in range(40):
        scan=torch.from_numpy(np.tile(corridor(15-actual*i*.025),4))[None]
        with torch.inference_mode():action,h=model(scan,h,previous,torch.tensor([[.025]]))
        outputs.append(action[0,1].item());previous=torch.stack([action[:,0]/.48,action[:,1]/4.-1.],1)
    return model,h,previous,outputs


def test_matched_speed_is_not_slowed_by_mismatch_guard():
    _,h,_,speeds=run(6.,6.)
    assert max(abs(np.asarray(speeds)-7.))<1e-5
    assert h[0,0,85].item()==0.


def test_observed_overspeed_brakes_within_command_rate():
    model,h,previous,speeds=run(5.,7.)
    assert h[0,0,85].item()>.8
    assert min(speeds)<6.7
    assert np.max(abs(np.diff(speeds)))<=.15001
    # Missing endpoint returns revoke observation; no invented closing speed.
    with torch.inference_mode():_,state=model(torch.full((1,4320),30.),h,previous,torch.tensor([[.025]]))
    assert torch.isfinite(state).all() and state[0,0,85].item()==0.
