"""Model15: supervised causal response adaptation on raw-target DAgger data."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import shutil
import time

import numpy as np
import torch

from algorithm.imitation.adaptive_trajectory_policy import AdaptiveTrajectoryPolicy,export_adaptive_trajectory
from train_clearance_rl import ROOT,REPO,load_plants,sha
from train_trajectory_policy import collect,evaluate,save_torch
from search_clearance_policy import write

NAME='15_bc_rma_gru_trajectory_rawtarget_dagger_qualifying_8mps_270pts_4frames'


class FeatureData:
    def __init__(self,directories,actor,source_sha,cache,device,seed):
        self.rng=np.random.RandomState(seed);self.episodes=[];self.audit=[]
        actor.to(device).eval();cache.mkdir(parents=True,exist_ok=True)
        for directory in directories:
            for file in sorted(directory.glob('episode*/episode.npz')):
                row=json.loads(file.with_suffix('.json').read_text())
                if row['data_kind']!='dagger_precontact_queries' and not row['verified_complete_expert_lap']:continue
                with np.load(file) as z:ep={k:z[k] for k in ['scans','targets','auxiliary','previous','valid']}
                if np.count_nonzero(ep['valid'])<20:continue
                key=sha(file)+'_'+source_sha[:12];cached=cache/(key+'.npy')
                if not cached.exists():
                    features=[]
                    for lo in range(0,len(ep['scans']),256):
                        ids=np.maximum(0,np.arange(lo,min(lo+256,len(ep['scans'])))[:,None]-np.arange(3,-1,-1))
                        x=torch.from_numpy(ep['scans'][ids].astype(np.float32).reshape(-1,4320)).to(device)
                        with torch.no_grad():features.append(actor.encode(x).cpu().numpy().astype(np.float16))
                    np.save(cached,np.concatenate(features))
                ep['features']=np.load(cached);del ep['scans']
                p=row['parameters'];ep['factors']=np.array([(p[0]-.9)/.1,(p[1]+.02)/.01,(p[5]-1.)/.15],np.float32)
                ep['hard']=np.flatnonzero(ep['valid'] & (abs(ep['targets'][:,0])>.18))
                self.episodes.append(ep);self.audit.append(dict(path=str(file),frames=len(ep['targets']),valid=int(ep['valid'].sum()),kind=row['data_kind']))
        actor.cpu().eval()
        if not self.episodes:raise ValueError('No sequence data')

    def batch(self,count=16,steps=128):
        xs=[];pv=[];ys=[];aux=[];factors=[];masks=[]
        for _ in range(count):
            ep=self.episodes[self.rng.randint(len(self.episodes))];n=len(ep['features'])
            if self.rng.rand()<.2:start=0
            elif len(ep['hard']) and self.rng.rand()<.6:start=max(0,int(self.rng.choice(ep['hard']))-steps//2)
            else:start=self.rng.randint(max(1,n-steps+1))
            current=np.arange(start,start+steps);ids=np.minimum(current,n-1)
            mask=(ep['valid'][ids] & (current<n)).astype(np.float32)
            if start:mask[:32]=0.
            xs.append(ep['features'][ids]);pv.append(ep['previous'][ids]);ys.append(ep['targets'][ids])
            aux.append(ep['auxiliary'][ids]);factors.append(np.tile(ep['factors'],(steps,1)));masks.append(mask)
        return [np.asarray(x,np.float32) for x in [xs,pv,ys,aux,factors,masks]]


def train(actor,data,run,stage,updates,device):
    actor.to(device).train()
    parameters=[p for p in actor.parameters() if p.requires_grad]
    optimizer=torch.optim.AdamW(parameters,lr=2e-4 if stage==0 else 8e-5,weight_decay=1e-5)
    scheduler=torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,updates,eta_min=1e-5)
    checkpoint=run/f'checkpoints/stage{stage}.pt';first=1
    if checkpoint.exists():
        saved=torch.load(checkpoint,map_location=device);actor.load_state_dict(saved['actor']);optimizer.load_state_dict(saved['optimizer'])
        scheduler.load_state_dict(saved['scheduler']);data.rng.set_state(saved['data_rng'])
        torch.set_rng_state(saved['torch_rng'].cpu())
        if device.type=='cuda':torch.cuda.set_rng_state(saved['cuda_rng'].cpu())
        first=saved['step']+1
    start=time.monotonic();losses=[]
    with (run/'training.jsonl').open('a') as log:
        for step in range(first,updates+1):
            x,pv,y,aux,factors,mask=[torch.from_numpy(v).to(device) for v in data.batch()]
            # Observation-derived features only; neither true factors nor true
            # waypoints are concatenated to the deployed recurrent input.
            x=x+.001*torch.randn_like(x)
            hidden=torch.zeros(1,len(x),128,device=device)
            prediction,estimates,adaptation,_=actor.sequence(x,pv,hidden)
            action_error=((prediction-y)*torch.tensor([18.,1.],device=device)).square().mean(-1)
            geometry_error=30.*(estimates[...,:14]-aux[...,:14]).square().mean(-1)
            motion_error=3.*(estimates[...,14:]-aux[...,14:]).square().mean(-1)
            # Factors are weak auxiliary targets, not assumed observable during
            # straight/standing motion. The control loss determines usefulness.
            excited=(aux[...,14]>.1)&(abs(aux[...,15])>.1)
            adaptation_error=.03*(adaptation-factors).square().mean(-1)*excited
            loss=((action_error+geometry_error+motion_error+adaptation_error)*mask).sum()/mask.sum().clamp_min(1.)
            optimizer.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(parameters,1.)
            optimizer.step();scheduler.step();losses.append(float(loss.detach()))
            if step%200==0 or step==updates:
                row=dict(stage=stage,step=step,updates=updates,mean_loss=float(np.mean(losses[-200:])),elapsed_s=time.monotonic()-start)
                log.write(json.dumps(row)+'\n');log.flush();print('[Train]',json.dumps(row),flush=True)
                save_torch(checkpoint,dict(actor=actor.state_dict(),optimizer=optimizer.state_dict(),scheduler=scheduler.state_dict(),step=step,
                    data_rng=data.rng.get_state(),torch_rng=torch.get_rng_state(),cuda_rng=torch.cuda.get_rng_state() if device.type=='cuda' else None))
    actor.cpu().eval()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--workers',type=int,default=8)
    parser.add_argument('--updates',type=int,default=10000);parser.add_argument('--stages',type=int,default=2)
    cli=parser.parse_args();torch.set_num_threads(1);torch.manual_seed(15005)
    source_dir=next((ROOT/'results/imitation').glob('14_*'));source=source_dir/'sim2real/driving_policy.ts'
    if not (source_dir/'selection.json').exists():raise RuntimeError('Wait for Model14 selection to finish')
    run=ROOT/'results/imitation'/NAME;run.mkdir(parents=True,exist_ok=True)
    source_sha=sha(source);teacher=json.loads((source_dir/'protocol.json').read_text())['teacher'];families,_=load_plants()
    device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    files=['train_adaptive_trajectory_policy.py','algorithm/imitation/adaptive_trajectory_policy.py']
    protocol=dict(model_number=15,started_at=datetime.now().astimezone().isoformat(),
        method='RMA-inspired supervised causal response adaptation and raw-target DAgger; not original RMA RL',
        source_policy=str(source.relative_to(REPO)),source_policy_sha256=source_sha,
        frozen_perception_encoder=True,actor_observables='LiDAR history, internal previous command,128-element GRU',
        true_response_or_pose_at_runtime=False,teacher=teacher,development_laps=10,final_seeds_reserved=list(range(154000,154024)),
        source_sha256={f:sha(ROOT/f) for f in files},updates=cli.updates,stages=cli.stages,physical_vehicle_validated=False)
    path=run/'protocol.json'
    if path.exists():
        old=json.loads(path.read_text())
        if any(old[k]!=protocol[k] for k in ['source_policy_sha256','source_sha256','updates','stages']):raise ValueError('Changed protocol')
    else:
        write(path,protocol)
        for f in files:
            dest=run/'backup'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/f,dest)
    actor=AdaptiveTrajectoryPolicy();actor.initialize(torch.jit.load(str(source)))
    directories=sorted((source_dir/'data').glob('stage[0-9]'))
    history=[];best_key=(-1,-1,-1e6);best_stage=None
    for stage in range(cli.stages+1):
        if stage:
            policy=run/f'stages/stage{stage-1}/driving_policy.ts'
            directories.append(collect(run,stage,teacher,families,cli.workers,policy))
            if not (run/f'checkpoints/stage{stage}.pt').exists():
                actor.load_state_dict(torch.load(run/f'checkpoints/stage{stage-1}.pt',map_location='cpu')['actor'])
        data=FeatureData(directories,actor,source_sha,run/'feature_cache',device,15005+stage)
        write(run/f'data/stage{stage}_audit.json',dict(episodes=data.audit))
        print('[Data]',stage,len(data.episodes),sum(x['valid'] for x in data.audit),'queries',flush=True)
        train(actor,data,run,stage,cli.updates if stage==0 else cli.updates//2,device)
        target=run/f'stages/stage{stage}/driving_policy.ts'
        if not target.exists():export_adaptive_trajectory(actor,target)
        results=evaluate(target,run,stage,families,cli.workers)
        a,b=results['primary'],results['stress'];key=(min(a['completed'],b['completed']),a['completed']+b['completed'],-(a['mean_lap_s'] or 1e6))
        if key>best_key:
            best_key=key;best_stage=stage;dest=run/'sim2real/driving_policy.ts';dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(target,dest)
        history.append(dict(stage=stage,results=results,selected=best_stage));write(run/'history.json',history)
    result=dict(model_number=15,selected_stage=best_stage,history=history,policy_sha256=sha(run/'sim2real/driving_policy.ts'),
        final_validation_complete=False,deployment_ready=False,physical_vehicle_validated=False,finished_at=datetime.now().astimezone().isoformat())
    write(run/'selection.json',result);print('[Selected]',json.dumps(result),flush=True)


if __name__=='__main__':main()
