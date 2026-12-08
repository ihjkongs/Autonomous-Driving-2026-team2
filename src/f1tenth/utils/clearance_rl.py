"""Real-response environment with full-body clearance rewards, no action expert."""
from collections import deque
import random

import numpy as np

from train_small_map_policy import configuration
from utils.env import F1Wrapper
from utils.expert_config import ROOT
from utils.response_learning import install_response
from utils.rule_based import nearest_point_on_trajectory


def driving_reward(progress,clearance,dt,collision,complete,steer_change):
    """Progress avoids a stopped-safe optimum; contact dominates local gains."""
    if not np.isfinite([progress,clearance,dt,steer_change]).all() or dt<=0:
        raise ValueError('Invalid reward inputs')
    return (2.*progress-.3*dt-3.*dt*max(0.,(.15-clearance)/.15)**2
            -.02*(steer_change/.1)**2-40.*bool(collision)+20.*bool(complete))


class ClearanceEnvironment:
    def __init__(self,geometry,max_steps=4800):
        if isinstance(max_steps,bool) or int(max_steps)!=max_steps or max_steps<1:
            raise ValueError('max_steps must be a positive integer')
        self.max_steps=int(max_steps)
        self.geometry=geometry
        args=configuration(ROOT/'configs/experiment_qualifying_selected_6mps.yaml')
        args.max_speed=8.;args.expert_parameters['speed_cap']=8.
        args.longitudinal_response.pop('ranges',None)
        self.args=args
        self.env=F1Wrapper(args,['Qualifying_20261201'])
        self.native=self.env.unwrapped
        # Longer independent evaluations must also extend the native timeout.
        self.native.max_episode_steps=max(self.native.max_episode_steps,self.max_steps)
        self.car=self.native.sim.agents[0]
        self.original_update_pose=self.car.update_pose
        self.history=deque(maxlen=4)

    def reset(self,seed,parameters,laps=2,jitter=True,noise=0.):
        random.seed(seed);np.random.seed(seed)
        self.args.seed=seed;self.native.seed=seed
        self.car.update_pose=self.original_update_pose
        # Explicit seeded poses avoid depending on the environment's old RNG.
        _,info=self.env.reset(options={'map':'Qualifying_20261201'})
        track=self.native.track
        self.line=np.vstack([np.c_[track.centerline.xs,track.centerline.ys],
            [track.centerline.xs[0],track.centerline.ys[0]]])
        self.arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(self.line,axis=0),axis=1))]
        self.length=self.arc[-1];rng=np.random.RandomState(seed+719)
        s=float(rng.uniform(0,self.length))
        i=min(len(self.line)-2,int(np.searchsorted(self.arc,s,side='right')-1))
        fraction=(s-self.arc[i])/(self.arc[i+1]-self.arc[i])
        xy=self.line[i]*(1-fraction)+self.line[i+1]*fraction
        tangent=self.line[i+1]-self.line[i];yaw=np.arctan2(tangent[1],tangent[0])
        if jitter:
            xy=xy+rng.uniform(-.08,.08)*np.array([-np.sin(yaw),np.cos(yaw)])
            yaw+=rng.uniform(-.05,.05)
        poses=np.array([[*xy,yaw]])
        _,info=self.env.reset(options={'map':'Qualifying_20261201','poses':poses})
        self.raw=info['obs_dict']
        self.car=self.native.sim.agents[0]
        self.response=install_response(self.car,parameters)
        self.parameters=np.asarray(parameters).tolist();self.seed=seed;self.required_laps=laps
        self.initial_pose=self.car.state[:5].tolist()
        self.previous=np.array([0.,-1.],np.float32);self.steps=0;self.progress=0.
        self.previous_s=self.position();self.trace=[];self.max_v=0.;self.sum_v=0.;self.tv=0.
        self.minimum=float(self.geometry.distance([self.car.state[:2]],[self.car.state[4]])[0])
        self.episode_return=0.;self.noise=float(noise);self.rng=np.random.RandomState(seed+975)
        self.history.clear();scan=self.scan(info['obs_dict'])
        for _ in range(4):self.history.append(scan.copy())
        return self.observation()

    def scan(self,raw):
        x=np.clip(np.asarray(raw['scans'][0],np.float32),0.,30.)
        if self.noise:x=np.clip(x+self.rng.normal(0.,self.noise,x.shape),0.,30.).astype(np.float32)
        return x

    def position(self):
        _,_,f,i=nearest_point_on_trajectory(self.car.state[:2],self.line)
        return self.arc[i]+f*(self.arc[i+1]-self.arc[i])

    def observation(self):return np.concatenate(list(self.history)).astype(np.float32),self.previous.copy()

    def privileged(self):
        s=self.car.state
        # Critic only, never an actor input or exported policy requirement.
        return np.r_[s[0]/25.,s[1]/10.,s[2],s[3]/8.,np.sin(s[4]),np.cos(s[4]),s[5]/8.,
            min(self.minimum,1.),np.asarray(self.parameters)[[0,1,2,3,5,7,8,9,10]]].astype(np.float32)

    def step(self,command):
        command=np.asarray(command,np.float32)
        if command.shape!=(2,) or not np.isfinite(command).all() or abs(command[0])>.48001 or not 0<=command[1]<=8.00001:
            raise ValueError('Invalid physical policy command')
        old=self.previous*np.array([.48,4.])+np.array([0.,4.])
        raw,_,_,truncated,_=self.native.step(command)
        self.raw=raw
        self.history.append(self.scan(raw));self.steps+=1
        current=self.position();change=(current-self.previous_s+self.length/2)%self.length-self.length/2
        jump=abs(change)>1.
        if jump:change=0.
        self.progress+=change;self.previous_s=current
        gap=float(self.geometry.distance([self.car.state[:2]],[self.car.state[4]])[0])
        self.minimum=min(self.minimum,gap)
        collision=bool(self.native.collisions[0]) or gap<=1e-9
        complete=self.progress>=self.required_laps*self.length
        timed_out=self.steps>=self.max_steps or bool(truncated)
        outcome='collision' if collision else 'progress_jump' if jump else 'complete' if complete else 'timeout' if timed_out else None
        reward=driving_reward(change,gap,.025,collision,complete and not collision,float(command[0]-old[0]))
        if jump:reward-=40.
        self.previous=np.array([command[0]/.48,command[1]/4.-1.],np.float32)
        self.max_v=max(self.max_v,float(self.car.state[3]));self.sum_v+=float(self.car.state[3])
        self.tv+=abs(float(command[0]-old[0]));self.episode_return+=reward
        if self.steps%4==0 or outcome:
            self.trace.append(list(map(float,[self.steps*.025,*self.car.state[:2],self.car.state[4],self.car.state[3],*command,gap])))
        row=None
        if outcome:
            row=dict(seed=self.seed,parameters=self.parameters,initial_pose=self.initial_pose,
                required_laps=self.required_laps,outcome=outcome,steps=self.steps,elapsed_s=self.steps*.025,
                progress_laps=self.progress/self.length,mean_speed_mps=self.sum_v/self.steps,
                max_speed_mps=self.max_v,minimum_body_clearance_40hz_m=self.minimum,
                steering_variation_radps=self.tv/(self.steps*.025),episode_return=self.episode_return,trace=self.trace)
        return self.observation(),reward,bool(outcome),row

    def close(self):self.env.close()
