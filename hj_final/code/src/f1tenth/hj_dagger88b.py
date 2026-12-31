"""HJ88 student variant b (brief 1.4b; simulation only): 8 chronological LiDAR frames + the last 4 issued commands.
INPUT CONTRACT CHANGE: (N, 8*1080 + 8) = 8 raw scans oldest first, then 4 previous issued commands oldest first, each
(steer/0.48, 2(v-1)/5-1) clipped to [-1,1] (issued = after the +-0.48 / 0..cap command clip, before any actuator effect).
The main agent_node feeds 4 x 1080 scans only, so a variant-b TorchScript is NOT drop-in compatible with the real-car node
(it would need an 8-frame buffer and the node's own last 4 commands).
Initialisation = model 8 exactly: the first conv's channels for the newest 4 distance frames / 3 newest motion frames get model 8's
weights, the extra channels and the command inputs of the first linear layer start at zero (output identical to model 8 at init)."""
import math
from collections import deque
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

FR=8;NC=4


class TemporalCmdLidarPolicy(nn.Module):
    def __init__(self,frames=FR,ncmd=NC):
        super().__init__()
        self.frames=frames;self.ncmd=ncmd;self.obs_dim=frames*1080+2*ncmd
        self.conv=nn.Sequential(nn.Conv1d(2*frames-1,32,5,stride=2,padding=2),nn.SiLU(),nn.Conv1d(32,64,5,stride=2,padding=2),nn.SiLU(),
                                nn.Conv1d(64,64,5,stride=2,padding=2),nn.SiLU(),nn.Flatten())
        self.fc1=nn.Linear(64*34+2*ncmd,256)
        self.head=nn.Sequential(nn.SiLU(),nn.Linear(256,128),nn.SiLU(),nn.Linear(128,2))

    def action_mean(self,raw):
        single=raw.dim()==1
        x=raw.reshape(-1,self.obs_dim)
        scans=x[:,:self.frames*1080].reshape(-1,self.frames,1080).clamp(0.,30.)
        cmd=x[:,self.frames*1080:].clamp(-1.,1.)
        scans=F.avg_pool1d(scans,4)
        distance=torch.log1p(scans)/math.log(31.)
        motion=((distance[:,1:]-distance[:,:-1])*10.).clamp(-1.,1.)
        h=self.conv(torch.cat([distance,motion],dim=1))
        mean=torch.tanh(self.head(self.fc1(torch.cat([h,cmd],dim=1))))
        return mean[0] if single else mean

    def forward(self,raw):
        mean=self.action_mean(raw);return torch.distributions.Normal(mean,torch.full_like(mean,.1))


def from_model8(m8actor):
    a=TemporalCmdLidarPolicy()
    sd=m8actor.state_dict()
    with torch.no_grad():
        w0=sd['encoder.0.weight'];c=a.conv[0]
        c.weight.zero_();c.weight[:,FR-4:FR]=w0[:,0:4];c.weight[:,FR+(FR-1)-3:FR+(FR-1)]=w0[:,4:7];c.bias.copy_(sd['encoder.0.bias'])
        a.conv[2].weight.copy_(sd['encoder.2.weight']);a.conv[2].bias.copy_(sd['encoder.2.bias'])
        a.conv[4].weight.copy_(sd['encoder.4.weight']);a.conv[4].bias.copy_(sd['encoder.4.bias'])
        a.fc1.weight.zero_();a.fc1.weight[:,:64*34]=sd['encoder.7.weight'];a.fc1.bias.copy_(sd['encoder.7.bias'])
        a.head[1].weight.copy_(sd['encoder.9.weight']);a.head[1].bias.copy_(sd['encoder.9.bias'])
        a.head[3].weight.copy_(sd['encoder.11.weight']);a.head[3].bias.copy_(sd['encoder.11.bias'])
    return a.eval()


class History:
    """per-episode 8-frame scan buffer (first scan repeated) + last 4 issued commands (zeros = (steer 0, speed 1 m/s) -> (0,-1))."""
    def __init__(self):self.sc=None;self.cm=deque([np.array([0.,-1.],np.float32)]*NC,maxlen=NC)
    def push_scan(self,cur):
        cur=np.asarray(cur,np.float32)
        if self.sc is None:self.sc=deque([cur]*FR,maxlen=FR)
        else:self.sc.append(cur)
    def push_cmd(self,steer,speed):
        self.cm.append(np.clip([steer/.48,2.*(speed-1.)/5.-1.],-1.,1.).astype(np.float32))
    def vec(self):return np.concatenate([np.concatenate(list(self.sc)),np.concatenate(list(self.cm))]).astype(np.float32)


class StudentRunnerB:
    """evaluation runner: keeps its own history; the issued command = its output after the command clip (cap from ctx)."""
    def __init__(self,actor):self.actor=actor.eval();self.h=History()
    def bind(self,core,ctx):self.h=History();self.cap=float(ctx.get('cap',6.))
    def raw(self,obs):
        self.h.push_scan(np.asarray(obs[-1080:]))
        with torch.inference_mode():return self.actor.action_mean(torch.from_numpy(self.h.vec()[None])).numpy().reshape(-1)
    def __call__(self,obs,v,raw,ctx):
        n=self.raw(obs);s=float(n[0]*.48);sp=float(1.+(n[1]+1.)*2.5)
        self.h.push_cmd(float(np.clip(s,-.48,.48)),float(np.clip(sp,0.,ctx.get('cap',6.))));return s,sp
