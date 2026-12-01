"""Track-specific BC/DAgger, episode-disjoint seeds and frozen final evaluation.

A known single map is deliberately used for both learning and evaluation.
Validation is of new initial states and randomized response, not unseen tracks.
"""
import argparse,hashlib,json,pickle,random,shutil,time
from pathlib import Path
import numpy as np
import torch
from train_small_map_policy import configuration,train
from algorithm.imitation.lidar_policy import TemporalLidarPolicy
from train_recovery import export_actor
from export_driving_policy import export
from utils.expert_config import ROOT
from utils.small_map_learning import collect,DiskSampler
from utils.policy_evaluation import evaluate_policy,selection_key

NAME='Qualifying_20261201'

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--experiment',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--initial-updates',type=int,default=12000);p.add_argument('--round-updates',type=int,default=4000)
    p.add_argument('--rounds',type=int,default=3);p.add_argument('--workers',type=int,default=6)
    cli=p.parse_args();run=cli.output.resolve();run.mkdir(parents=True,exist_ok=False)
    args=configuration(cli.experiment);args.evaluation_laps=3
    backup=run/'backup';backup.mkdir()
    with (backup/'args.pkl').open('wb') as f:pickle.dump(args,f)
    shutil.copy2(cli.experiment,backup/'experiment.yaml')
    warm=next((ROOT/'results/imitation').glob('7_*'))/'sim2real/driving_policy.ts'
    torch.set_num_threads(1);torch.manual_seed(8101);np.random.seed(8101);random.seed(8101)
    actor=TemporalLidarPolicy();actor.load_state_dict(torch.jit.load(str(warm),map_location='cpu').actor.state_dict());device=torch.device('cuda' if torch.cuda.is_available() else 'cpu');actor=actor.to(device)
    protocol=dict(input='1080 raw rays x4 chronological frames, internal avgpool4 ->270 features/frame; no pose/map input',initialization='Transfer model7 encoder and action head, fine-tune all parameters against newly verified qualifying teacher',warm_start_sha256=hashlib.sha256(warm.read_bytes()).hexdigest(),training_seeds=list(range(8100,8124)),development_seeds=list(range(8200,8208)),final_seeds=list(range(8300,8320)),same_map_specialization=True,teacher_during_inference=False,physical_vehicle_validated=False,device=str(device),expert_parameters=dict(args.expert_parameters),experiment_sha256=hashlib.sha256(cli.experiment.read_bytes()).hexdigest(),source_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in ['train_qualifying_policy.py','train_small_map_policy.py','utils/small_map_learning.py','utils/rule_based.py','utils/env.py','utils/policy_evaluation.py','algorithm/imitation/lidar_policy.py']})
    (run/'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n')
    collect(args,[NAME],[],run/'data/base',workers=cli.workers,laps=2,seeds=protocol['training_seeds'])
    samplers=[DiskSampler(run/'data/base',8101,[NAME],[])];best=None;stages=[]
    with (run/'training_metrics.jsonl').open('w') as log:
        for stage in range(cli.rounds+1):
            if stage:
                actor.load_state_dict(torch.load(run/'best_weights.pt',map_location=device))
                target=run/f'data/recovery{stage}'
                collect(args,[NAME],[],target,workers=cli.workers,laps=2,recovery_actor=run/'sim2real/driving_policy.ts',recovery_scale=run/'sim2real/agent_obs_scale.pkl',beta=[.25,.15,.05][min(stage-1,2)],seeds=tuple(range(8400+stage*100,8424+stage*100)))
                samplers.append(DiskSampler(target,8101+stage,[NAME],[]))
            stats=train(actor,samplers,cli.initial_updates if stage==0 else cli.round_updates,256,device,1e-4 if stage==0 else 5e-5,stage,log)
            directory=run/f'stages/{stage}';export_actor(actor,directory,args)
            summary,rows=evaluate_policy(args,directory/'actor.pt',directory/'agent_obs_scale.pkl',[NAME],protocol['development_seeds'],['cl_grid_static','cl_random_static'],directory/'development',workers=cli.workers)
            if summary['counts']['error']:raise RuntimeError('Development infrastructure error')
            key=selection_key(summary)
            if best is None or key>best:
                best=key;torch.save(actor.state_dict(),run/'best_weights.pt');export_actor(actor,run/'sim2real',args);best_stage=stage
            record=dict(stage=stage,training=stats,development=summary,best_stage=best_stage)
            stages.append(record);(run/'stages.json').write_text(json.dumps(stages,indent=2)+'\n');print('[Stage]',json.dumps(record),flush=True)
    metadata=export(run,run/'sim2real/driving_policy.ts')
    args.evaluation_laps=5
    summary,rows=evaluate_policy(args,run/'sim2real/driving_policy.ts',None,[NAME],protocol['final_seeds'],['cl_grid_static','cl_random_static'],run/'evaluation_final',workers=cli.workers)
    result=dict(best_stage=best_stage,final=summary,contract=metadata,physical_vehicle_validated=False,same_map_specialization=True,artifact=str((run/'sim2real/driving_policy.ts').relative_to(ROOT)),artifact_sha256=hashlib.sha256((run/'sim2real/driving_policy.ts').read_bytes()).hexdigest(),selection='Best development completion rate, then lap time; final seeds not used for checkpoint selection.')
    (run/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    (ROOT.parents[1]/'reports/model8_qualifying_training_20261201.json').write_text(json.dumps(result,indent=2)+'\n');print('[Final]',json.dumps(result),flush=True)
    if summary['counts']['error']:raise RuntimeError('Final evaluation infrastructure error')
if __name__=='__main__':main()
