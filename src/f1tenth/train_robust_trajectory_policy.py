"""Model17: multi-resolution LiDAR student of the fast robust predictive teacher."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from datetime import datetime
import json
from multiprocessing import get_context
import shutil
import time

import numpy as np
import torch

from train_clearance_rl import ROOT,REPO,load_plants,sha,summary
from train_trajectory_policy import FrameData,save_torch
from utils.response_learning import randomized_parameters
from utils.robust_trajectory_collection import collect_episode
from algorithm.imitation.multiscale_trajectory_policy import MultiscaleTrajectoryPolicy,export_multiscale
from evaluate_clearance_speed_caps import initialize_worker,evaluate_episode
from search_clearance_policy import write

NAME='17_bc_multiscale_1080_270_robust_teacher_8mps_dagger_4frames'


def collect(run,stage,teacher,families,workers,policy=None):
    count=36 if stage==0 else 24;directory=run/f'data/stage{stage}';jobs=[]
    for i,seed in enumerate(range(870000+stage*1000,870000+stage*1000+count)):
        jobs.append(dict(destination=str(directory/f'episode{seed}'),seed=seed,
            parameters=randomized_parameters(families[i%3],seed,1.25).tolist(),teacher=teacher,
            laps=2 if stage==0 else 1,policy=str(policy) if policy else None,
            beta=[0.,.15,.05,0.,0.][min(stage,4)],supervise_danger=stage in [1,2],
            perturb=stage==0 and i%2==1))
    rows=[]
    with ProcessPoolExecutor(workers,mp_context=get_context('spawn')) as pool:
        futures=[pool.submit(collect_episode,j) for j in jobs]
        for future in as_completed(futures):
            row=future.result();rows.append(row);print('[Collect]',stage,len(rows),'/',count,row['outcome'],row['valid_expert_queries'],flush=True)
    write(run/f'collection_stage{stage}.json',dict(summary=summary(rows),episodes=rows));return directory


def train(actor,data,run,stage,updates,device):
    actor.to(device).train();opt=torch.optim.AdamW(actor.parameters(),lr=1.5e-4 if stage==0 else 6e-5,weight_decay=1e-5)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(opt,updates,eta_min=7e-6)
    checkpoint=run/f'checkpoints/stage{stage}.pt';first=1
    if checkpoint.exists():
        saved=torch.load(checkpoint,map_location=device);actor.load_state_dict(saved['actor']);opt.load_state_dict(saved['optimizer'])
        schedule.load_state_dict(saved['scheduler']);data.rng.set_state(saved['data_rng']);torch.set_rng_state(saved['torch_rng'].cpu())
        if device.type=='cuda':torch.cuda.set_rng_state(saved['cuda_rng'].cpu())
        first=saved['step']+1
    losses=[];start=time.monotonic()
    with (run/'training.jsonl').open('a') as log:
        for step in range(first,updates+1):
            x,y,aux=[torch.from_numpy(v).to(device) for v in data.batch()]
            x=(x+.006*torch.randn_like(x)).clamp(0.,30.)
            prediction,estimates=actor.targets(x)
            action_loss=((prediction-y)*torch.tensor([18.,1.],device=device)).square().mean()
            geometry_loss=30.*(estimates[:,:14]-aux[:,:14]).square().mean()
            motion_loss=4.*(estimates[:,14:]-aux[:,14:]).square().mean()
            loss=action_loss+geometry_loss+motion_loss
            opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(actor.parameters(),1.)
            opt.step();schedule.step();losses.append(float(loss.detach()))
            if step%200==0 or step==updates:
                row=dict(stage=stage,step=step,updates=updates,loss=float(np.mean(losses[-200:])),elapsed_s=time.monotonic()-start)
                print('[Train]',json.dumps(row),flush=True);log.write(json.dumps(row)+'\n');log.flush()
                save_torch(checkpoint,dict(actor=actor.state_dict(),optimizer=opt.state_dict(),scheduler=schedule.state_dict(),
                    data_rng=data.rng.get_state(),torch_rng=torch.get_rng_state(),cuda_rng=torch.cuda.get_rng_state() if device.type=='cuda' else None,step=step))
    actor.cpu().eval()


def evaluate(file,run,stage,families,workers):
    rows={};todo=[];digest=sha(file);directory=run/f'development/stage{stage}'
    for world in ['primary','stress']:
        for i,seed in enumerate(range(79000,79006)):
            p=families[0] if world=='primary' else randomized_parameters(families[i%3],seed,1.25).tolist()
            path=directory/f'{world}/{seed}.json'
            if path.exists():
                row=json.loads(path.read_text())
                if row['policy_sha256']!=digest:raise ValueError('Changed cached development policy')
                rows[(world,seed)]=row
            else:todo.append((world,seed,path,(str(file),digest,seed,list(p),8.,10)))
    with ProcessPoolExecutor(workers,mp_context=get_context('spawn'),initializer=initialize_worker) as pool:
        futures={pool.submit(evaluate_episode,item[-1]):item for item in todo}
        for future in as_completed(futures):
            world,seed,path,job=futures[future];row=future.result();write(path,row);rows[(world,seed)]=row
            print('[Development]',stage,world,seed,row['outcome'],round(row['progress_laps'],3),flush=True)
    result={world:summary([rows[(world,s)] for s in range(79000,79006)]) for world in ['primary','stress']}
    write(directory/'summary.json',result);print('[StageResult]',stage,json.dumps(result),flush=True);return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--workers',type=int,default=8)
    parser.add_argument('--updates',type=int,default=6000);parser.add_argument('--stages',type=int,default=4);cli=parser.parse_args()
    torch.set_num_threads(1);torch.manual_seed(17005);device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    run=ROOT/'results/imitation'/NAME;run.mkdir(parents=True,exist_ok=True)
    teacher_file=ROOT/'results/advanced_teacher_20261205/frozen_teacher.json'
    teacher_info=json.loads(teacher_file.read_text())
    if not teacher_info['passes_all_development']:raise ValueError('Require the new expert to pass10lap development')
    teacher=teacher_info['teacher'];families,_=load_plants()
    source=next((ROOT/'results/imitation').glob('14_*/sim2real/driving_policy.ts'))
    files=['train_robust_trajectory_policy.py','algorithm/imitation/multiscale_trajectory_policy.py',
           'utils/robust_trajectory_collection.py','utils/robust_predictive_teacher.py']
    protocol=dict(model_number=17,started_at=datetime.now().astimezone().isoformat(),teacher=teacher,
        teacher_sha256=sha(teacher_file),teacher_development=teacher_info['development'],
        warm_start_model14_sha256=sha(source),lidar_spatial_branches=[1080,270],frames=4,
        runtime_inputs='raw LiDAR plus internal previous selected command only',runtime_map_or_true_state=False,
        development_seeds=list(range(79000,79006)),development_laps=10,final_seeds_reserved=list(range(158000,158024)),
        target_primary_lap_s=15.5,required_development_completions=12,
        stages=cli.stages,updates=cli.updates,physical_vehicle_validated=False,
        source_sha256={f:sha(ROOT/f) for f in files})
    path=run/'protocol.json'
    if path.exists():
        old=json.loads(path.read_text())
        for key in ['source_sha256','teacher_sha256','updates','stages','warm_start_model14_sha256']:
            if old[key]!=protocol[key]:raise ValueError('Changed resume protocol')
    else:
        write(path,protocol)
        for f in files:
            dest=run/'backup'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/f,dest)
    actor=MultiscaleTrajectoryPolicy();actor.initialize(torch.jit.load(str(source)))
    directories=[];history=[];best_key=(-1,-1,-1e6);selected=None
    for stage in range(cli.stages+1):
        policy=run/f'stages/stage{stage-1}/driving_policy.ts' if stage else None
        directories.append(collect(run,stage,teacher,families,cli.workers,policy))
        data=FrameData(directories,17005+stage);write(run/f'data/stage{stage}_audit.json',dict(frames=data.frames,episodes=data.audit))
        if stage==0 and len(data.episodes)<18:raise RuntimeError('Insufficient verified complete expert episodes')
        if stage and not (run/f'checkpoints/stage{stage}.pt').exists():actor.load_state_dict(torch.load(run/f'checkpoints/stage{stage-1}.pt',map_location='cpu')['actor'])
        train(actor,data,run,stage,cli.updates if stage==0 else cli.updates//2,device)
        target=run/f'stages/stage{stage}/driving_policy.ts'
        if not target.exists():export_multiscale(actor,target)
        results=evaluate(target,run,stage,families,cli.workers)
        a,b=results['primary'],results['stress'];key=(min(a['completed'],b['completed']),a['completed']+b['completed'],-(a['mean_lap_s'] or 1e6))
        if key>best_key:
            best_key=key;selected=stage;dest=run/'sim2real/driving_policy.ts';dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(target,dest)
        history.append(dict(stage=stage,results=results,selected=selected));write(run/'history.json',history)
        if a['completed']==b['completed']==6 and a['mean_lap_s']<=15.5:break
    write(run/'selection.json',dict(model_number=17,selected_stage=selected,history=history,policy_sha256=sha(run/'sim2real/driving_policy.ts'),
        final_validation_complete=False,deployment_ready=False,physical_vehicle_validated=False,finished_at=datetime.now().astimezone().isoformat()))
    print('[Selected]',selected,flush=True)


if __name__=='__main__':main()
