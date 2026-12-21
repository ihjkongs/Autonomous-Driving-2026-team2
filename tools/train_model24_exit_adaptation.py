"""Additional recovery BC with the December 7 response and rolling observations.

Privileged shooting expert labels the perturbed states. Recorded real commands
are not used as expert labels. Existing complete expert data is rehearsed.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from multiprocessing import get_context
import json
from pathlib import Path
import sys
import time
import numpy as np
import torch

REPO=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(REPO/'src/f1tenth'),str(REPO/'tools')]
from model24_exit_sensor import ObservationStressEnvironment
from model24_exit_experiment import NEW,BASE
from utils.body_clearance import RasterBodyClearance
from train_clearance_rl import MAP,ROOT,load_plants
from train_clearance_rl import StandalonePolicy
from utils.response_learning import randomized_parameters
from utils.robust_predictive_teacher import RobustPredictiveTeacher
from utils.trajectory_learning import trajectory_auxiliary
from train_trajectory_policy import FrameData
from train_robust_trajectory_policy import train
from finetune_counterexample_network import SafeGlobalData,MixedData
from algorithm.imitation.multiscale_trajectory_policy import MultiscaleTrajectoryPolicy
from export_model24_exit import ExitPolicy

MASK=REPO/'reports/fixtures/model24_clipped_returns_cap6_20261207.npz'


class NormalizedRehearsal(SafeGlobalData):
    def batch(self,count=128):
        values=super().batch(count)
        values[1]=values[1]/np.array([1.12,.97],np.float32)
        return values


def collect(job):
    file=Path(job['destination'])/'episode.npz'
    if file.exists():return json.loads(file.with_suffix('.json').read_text())
    torch.set_num_threads(1)
    env=ObservationStressEnvironment(RasterBodyClearance(MAP),MASK,max_steps=3600)
    teacher_options=json.loads((ROOT/'results/imitation/21_bc_multiscale_adversarial_dagger_1080_270_8mps_4frames/protocol.json').read_text())['teacher']
    obs,previous=env.reset(job['seed'],job['parameters'],laps=1)
    teacher=RobustPredictiveTeacher(env.native.track,job['parameters'],env.args,teacher_options)
    runner=StandalonePolicy(job['policy']) if job.get('policy') else None
    rng=np.random.RandomState(job['seed']);perturb=np.zeros(2)
    scans=[];targets=[];auxiliary=[];valid=[];clearance=[];states=[];commands=[];old_commands=[]
    for step in range(env.max_steps):
        action=teacher.command(env.raw,env.car.state)
        aux,distance=trajectory_auxiliary(teacher,env.car.state)
        gap=float(env.geometry.distance([env.car.state[:2]],[env.car.state[4]])[0])
        target=teacher.target.copy()/np.array([1.12,.97],np.float32)
        scans.append(obs[-1080:].astype(np.float16));targets.append(target);auxiliary.append(aux)
        valid.append(gap>.04 and distance<.65);clearance.append(gap);states.append(env.car.state.copy())
        if runner is not None:
            student=np.asarray(runner.predict(obs[-1080:],step*.025),np.float32)
            if step>20 and rng.rand()>.12 and gap>.07 and distance<.45:action=student
            runner.record_command(*action)
        elif job['perturb']:
            perturb=.94*perturb+rng.normal(0.,[.006,.03])
            action=np.clip(action+perturb*np.clip((gap-.09)/.12,0,1),[-.48,0],[.48,8])
        teacher.steer,teacher.speed=map(float,action)
        old_commands.append(previous.copy());commands.append(action.copy())
        (obs,previous),_,done,row=env.step(action)
        if done:break
    env.close();row.pop('trace',None)
    row.update(data_kind='dagger_precontact_queries',verified_complete_expert_lap=False,
        behavior='privileged expert with deliberate command perturbations' if job['perturb'] else 'privileged expert',
        observations='rolling 18.75ms plus recorded cap6 overrange masks, actor only',
        valid_expert_queries=int(np.count_nonzero(valid)),job=job,
        target_normalization='inverse Model24 1.12 steering / .97 speed multiplier')
    file.parent.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(file,scans=np.asarray(scans),targets=np.asarray(targets,np.float32),
        auxiliary=np.asarray(auxiliary,np.float32),valid=np.asarray(valid),clearance=np.asarray(clearance),states=np.asarray(states),
        previous=np.asarray(old_commands,np.float32),applied=np.asarray(commands,np.float32))
    file.with_suffix('.json').write_text(json.dumps(row,indent=2)+'\n')
    return row


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--episodes',type=int,default=18)
    p.add_argument('--updates',type=int,default=2000);p.add_argument('--workers',type=int,default=6)
    p.add_argument('--stage',type=int,default=1);p.add_argument('--policy',type=Path)
    p.add_argument('--collect-only',action='store_true')
    a=p.parse_args();torch.set_num_threads(1);torch.manual_seed(407250)
    run=ROOT/'results/model24_exit_adaptation_20261207';run.mkdir(parents=True,exist_ok=True)
    families=load_plants()[0];current=json.loads(NEW.read_text())['parameters']
    jobs=[]
    for i in range(a.episodes):
        seed=(407250+i if a.stage==1 else 407100+i if i<(8 if a.stage>=3 else 4) else 407300+(a.stage-2)*100+i)
        base=current if i%3 else families[0]
        directory='recovery' if a.stage==1 else f'recovery_stage{a.stage}'
        jobs.append(dict(destination=str(run/f'data/{directory}/episode{seed}'),seed=seed,
            parameters=(list(current) if i<(4 if a.stage==2 else 8) and a.stage>1 else randomized_parameters(base,seed,.8).tolist()),
            perturb=bool(i%2),policy=str(a.policy.resolve()) if a.policy else None))
    with ProcessPoolExecutor(a.workers,mp_context=get_context('spawn')) as pool:
        for future in as_completed([pool.submit(collect,j) for j in jobs]):
            row=future.result();print('[collect]',row['seed'],row['outcome'],row['valid_expert_queries'],flush=True)
    if a.collect_only:return
    directories=[run/'data/recovery']+[run/f'data/recovery_stage{s}' for s in range(2,a.stage+1)]
    recovery=FrameData(directories,407250 if a.stage==1 else 407250+a.stage)
    source=ROOT/'results/imitation/17_bc_multiscale_1080_270_robust_teacher_8mps_dagger_4frames'
    # Stage1 intentionally preserves the first completed experiment, whose old
    # rehearsal labels were not rescaled. Stage2 corrects this normalization;
    # retain both checkpoints and this distinction for reproducibility.
    rehearsal_type=SafeGlobalData if a.stage==1 else NormalizedRehearsal
    rehearsal=rehearsal_type(sorted((source/'data').glob('stage[0-9]')),407251)
    data=MixedData(rehearsal,recovery)
    (run/f'data_audit_stage{a.stage}.json').write_text(json.dumps(dict(rehearsal=rehearsal.audit,recovery=recovery.audit),indent=2))
    frozen=torch.jit.load(str(BASE/'driving_policy_decel6.ts')).eval()
    actor=MultiscaleTrajectoryPolicy();actor.load_state_dict(frozen.base.state_dict())
    if a.policy:actor.load_state_dict(torch.jit.load(str(a.policy)).base.state_dict())
    device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    train(actor,data,run,a.stage,a.updates,device)
    # Both candidates are genuine full-CNN adaptations. Controller ablations
    # remain separate so a failed controller is not hidden by new weights.
    frozen.base.load_state_dict(actor.state_dict())
    extra={'metadata.json':''};torch.jit.load(str(BASE/'driving_policy_decel6.ts'),_extra_files=extra)
    metadata=json.loads(extra['metadata.json']);metadata.update(retrained=True,
        training='additional privileged recovery BC + safe rehearsal; full CNN trainable',
        training_run=str(run.relative_to(REPO)),hidden_size=59,physical_vehicle_validated=False)
    out=REPO/'reports/data/model24_exit_20261207/candidates'
    for name,blend,preview,boost,motion,persistence in [('adapted',0.,0.,0.,0.,.035),('adapted_exit',1.,.12,1.,1.,.2)]:
        model=ExitPolicy(frozen,blend,preview,boost,0.,motion,persistence).eval()
        path=out/(name+('' if a.stage==1 else f'_s{a.stage}')+'.ts')
        torch.jit.save(torch.jit.script(model),str(path),_extra_files={'metadata.json':json.dumps(metadata)})
        print('[export]',path,flush=True)


if __name__=='__main__':main()
