"""Teacher queries and pre-contact DAgger prefixes, never privileged actor inputs."""
from pathlib import Path
import json
import hashlib
import os

import numpy as np
import torch

from utils.response_learning import ResponseTeacher,predictive_teacher
from utils.rule_based import nearest_point_on_trajectory
from train_clearance_rl import ROOT,MAP,StandalonePolicy
from utils.body_clearance import RasterBodyClearance
from utils.clearance_rl import ClearanceEnvironment
from search_clearance_policy import write

DISTANCES=np.array([.4,.8,1.2,1.8,2.5,3.5,5.])


class QueryTeacher(ResponseTeacher):
    """Same expert as ResponseTeacher, also expose pre-rate target for training."""
    def command(self,raw,state):
        self.command_history.append(np.array([self.steer,self.speed]))
        future={k:(np.array(v,copy=True) if isinstance(v,(list,np.ndarray)) else v) for k,v in raw.items()}
        horizon=(self.p[3]+.5*self.p[2])*self.horizon_scale
        heading=state[4]+state[6]+state[5]*horizon/2
        future['poses_x'][0]=state[0]+state[3]*np.cos(heading)*horizon
        future['poses_y'][0]=state[1]+state[3]*np.sin(heading)*horizon
        future['poses_theta'][0]=state[4]+state[5]*horizon
        future['poses_x'][0]-=self.rear_offset*np.cos(future['poses_theta'][0])
        future['poses_y'][0]-=self.rear_offset*np.sin(future['poses_theta'][0])
        speed,desired=self.planner.plan(future,self.work)
        steering=np.clip((desired-self.p[1])/self.p[0],-.48,.48)
        target=np.clip((speed-self.p[6])/self.p[5],0.,self.max_speed)
        if self.mpc:
            steering,target=predictive_teacher(state,self.p,np.array([self.steer,self.speed]),
                np.array(self.command_history),steering,target,self.line,self.arc,
                self.distance_map,self.map_origin,self.resolution,
                self.command_acceleration,self.command_deceleration,self.prediction_steering_slew)
        self.target=np.array([steering,target],np.float32)
        self.steer+=np.clip(steering-self.steer,-self.steering_slew*self.dt,self.steering_slew*self.dt)
        self.speed+=np.clip(target-self.speed,-self.command_deceleration*self.dt,self.command_acceleration*self.dt)
        return np.array([self.steer,self.speed],np.float32)


def trajectory_auxiliary(teacher,state):
    _,distance,fraction,index=nearest_point_on_trajectory(state[:2],teacher.line)
    position=teacher.arc[index]+fraction*(teacher.arc[index+1]-teacher.arc[index])
    s=(position+DISTANCES)%teacher.arc[-1]
    x=np.interp(s,teacher.arc,teacher.line[:,0])-state[0]
    y=np.interp(s,teacher.arc,teacher.line[:,1])-state[1]
    c,sn=np.cos(state[4]),np.sin(state[4])
    local=np.column_stack([c*x+sn*y,-sn*x+c*y])
    # Fixed normalization is shared by learning and diagnostics.
    return np.r_[local.reshape(-1)/5.,state[3]/8.,state[2]/.5].astype(np.float32),float(distance)


def collect_episode(job):
    torch.set_num_threads(1)
    directory=Path(job['destination']);manifest=directory/'episode.json'
    signature=hashlib.sha256(json.dumps(job,sort_keys=True).encode()).hexdigest()
    if manifest.exists():
        saved=json.loads(manifest.read_text())
        if saved.get('job_sha256')!=signature:raise ValueError('Changed cached collection job')
        return saved
    env=ClearanceEnvironment(RasterBodyClearance(MAP),max_steps=12000)
    try:
        obs,previous=env.reset(job['seed'],job['parameters'],job.get('laps',2))
        teacher=QueryTeacher(env.native.track,job['parameters'],env.args,job['teacher'])
        runner=StandalonePolicy(job['policy']) if job.get('policy') else None
        rng=np.random.RandomState(job['seed']+319);perturbation=np.zeros(2)
        scans=[];targets=[];auxiliary=[];valid=[];applied=[];old=[];gaps=[]
        teacher_steps=0
        for step in range(env.max_steps):
            expert=teacher.command(env.raw,env.car.state)
            aux,distance=trajectory_auxiliary(teacher,env.car.state)
            gap=float(env.geometry.distance([env.car.state[:2]],[env.car.state[4]])[0])
            command=expert.copy()
            if runner:
                learner=np.asarray(runner.predict(obs[-1080:],step*.025),np.float32)
                use_teacher=(step<30 or rng.rand()<job.get('beta',0.) or
                    (job.get('supervise_danger',False) and (gap<.10 or distance>.23)))
                command=expert if use_teacher else learner
                teacher_steps+=int(use_teacher)
            elif job.get('perturb',False):
                perturbation=.95*perturbation+rng.normal(0.,[.009,.04])
                command=command+perturbation
                command[0]=np.clip(command[0],-.48,.48);command[1]=np.clip(command[1],0.,8.)
            if runner:runner.record_command(*command)
            scans.append(obs[-1080:].astype(np.float16));targets.append(teacher.target.copy())
            auxiliary.append(aux);valid.append(gap>.03 and distance<.65)
            old.append(env.previous.copy());applied.append(command.copy());gaps.append(gap)
            teacher.steer,teacher.speed=map(float,command)
            (obs,previous),_,done,row=env.step(command)
            if done:break
        directory.mkdir(parents=True,exist_ok=True)
        # A failed student trajectory can contain valid expert queries BEFORE
        # contact. It is explicitly a query prefix, not a verified expert lap.
        keep=np.asarray(valid,bool)
        temporary=directory/'episode.npz.partial'
        with temporary.open('wb') as stream:
            np.savez_compressed(stream,scans=np.asarray(scans),targets=np.asarray(targets,np.float32),
                auxiliary=np.asarray(auxiliary,np.float32),valid=keep,
                applied=np.asarray(applied,np.float32),previous=np.asarray(old,np.float32),
                clearance=np.asarray(gaps,np.float32))
        os.replace(temporary,directory/'episode.npz')
        row.update(frames=len(scans),valid_expert_queries=int(keep.sum()),
            data_kind='dagger_precontact_queries' if runner else 'perturbed_teacher' if job.get('perturb') else 'teacher',
            verified_complete_expert_lap=runner is None and row['outcome']=='complete',
            failed_student_prefix_retained=bool(runner and row['outcome']!='complete'),
            teacher_steps=teacher_steps,policy=job.get('policy'),perturb=job.get('perturb',False),job_sha256=signature)
        row.pop('trace',None);write(manifest,row)
        return row
    finally:env.close()
