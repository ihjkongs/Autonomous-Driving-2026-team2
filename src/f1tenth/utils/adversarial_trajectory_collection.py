"""Fresh full-lap DAgger roll-ins, including difficult standing starts and sensor noise."""
from pathlib import Path
import hashlib
import json
import os
import numpy as np
import torch

from train_clearance_rl import MAP,StandalonePolicy
from utils.robust_predictive_teacher import RobustPredictiveTeacher
from utils.trajectory_learning import trajectory_auxiliary
from utils.clearance_rl import ClearanceEnvironment
from utils.body_clearance import RasterBodyClearance
from search_clearance_policy import write


def collect_episode(job):
    torch.set_num_threads(1)
    directory=Path(job['destination']);manifest=directory/'episode.json'
    signature=hashlib.sha256(json.dumps(job,sort_keys=True).encode()).hexdigest()
    if manifest.exists():
        row=json.loads(manifest.read_text())
        if row['job_sha256']!=signature:raise ValueError('Changed collection job')
        return row
    env=ClearanceEnvironment(RasterBodyClearance(MAP),max_steps=12000)
    try:
        obs,previous=env.reset(job['seed'],job['parameters'],job['laps'],noise=job.get('noise_sigma_m',0.))
        teacher=RobustPredictiveTeacher(env.native.track,job['parameters'],env.args,job['teacher'])
        runner=StandalonePolicy(job['policy']) if job.get('policy') else None
        rng=np.random.RandomState(job['seed']+511);noise=np.zeros(2)
        scans=[];targets=[];auxiliary=[];valid=[];applied=[];old=[];gaps=[];teacher_steps=0
        for step in range(env.max_steps):
            expert=teacher.command(env.raw,env.car.state)
            aux,distance=trajectory_auxiliary(teacher,env.car.state)
            gap=float(env.geometry.distance([env.car.state[:2]],[env.car.state[4]])[0])
            command=expert.copy()
            if runner:
                learner=np.asarray(runner.predict(obs[-1080:],step*.025),np.float32)
                use_teacher=rng.rand()<job['beta'] or (job['supervise_danger'] and (gap<.09 or distance>.25))
                command=expert if use_teacher else learner;teacher_steps+=int(use_teacher);runner.record_command(*command)
            elif job['perturb']:
                noise=.94*noise+rng.normal(0.,[.004,.025])
                command=command+noise*min(1.,max(0.,(gap-.08)/.12))
                command[0]=np.clip(command[0],-.48,.48);command[1]=np.clip(command[1],0.,8.)
            scans.append(obs[-1080:].astype(np.float16));targets.append(teacher.target.copy());auxiliary.append(aux)
            valid.append(gap>.025 and distance<.65);applied.append(command.copy());old.append(previous.copy());gaps.append(gap)
            teacher.steer,teacher.speed=map(float,command)
            (obs,previous),_,done,row=env.step(command)
            if done:break
        directory.mkdir(parents=True,exist_ok=True);temp=directory/'episode.npz.partial'
        with temp.open('wb') as stream:np.savez_compressed(stream,scans=np.asarray(scans),targets=np.asarray(targets,np.float32),
            auxiliary=np.asarray(auxiliary,np.float32),valid=np.asarray(valid,bool),previous=np.asarray(old,np.float32),
            applied=np.asarray(applied,np.float32),clearance=np.asarray(gaps,np.float32))
        os.replace(temp,directory/'episode.npz')
        row.pop('trace',None);row.update(frames=len(scans),valid_expert_queries=int(np.count_nonzero(valid)),
            data_kind='dagger_precontact_queries' if runner else 'perturbed_teacher' if job['perturb'] else 'teacher',
            verified_complete_expert_lap=not runner and row['outcome']=='complete',teacher_steps=teacher_steps,
            failed_student_prefix_retained=bool(runner and row['outcome']!='complete'),job_sha256=signature,
            teacher_kind='RobustPredictiveTeacher',policy=job.get('policy'),noise_sigma_m=job.get('noise_sigma_m',0.),standing_start_warm_teacher_steps=0)
        write(manifest,row);return row
    finally:env.close()
