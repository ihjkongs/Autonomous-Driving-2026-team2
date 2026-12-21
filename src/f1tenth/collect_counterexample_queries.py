"""Expert labels on exact failure roll-ins, with a larger PLANNING margin only."""
from collections import deque
import json
from pathlib import Path
import pickle
import numpy as np
import torch

from train_clearance_rl import ROOT,MAP
from utils.body_clearance import RasterBodyClearance
from utils.clearance_rl import ClearanceEnvironment
from utils.robust_predictive_teacher import RobustPredictiveTeacher
from utils.trajectory_learning import trajectory_auxiliary
from utils.response_counterexamples import restore,restore_runner
from search_clearance_policy import write


def collect(job):
    torch.set_num_threads(1);directory=Path(job['destination']);manifest=directory/'episode.json'
    if manifest.exists():return json.loads(manifest.read_text())
    with Path(job['snapshot']).open('rb') as stream:data=pickle.load(stream)
    geometry=RasterBodyClearance(MAP);env=ClearanceEnvironment(geometry,max_steps=24000)
    try:
        observation=restore(env,data);env.max_steps=160
        runner=restore_runner(job['policy'],data)
        teacher=RobustPredictiveTeacher(env.native.track,data['parameters'],env.args,job['teacher'])
        teacher.steer=float(env.previous[0]*.48);teacher.speed=float((env.previous[1]+1.)*4.)
        past=np.column_stack([data['response_s'],data['response_v']])
        teacher.command_history=deque([x.copy() for x in past[-17:-1]],maxlen=16)
        rng=np.random.RandomState(job['seed'])
        # These three unlabelled frames provide the exact temporal input for
        # the first valid query. They are never taught as zero commands.
        scans=[x.copy().astype(np.float16) for x in list(runner.history)[-3:]]
        targets=[np.zeros(2,np.float32) for _ in scans];auxiliary=[np.zeros(16,np.float32) for _ in scans]
        valid=[False]*len(scans);clearance=[1.]*len(scans);previous=[np.zeros(2,np.float32) for _ in scans]
        applied=[np.zeros(2,np.float32) for _ in scans];teacher_steps=0
        for index in range(160):
            expert=teacher.command(env.raw,env.car.state)
            aux,distance=trajectory_auxiliary(teacher,env.car.state)
            gap=float(geometry.distance([env.car.state[:2]],[env.car.state[4]])[0])
            scan=np.clip(observation[-1080:]+rng.normal(0.,job['input_noise'],1080),0.,30.).astype(np.float32)
            learner=np.asarray(runner.predict(scan,(data['absolute_step']+index)*.025),np.float32)
            learner[1]=np.clip(learner[1],0.,data['cap'])
            intervene=gap<.13 or rng.rand()<.5
            command=expert if intervene else learner;teacher_steps+=int(intervene)
            command[1]=min(command[1],data['cap']);runner.record_command(*command)
            scans.append(scan.astype(np.float16));targets.append(teacher.target.copy());auxiliary.append(aux)
            valid.append(gap>.025 and distance<.65);clearance.append(gap);previous.append(env.previous.copy());applied.append(command.copy())
            teacher.steer,teacher.speed=map(float,command)
            (observation,_),_,done,row=env.step(command)
            if done:break
        directory.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(directory/'episode.npz',scans=np.asarray(scans),targets=np.asarray(targets,np.float32),
            auxiliary=np.asarray(auxiliary,np.float32),valid=np.asarray(valid,bool),clearance=np.asarray(clearance,np.float32),
            previous=np.asarray(previous,np.float32),applied=np.asarray(applied,np.float32))
        row.pop('trace',None);row.update(data_kind='dagger_precontact_queries',verified_complete_expert_lap=False,
            valid_expert_queries=int(np.count_nonzero(valid)),source_counterexample=data['name'],
            teacher_steps=teacher_steps,planning_extra_margin_m=.03,local_training_only=True,
            full_lap_completion_claim=False,policy=job['policy'])
        write(manifest,row);return row
    finally:env.close()
