"""Resumable LiDAR behavior cloning / DAgger training with a 0..8m/s contract."""
import json
import time
import math
import os
from pathlib import Path
from collections import Counter

from common import ROOT, SRC, atomic_json, sha, stop_requested
import numpy as np
import torch
from torch import nn
from algorithm.imitation.lidar_policy import TemporalLidarPolicy

torch.set_num_threads(1)


class FinalPolicy(nn.Module):
    def __init__(self, actor):
        super().__init__()
        self.encoder=actor.encoder

    def forward(self, scans:torch.Tensor)->torch.Tensor:
        history=torch.clamp(scans,0.,10.).reshape(-1,4,1080)
        pooled=torch.nn.functional.avg_pool1d(history,4)
        distance=torch.log1p(pooled)/math.log(31.)
        motion=((distance[:,1:]-distance[:,:-1])*10.).clamp(-1.,1.)
        n=torch.tanh(self.encoder(torch.cat([distance,motion],dim=1)))
        speed=(n[...,1]+1.)*4.
        # Zero is a real action: no inherited K9 1.1m/s floor. Tiny targets quantize to rest.
        speed=torch.where(speed<.10,torch.zeros_like(speed),speed)
        return torch.stack([n[...,0]*.48,speed],dim=-1)


def export(actor, output, metadata):
    output=Path(output)
    model=FinalPolicy(actor.cpu().eval())
    script=torch.jit.script(model).eval()
    md=dict(metadata,obs_dim=4320,lidar_frames=4,frame_order='oldest_to_newest',
            lidar_points=1080,input_clamp_m=10.,min_speed=0.,max_speed=8.,max_steer=.48,
            inputs='Four chronological LiDAR scans only; no map, pose, opponent ground truth or plant parameters',
            physical_vehicle_validated=False,control_acceleration_mps2=4.,control_deceleration_mps2=7.,
            stop_quantization_below_mps=.10)
    tmp=output.with_suffix('.tmp.ts')
    torch.jit.save(script,str(tmp),_extra_files={'metadata.json':json.dumps(md)})
    os.replace(str(tmp),str(output))
    atomic_json(output.with_suffix('.json'),dict(md,sha256=sha(output)))
    return output


class Dataset:
    def __init__(self, episodes, directory):
        directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
        accepted=[r for r in episodes if r.get('dataset') and r.get('outcome') not in ('error','deadline')]
        records=[]
        # One immutable merged file per round, memory-mapped during optimization.
        total=0
        for r in accepted:
            with np.load(r['dataset']) as a:
                n=len(a['scans'])
                if n and a['mask'].any():records.append((r,total,total+n));total+=n
        if not total:raise RuntimeError('No usable expert labels; cannot start training')
        self.x=np.lib.format.open_memmap(directory/'scans.npy',mode='w+',dtype=np.float16,shape=(total,1080))
        self.y=np.lib.format.open_memmap(directory/'actions.npy',mode='w+',dtype=np.float32,shape=(total,2))
        self.starts=np.empty(total,np.int64);mask=np.zeros(total,bool);counts=Counter()
        for r,begin,end in records:
            with np.load(r['dataset']) as a:
                self.x[begin:end]=a['scans'];self.y[begin:end]=a['actions'];mask[begin:end]=a['mask']
            self.starts[begin:end]=begin;counts[r['map']]+=int(mask[begin:end].sum())
        self.x.flush();self.y.flush()
        weights=np.zeros(total,np.float64)
        for r,begin,end in records:
            y=self.y[begin:end]
            w=1.+1.5*(abs(y[:,0])>.25)+4.*(y[:,1]<.3)
            if r['scenario']!='solo':w*=1.7
            weights[begin:end]=w/max(1,counts[r['map']])
        self.ids=np.flatnonzero(mask)
        self.cdf=np.cumsum(weights[self.ids]);self.rng=np.random.default_rng(13)
        self.rows=int(mask.sum());self.maps=sorted(counts)
        atomic_json(directory/'dataset.json',dict(rows=self.rows,all_rows=total,maps=self.maps,
                     episodes=len(records),source_files=[r['dataset'] for r,_,_ in records]))

    def sample(self,n):
        i=self.ids[np.searchsorted(self.cdf,self.rng.random(n)*self.cdf[-1])]
        h=np.maximum(i[:,None]-np.arange(3,-1,-1),self.starts[i,None])
        x=np.asarray(self.x[h],np.float32).reshape(n,4320)
        return x,np.asarray(self.y[i],np.float32)


