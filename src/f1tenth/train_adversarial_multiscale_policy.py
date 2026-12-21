"""Full neural DAgger after local recovery: diverse full laps and standing starts."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from datetime import datetime
import json
from multiprocessing import get_context
import shutil
import time
import torch

from train_clearance_rl import ROOT,sha,load_plants,summary
from utils.response_learning import randomized_parameters
from utils.adversarial_trajectory_collection import collect_episode
from train_trajectory_policy import FrameData
from finetune_counterexample_network import SafeGlobalData,MixedData
from train_robust_trajectory_policy import train
from algorithm.imitation.multiscale_trajectory_policy import MultiscaleTrajectoryPolicy,export_multiscale
from search_counterexample_policy import development
from search_clearance_policy import write,atomic_copy

NAME='21_bc_multiscale_adversarial_dagger_1080_270_8mps_4frames'


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--workers',type=int,default=8)
    parser.add_argument('--stages',type=int,default=3);parser.add_argument('--updates',type=int,default=2500);cli=parser.parse_args()
    source_dir=next((ROOT/'results/imitation').glob('20_*'));source=source_dir/'sim2real/driving_policy.ts'
    if not (source_dir/'selection.json').exists():raise ValueError('Finish Model20 first')
    base_dir=next((ROOT/'results/imitation').glob('17_*'));families,_=load_plants()
    teacher=dict(json.loads((base_dir/'protocol.json').read_text())['teacher'],planning_extra_margin=.03)
    run=ROOT/'results/imitation'/NAME;run.mkdir(parents=True,exist_ok=True)
    files=['train_adversarial_multiscale_policy.py','utils/adversarial_trajectory_collection.py',
           'finetune_counterexample_network.py','train_robust_trajectory_policy.py','utils/robust_predictive_teacher.py',
           'algorithm/imitation/multiscale_trajectory_policy.py']
    protocol=dict(model_number=21,started_at=datetime.now().astimezone().isoformat(),source_model20_sha256=sha(source),
        method='Full-CNN DAgger on full fresh lap roll-ins, difficult standing starts and explicit LiDAR noise',
        all_cnn_parameters_trainable=True,physical_simulator_changed=False,external_runtime_guard=False,
        teacher=teacher,stages=cli.stages,updates=cli.updates,development_seeds=list(range(181000,181006)),
        development_seeds_also_exposed_to_training=True,final_seeds_reserved=list(range(214000,214024)),
        noise_final_seeds_reserved=list(range(222000,222024)),
        source_sha256={f:sha(ROOT/f) for f in files},physical_vehicle_validated=False)
    path=run/'protocol.json'
    if path.exists():
        saved=json.loads(path.read_text())
        for k in ['source_model20_sha256','source_sha256','stages','updates']:
            if saved[k]!=protocol[k]:raise ValueError('Changed resume protocol')
    else:
        write(path,protocol)
        for f in files:
            dest=run/'backup'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/f,dest)
    torch.set_num_threads(1);torch.manual_seed(21005);device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    actor=MultiscaleTrajectoryPolicy();actor.load_state_dict(torch.jit.load(str(source)).state_dict())
    global_data=SafeGlobalData(sorted((base_dir/'data').glob('stage[0-9]')),21005)
    directories=[source_dir/'data/recovery'];history=[];best_key=(-1,-1,-1e6);selected=0
    for stage in range(1,cli.stages+1):
        policy=source if stage==1 else run/f'stages/stage{stage-1}/driving_policy.ts'
        directory=run/f'data/stage{stage}';jobs=[]
        # Previously failed DEVELOPMENT starts are explicitly training-exposed.
        for world in ['primary','stress']:
            for i,seed in enumerate(range(181000,181006)):
                p=families[0] if world=='primary' else randomized_parameters(families[i%3],seed,1.25).tolist()
                jobs.append(dict(seed=seed,parameters=list(p),noise_sigma_m=0.,key=f'{world}_{seed}'))
        for i,seed in enumerate(range(21100000+stage*1000,21100036+stage*1000)):
            jobs.append(dict(seed=seed,parameters=randomized_parameters(families[i%3],seed,1.25).tolist(),
                noise_sigma_m=.008 if i%2 else 0.,key=f'varied_{seed}'))
        for j in jobs:
            j.update(destination=str(directory/('episode'+j.pop('key'))),laps=1,policy=str(policy),
                teacher=teacher,beta=[.25,.1,0.][min(stage-1,2)],supervise_danger=stage==1,perturb=False)
        rows=[]
        with ProcessPoolExecutor(cli.workers,mp_context=get_context('spawn')) as pool:
            futures=[pool.submit(collect_episode,j) for j in jobs]
            for future in as_completed(futures):
                row=future.result();rows.append(row);print('[Collect]',stage,len(rows),'/48',row['outcome'],row['valid_expert_queries'],flush=True)
        write(run/f'collection_stage{stage}.json',dict(summary=summary(rows),episodes=rows))
        directories.append(directory);recovery=FrameData(directories,21005+stage);data=MixedData(global_data,recovery)
        write(run/f'data/audit_stage{stage}.json',dict(global_safe=global_data.audit,dagger=recovery.audit))
        if stage>1:actor.load_state_dict(torch.jit.load(str(policy)).state_dict())
        train(actor,data,run,stage,cli.updates,device)
        target=run/f'stages/stage{stage}/driving_policy.ts'
        if not target.exists():export_multiscale(actor,target)
        result=development(target,run/f'development/stage{stage}.json',families,cli.workers)
        a,b=result['primary'],result['stress'];key=(min(a['completed'],b['completed']),a['completed']+b['completed'],-(a['mean_lap_s'] or 1e6))
        if key>best_key:
            best_key=key;selected=stage;atomic_copy(target,run/'sim2real/driving_policy.ts')
        history.append(dict(stage=stage,results=result,selected=selected));write(run/'history.json',history)
        print('[StageResult]',stage,json.dumps(result),flush=True)
        if key[0]==6 and -key[2]<=15.5:break
    write(run/'selection.json',dict(model_number=21,selected_stage=selected,history=history,
        policy_sha256=sha(run/'sim2real/driving_policy.ts'),final_validation_complete=False,
        deployment_ready=False,physical_vehicle_validated=False,finished_at=datetime.now().astimezone().isoformat()))
    print('[Selected]',selected,flush=True)


if __name__=='__main__':main()
