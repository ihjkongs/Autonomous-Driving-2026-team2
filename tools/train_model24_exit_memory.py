"""Train causal command-conditioned memory on privileged recovery queries.

The encoder is frozen. A GRU learns target corrections and motion auxiliaries
from four-frame LiDAR predictions, its own selected commands and dt. No map,
true vehicle state, actual speed measurement or expert runs on the vehicle.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
from typing import Tuple
import numpy as np
import torch
from torch import nn

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src/f1tenth'),str(ROOT/'tools')]
from export_model24_exit import SOURCE


class MemoryPolicy(nn.Module):
    def __init__(self,base):
        super().__init__();self.base=base
        self.memory=nn.GRU(21,64,batch_first=True)
        self.correction=nn.Sequential(nn.Linear(66,64),nn.SiLU(),nn.Linear(64,2))
        self.motion=nn.Linear(64,2)
        nn.init.zeros_(self.correction[-1].weight);nn.init.zeros_(self.correction[-1].bias)
        for p in self.base.parameters():p.requires_grad_(False)

    @torch.jit.export
    def features(self,scans:torch.Tensor):
        raw,aux=self.base.targets(scans)
        desired=torch.stack([(raw[:,0]*1.12).clamp(-.48,.48),(raw[:,1]*.97).clamp(0.,8.)],1)
        return torch.cat([desired[:,0:1]/.48,desired[:,1:2]/4.-1.,aux.clamp(-3.,3.)],1)

    @torch.jit.export
    def sequence(self,feature:torch.Tensor,previous:torch.Tensor,dt:torch.Tensor,hidden:torch.Tensor):
        output,state=self.memory(torch.cat([feature,previous,dt/.025],2),hidden)
        delta=self.correction(torch.cat([output,feature[:,:,:2]],2))
        desired=torch.stack([(feature[:,:,0]*.48+.20*torch.tanh(delta[:,:,0])).clamp(-.48,.48),
            (4.*(feature[:,:,1]+1.)+2.*torch.tanh(delta[:,:,1])).clamp(0.,8.)],2)
        return desired,state,self.motion(output)

    def forward(self,scans:torch.Tensor,hidden:torch.Tensor,previous:torch.Tensor,dt:torch.Tensor)->Tuple[torch.Tensor,torch.Tensor]:
        feature=self.features(scans)
        desired,state,_=self.sequence(feature[:,None,:],previous[:,None,:],dt.reshape(-1,1,1),hidden)
        seconds=dt.reshape(-1).clamp(.001,.1)
        old_s=previous[:,0]*.48;old_v=(previous[:,1]+1.)*4.
        steering=torch.maximum(old_s-3.5*seconds,torch.minimum(old_s+3.5*seconds,desired[:,0,0]))
        speed=torch.maximum(old_v-6.*seconds,torch.minimum(old_v+3.*seconds,desired[:,0,1]))
        return torch.stack([steering,speed],1),state


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--updates',type=int,default=6000)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--tag',default='memory')
    a=p.parse_args();torch.set_num_threads(1);torch.manual_seed(407500);rng=np.random.RandomState(407500)
    device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model=MemoryPolicy(torch.jit.load(str(SOURCE)).base).to(device).eval()
    run=ROOT/'src/f1tenth/results/model24_exit_adaptation_20261207'
    data=[];audit=[]
    files=sorted((run/'data/recovery_stage3').glob('episode*/episode.npz'))
    rehearsal=ROOT/'src/f1tenth/results/imitation/17_bc_multiscale_1080_270_robust_teacher_8mps_dagger_4frames/data/stage0'
    files+=sorted(rehearsal.glob('episode*/episode.npz'))[:24]
    cache=run/('features_'+a.tag);cache.mkdir(exist_ok=True)
    for index,file in enumerate(files):
        z=np.load(file);previous=z['previous'].astype(np.float32)
        target=z['targets'].astype(np.float32);valid=z['valid'].copy();aux=z['auxiliary'].astype(np.float32)
        is_new='recovery_stage3' in str(file)
        if is_new:target*=np.array([1.12,.97],np.float32)
        else:
            row=json.loads(file.with_suffix('.json').read_text())
            if not row['verified_complete_expert_lap']:continue
            valid&=z['clearance']>.07
        cache_file=cache/(str(index)+'.npz')
        if cache_file.exists():f=np.load(cache_file)['feature']
        else:
            scans=z['scans'].astype(np.float32);features=[]
            with torch.inference_mode(),torch.jit.optimized_execution(False):
                for k in range(0,len(scans),256):
                    ids=np.maximum(np.arange(k,min(k+256,len(scans)))[:,None]-np.arange(3,-1,-1),0)
                    x=torch.from_numpy(scans[ids].reshape(-1,4320)).to(device)
                    features.append(model.features(x).cpu().numpy())
            f=np.concatenate(features);np.savez_compressed(cache_file,feature=f)
        starts=np.flatnonzero(np.convolve(valid.astype(int),np.ones(16,dtype=int),mode='valid')==16)
        if not len(starts):continue
        data.append(dict(feature=f,previous=previous,target=target,motion=aux[:,14:],starts=starts,new=is_new))
        audit.append(dict(path=str(file.relative_to(ROOT)),new=is_new,frames=len(f),valid_sequences=len(starts),sha256=hashlib.sha256(file.read_bytes()).hexdigest()))
    (run/(a.tag+'_audit.json')).write_text(json.dumps(audit,indent=2)+'\n')
    new_ids=[i for i,e in enumerate(data) if e['new']];old_ids=[i for i,e in enumerate(data) if not e['new']]
    if len(new_ids)<12:raise RuntimeError('Insufficient new recovery sequences')
    opt=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=3e-4,weight_decay=1e-5)
    model.memory.train();model.correction.train();model.motion.train()
    scheduler=torch.optim.lr_scheduler.CosineAnnealingLR(opt,a.updates,eta_min=1e-5)
    start=time.monotonic();losses=[]
    for step in range(1,a.updates+1):
        arrays=[[],[],[],[]]
        for j in range(32):
            ids=new_ids if j<20 else old_ids;e=data[int(rng.choice(ids))]
            first=int(rng.choice(e['starts']));sl=slice(first,first+16)
            for out,key in zip(arrays,['feature','previous','target','motion']):out.append(e[key][sl])
        feature,previous,target,motion=[torch.from_numpy(np.asarray(v,np.float32)).to(device) for v in arrays]
        prediction,_,estimate=model.sequence(feature,previous,torch.full((32,16,1),.025,device=device),torch.zeros(1,32,64,device=device))
        error=(prediction[:,4:]-target[:,4:])*torch.tensor([18.,1.],device=device)
        loss=error.square().mean()+2.*(estimate[:,4:]-motion[:,4:]).square().mean()
        smooth=(prediction[:,5:]-prediction[:,4:-1])-(target[:,5:]-target[:,4:-1])
        loss+=.2*(smooth*torch.tensor([18.,1.],device=device)).square().mean()
        opt.zero_grad(set_to_none=True);loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.)
        opt.step();scheduler.step();losses.append(float(loss.detach()))
        if step%500==0 or step==a.updates:print('[memory]',step,'loss',round(np.mean(losses[-500:]),4),'seconds',round(time.monotonic()-start,1),flush=True)
    model=model.cpu().eval();metadata=dict(format='f1tenth-recurrent-lidar-v2',lidar_frames=4,obs_dim=4320,
        rays_per_frame=1080,fov_rad=4.7,max_range_m=30.,timestep_s=.025,max_steer=.48,min_speed=0.,max_speed=8.,
        hidden_size=64,runtime_map=False,runtime_expert=False,physical_vehicle_validated=False,
        input='raw LiDAR plus internal selected-command history and dt',
        training='16-step causal GRU recovery BC, 4-step burn-in, privileged shooting labels; frozen Model24 CNN',
        encoder_retrained=False,memory_trained=True,external_response_compensation=False,
        internal_command_rates=dict(steering_radps=3.5,acceleration_mps2=3.,deceleration_mps2=6.))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    torch.jit.save(torch.jit.script(model),str(a.output),_extra_files={'metadata.json':json.dumps(metadata)})
    torch.save(dict(state=model.state_dict(),updates=a.updates),run/(a.tag+'_weights.pt'))
    print('[export]',a.output,flush=True)


if __name__=='__main__':main()