def train(run, output, episodes, initialization, updates=12000, lr=1e-4, seed=1):
    run=Path(run);output=Path(output);output.mkdir(parents=True,exist_ok=True)
    torch.manual_seed(seed);np.random.seed(seed)
    device=torch.device('cuda:0' if torch.cuda.is_available() else 'cpu')
    if device.type=='cuda':torch.cuda.set_per_process_memory_fraction(.68)
    actor=TemporalLidarPolicy()
    checkpoint=output/'checkpoint.pt';initialization=Path(initialization)
    resume=checkpoint.exists()
    loaded=torch.load(str(checkpoint if resume else initialization),map_location='cpu')
    if isinstance(loaded,dict) and 'actor' in loaded:actor.load_state_dict(loaded['actor'])
    else:actor.load_state_dict(loaded)
    actor.to(device).train()
    opt=torch.optim.AdamW(actor.parameters(),lr=lr,weight_decay=1e-5)
    first=int(loaded.get('update',0)) if resume else 0
    if resume and 'optimizer' in loaded:opt.load_state_dict(loaded['optimizer'])
    data=Dataset(episodes,output/'data')
    protocol=dict(seed=seed,device=str(device),initialization=str(initialization),updates=updates,lr=lr,
                  rows=data.rows,maps=data.maps,loss='6*normalized steering MSE + normalized speed MSE + stop emphasis',
                  augmentation='50% mirrored scans and steering; 5mm input noise; paired-input consistency')
    atomic_json(output/'protocol.json',protocol)
    batch=192 if device.type=='cuda' else 96
    tick=time.monotonic();losses=[]
    def save(step):
        target=output/'checkpoint.tmp.pt'
        torch.save(dict(actor={k:v.detach().cpu() for k,v in actor.state_dict().items()},
                        optimizer=opt.state_dict(),update=step,protocol=protocol),str(target))
        os.replace(str(target),str(checkpoint))
    step=first
    with (output/'train.jsonl').open('a') as log:
        for step in range(first+1,updates+1):
            if step%100==0 and stop_requested(run):break
            x,y=data.sample(batch)
            xt=torch.from_numpy(x).to(device);yt=torch.from_numpy(y).to(device)
            mirror=torch.rand(batch,device=device)<.5
            xt[mirror]=xt[mirror].reshape(-1,4,1080).flip(-1).reshape(-1,4320)
            yt[mirror,0]*=-1
            xt=(xt+.005*torch.randn_like(xt)).clamp(0.,10.)
            prediction=actor.action_mean(xt)
            target=torch.stack([yt[:,0]/.48,yt[:,1]/4.-1.],dim=-1).clamp(-1.,1.)
            e=(prediction-target).square()
            weight=1.+2.*(yt[:,1]<.3).float()
            loss=((6.*e[:,0]+e[:,1])*weight).mean()/2
            if step%4==0:
                nearby=(xt+.01*torch.randn_like(xt)).clamp(0.,10.)
                loss=loss+.03*(actor.action_mean(nearby)-prediction).square().mean()
            opt.zero_grad(set_to_none=True);loss.backward();nn.utils.clip_grad_norm_(actor.parameters(),1.);opt.step()
            losses.append(float(loss.detach()))
            if step%500==0 or step==updates:
                save(step)
                r=dict(update=step,loss=float(np.mean(losses[-500:])),wall_s=round(time.monotonic()-tick,1))
                log.write(json.dumps(r)+'\n');log.flush();print(r,flush=True)
    save(step)
    actor=actor.cpu().eval();weights=output/'weights.pt';torch.save(actor.state_dict(),str(weights))
    ts=export(actor,output/'driving_policy.ts',dict(profile='final_generalization_candidate',seed=seed,
                    training_maps=data.maps,updates_completed=step,updates_planned=updates))
    result=dict(weights=str(weights),policy=str(ts),sha256=sha(ts),update=step,
                interrupted=step<updates,elapsed_wall_s=time.monotonic()-tick,
                physical_vehicle_validated=False)
    atomic_json(output/'result.json',result)
    return result
