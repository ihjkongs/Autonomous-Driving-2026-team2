"""Model14: raw expert targets + trajectory auxiliaries + retained DAgger prefixes."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from datetime import datetime
import hashlib
import json
from multiprocessing import get_context
import os
from pathlib import Path
import shutil
import time

import numpy as np
import torch

from algorithm.imitation.trajectory_policy import TrajectoryPolicy,export_trajectory_policy
from train_clearance_rl import ROOT,REPO,load_plants,summary,sha
from search_clearance_policy import write
from utils.trajectory_learning import collect_episode
from utils.response_learning import randomized_parameters
from evaluate_clearance_speed_caps import initialize_worker,evaluate_episode

NAME='14_bc_trajectory_aux_rawtarget_dagger_qualifying_8mps_270pts_4frames'


class FrameData:
    def __init__(self,directories,seed):
        self.rng=np.random.RandomState(seed);self.episodes=[];self.frames=0
        self.audit=[]
        for directory in directories:
            for file in sorted(directory.glob('episode*/episode.npz')):
                row=json.loads(file.with_suffix('.json').read_text())
                # A failed teacher lap is not accepted as expert BC data.
                if row['data_kind']!='dagger_precontact_queries' and not row['verified_complete_expert_lap']:continue
                with np.load(file) as z:ep={k:z[k] for k in ['scans','targets','auxiliary','valid']}
                ids=np.flatnonzero(ep['valid'])
                if len(ids)<20:continue
                hard=ids[abs(ep['targets'][ids,0])>.18]
                ep['indices']=ids;ep['hard']=hard;self.episodes.append(ep);self.frames+=len(ids)
                self.audit.append(dict(path=str(file.relative_to(ROOT)),outcome=row['outcome'],
                    kind=row['data_kind'],valid_frames=len(ids),npz_sha256=sha(file)))
        if not self.episodes:raise ValueError('No valid training queries')

    def batch(self,count=128):
        xs=[];ys=[];aux=[]
        for _ in range(count):
            ep=self.episodes[self.rng.randint(len(self.episodes))]
            choices=ep['hard'] if len(ep['hard']) and self.rng.rand()<.35 else ep['indices']
            index=int(self.rng.choice(choices));indices=np.maximum(0,index-np.arange(3,-1,-1))
            xs.append(ep['scans'][indices].reshape(4320));ys.append(ep['targets'][index]);aux.append(ep['auxiliary'][index])
        return [np.asarray(a,np.float32) for a in [xs,ys,aux]]


def save_torch(path,data):
    path.parent.mkdir(parents=True,exist_ok=True);temp=path.with_name(path.name+'.partial')
    torch.save(data,temp);os.replace(temp,path)


def train(actor,data,run,stage,updates,device):
    actor.to(device).train();optimizer=torch.optim.AdamW(actor.parameters(),lr=2e-4 if stage==0 else 8e-5,weight_decay=1e-5)
    scheduler=torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,updates,eta_min=1e-5)
    checkpoint=run/f'checkpoints/stage{stage}.pt';start_step=1
    if checkpoint.exists():
        saved=torch.load(checkpoint,map_location=device);actor.load_state_dict(saved['actor'])
        optimizer.load_state_dict(saved['optimizer']);scheduler.load_state_dict(saved['scheduler'])
        data.rng.set_state(saved['data_rng']);torch.set_rng_state(saved['torch_rng'].cpu())
        if device.type=='cuda':torch.cuda.set_rng_state(saved['cuda_rng'].cpu())
        start_step=saved['step']+1
    start=time.monotonic();losses=[]
    with (run/'training.jsonl').open('a') as log:
        for step in range(start_step,updates+1):
            x,y,a=[torch.from_numpy(v).to(device) for v in data.batch()]
            x=(x+.008*torch.randn_like(x)).clamp(0.,30.)
            prediction,aux=actor.targets(x)
            error=(prediction-y)*torch.tensor([10.,1.],device=device)
            action_loss=error.square().mean()
            aux_loss=20.*(aux[:,:14]-a[:,:14]).square().mean()+3.*(aux[:,14:]-a[:,14:]).square().mean()
            loss=action_loss+aux_loss
            optimizer.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(actor.parameters(),1.)
            optimizer.step();scheduler.step();losses.append(float(loss.detach()))
            if step%100==0 or step==updates:
                row=dict(stage=stage,step=step,updates=updates,mean_loss=float(np.mean(losses[-100:])),
                    action_loss=float(action_loss.detach()),aux_loss=float(aux_loss.detach()),elapsed_s=time.monotonic()-start)
                log.write(json.dumps(row)+'\n');log.flush();print('[Train]',json.dumps(row),flush=True)
                save_torch(checkpoint,dict(actor=actor.state_dict(),optimizer=optimizer.state_dict(),scheduler=scheduler.state_dict(),
                    step=step,data_rng=data.rng.get_state(),torch_rng=torch.get_rng_state(),
                    cuda_rng=torch.cuda.get_rng_state() if device.type=='cuda' else None))
    actor.cpu().eval()


def collect(run,stage,teacher,families,workers,policy=None):
    directory=run/f'data/stage{stage}';seeds=list(range(740000+stage*1000,740048+stage*1000))
    jobs=[]
    for i,seed in enumerate(seeds):
        jobs.append(dict(destination=str(directory/f'episode{seed}'),seed=seed,
            parameters=randomized_parameters(families[i%3],seed,.8).tolist(),laps=2,teacher=teacher,
            policy=str(policy) if policy else None,beta=[0.,.3,.1,0.,0.][min(stage,4)],
            supervise_danger=bool(stage in [1,2]),perturb=bool(stage==0 and i%2)))
    rows=[]
    with ProcessPoolExecutor(workers,mp_context=get_context('spawn')) as pool:
        futures={pool.submit(collect_episode,j):j for j in jobs}
        for future in as_completed(futures):
            row=future.result();rows.append(row)
            print('[Collect]',stage,len(rows),'/',len(jobs),row['outcome'],row['valid_expert_queries'],flush=True)
    write(run/f'collection_stage{stage}.json',dict(summary=summary(rows),episodes=rows))
    return directory


def evaluate(file,run,stage,families,workers):
    directory=run/f'development/stage{stage}';rows={};pending=[];digest=sha(file)
    for world in ['primary','stress']:
        for i,seed in enumerate(range(76000,76006)):
            p=families[0] if world=='primary' else randomized_parameters(families[i%3],seed,1.25).tolist()
            path=directory/f'{world}/{seed}.json'
            if path.exists():
                row=json.loads(path.read_text())
                if row['policy_sha256']!=digest:raise ValueError('Changed development policy')
                rows[(world,seed)]=row
            else:pending.append((world,seed,path,(str(file),digest,seed,list(p),8.,10)))
    with ProcessPoolExecutor(workers,mp_context=get_context('spawn'),initializer=initialize_worker) as pool:
        futures={pool.submit(evaluate_episode,item[-1]):item for item in pending}
        for future in as_completed(futures):
            world,seed,path,job=futures[future];row=future.result();write(path,row);rows[(world,seed)]=row
            print('[Development]',stage,world,seed,row['outcome'],round(row['progress_laps'],3),flush=True)
    results={world:summary([rows[(world,s)] for s in range(76000,76006)]) for world in ['primary','stress']}
    write(directory/'summary.json',results);print('[StageResult]',stage,json.dumps(results),flush=True)
    return results


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--teacher',type=Path,required=True);parser.add_argument('--workers',type=int,default=8)
    parser.add_argument('--stages',type=int,default=3);parser.add_argument('--updates',type=int,default=4000)
    parser.add_argument('--output',type=Path,default=ROOT/'results/imitation'/NAME)
    cli=parser.parse_args();run=cli.output.resolve();run.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(1);torch.manual_seed(14005);np.random.seed(14005)
    device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    teacher=json.loads(cli.teacher.read_text())['teacher'];families,names=load_plants()
    files=['train_trajectory_policy.py','algorithm/imitation/trajectory_policy.py','utils/trajectory_learning.py',
        'utils/response_learning.py','utils/clearance_rl.py','evaluate_clearance_speed_caps.py']
    protocol=dict(started_at=datetime.now().astimezone().isoformat(),model_number=14,method='raw-target BC + trajectory/motion auxiliary supervision + DAgger',
        actor_inputs='four raw LiDAR frames only; previous selected command used only by explicit rate bounds',
        runtime_map=False,runtime_privileged_state=False,teacher=teacher,teacher_json_sha256=sha(cli.teacher),
        response_families=names,development_seeds=list(range(76000,76006)),development_laps=10,
        final_seeds_reserved=list(range(152000,152024)),final_scores_used_for_selection=False,
        physical_vehicle_validated=False,stages=cli.stages,updates=cli.updates,
        source_sha256={f:sha(ROOT/f) for f in files},old_model_sha256={str(p.relative_to(REPO)):sha(p)
            for n in [8,9,10,11,13] for p in (ROOT/'results/imitation').glob(str(n)+'_*/sim2real/driving_policy.ts')})
    manifest=run/'protocol.json'
    if manifest.exists():
        old=json.loads(manifest.read_text())
        if any(old[k]!=protocol[k] for k in ['source_sha256','teacher_json_sha256','stages','updates']):
            raise ValueError('Cannot mix changed training protocol with old checkpoints')
        protocol=old
    else:
        write(manifest,protocol)
        for f in files:
            dest=run/'backup'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/f,dest)
    actor=TrajectoryPolicy();actor.initialize(torch.jit.load(str(next((ROOT/'results/imitation').glob('8_*/sim2real/driving_policy.ts')))))
    directories=[];history=[];best_key=(-1,-1,-1e6);best_stage=None
    for stage in range(cli.stages+1):
        policy=run/f'stages/stage{stage-1}/driving_policy.ts' if stage else None
        directories.append(collect(run,stage,teacher,families,cli.workers,policy))
        data=FrameData(directories,14005+stage);write(run/f'data/stage{stage}_audit.json',dict(frames=data.frames,episodes=data.audit))
        if stage==0 and len(data.episodes)<18:raise RuntimeError('Insufficient complete expert episodes')
        if stage and not (run/f'checkpoints/stage{stage}.pt').exists():
            previous=torch.load(run/f'checkpoints/stage{stage-1}.pt',map_location='cpu');actor.load_state_dict(previous['actor'])
        train(actor,data,run,stage,cli.updates if stage==0 else cli.updates//2,device)
        target=run/f'stages/stage{stage}/driving_policy.ts'
        if not target.exists():export_trajectory_policy(actor,target)
        result=evaluate(target,run,stage,families,cli.workers)
        a,b=result['primary'],result['stress'];key=(min(a['completed'],b['completed']),a['completed']+b['completed'],-(a['mean_lap_s'] or 1e6))
        if key>best_key:
            best_key=key;best_stage=stage;dest=run/'sim2real/driving_policy.ts';dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(target,dest)
        history.append(dict(stage=stage,results=result,selected=best_stage));write(run/'history.json',history)
    for name,value in protocol['old_model_sha256'].items():
        if sha(REPO/name)!=value:raise RuntimeError('Old model was modified')
    selection=dict(model_number=14,selected_stage=best_stage,history=history,
        policy_sha256=sha(run/'sim2real/driving_policy.ts'),selection_complete=True,
        final_validation_complete=False,deployment_ready=False,physical_vehicle_validated=False,
        finished_at=datetime.now().astimezone().isoformat())
    write(run/'selection.json',selection);print('[Selected]',json.dumps(selection),flush=True)


if __name__=='__main__':main()
