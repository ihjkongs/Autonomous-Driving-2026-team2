"""Exact physical continuation states for LOCAL TRAINING, never final certification."""
from collections import deque
import copy
import numpy as np
import torch

from train_clearance_rl import StandalonePolicy

NATIVE_ATTRS=['current_time','poses_x','poses_y','poses_theta','collisions',
              'lap_times','lap_counts','toggle_list','near_starts']
SIM_ATTRS=['agent_poses','collisions','collision_idx']


def snapshot(env,runner,observation,step):
    with torch.no_grad():
        last=torch.from_numpy(np.concatenate(list(runner.history)))[None] if runner.history else None
        base_target=runner.module.targets(last)[0].numpy()[0] if last is not None else np.zeros(2,np.float32)
    return dict(seed=env.seed,parameters=env.parameters,noise=env.noise,
        absolute_step=step,state=env.car.state.copy(),lidar_position=env.car.lidar_pos.copy(),
        response_time=env.response.time,response_t=list(env.response.history_t),
        response_s=list(env.response.history_s),response_v=list(env.response.history_v),
        native={key:copy.deepcopy(getattr(env.native,key)) for key in NATIVE_ATTRS if hasattr(env.native,key)},
        simulator={key:copy.deepcopy(getattr(env.native.sim,key)) for key in SIM_ATTRS if hasattr(env.native.sim,key)},
        observation=np.array(observation,copy=True),raw=copy.deepcopy(env.raw),
        history=[np.array(x,copy=True) for x in env.history],previous=env.previous.copy(),rng_state=env.rng.get_state(),
        runner_history=[np.array(x,copy=True) for x in runner.history],runner_last_time=runner.last_time,
        runner_previous=runner.previous_command.cpu().numpy().copy(),base_target=base_target,
        local_training_only=True)


def restore(env,data):
    env.reset(data['seed'],data['parameters'],laps=100,noise=data['noise'])
    env.car.state[:]=data['state'];env.car.lidar_pos=data['lidar_position'].copy();env.car.in_collision=False
    env.response.time=data['response_time']
    env.response.history_t=deque(data['response_t'],maxlen=100)
    env.response.history_s=deque(data['response_s'],maxlen=100)
    env.response.history_v=deque(data['response_v'],maxlen=100)
    for key,value in data['native'].items():setattr(env.native,key,copy.deepcopy(value))
    for key,value in data['simulator'].items():setattr(env.native.sim,key,copy.deepcopy(value))
    env.raw=copy.deepcopy(data['raw']);env.history=deque([x.copy() for x in data['history']],maxlen=4)
    env.previous=data['previous'].copy();env.rng.set_state(data['rng_state'])
    env.steps=0;env.progress=0.;env.previous_s=env.position();env.trace=[]
    env.minimum=float(env.geometry.distance([env.car.state[:2]],[env.car.state[4]])[0])
    return data['observation'].copy()


def restore_runner(file,data,refinement=False,runner=None):
    if runner is None:runner=StandalonePolicy(file)
    else:runner.reset()
    runner.history=deque([x.copy() for x in data['runner_history']],maxlen=4)
    runner.last_time=data['runner_last_time'];runner.inference_dt=.025
    runner.previous_command=torch.from_numpy(data['runner_previous'].copy())
    if refinement:runner.hidden=torch.from_numpy(data['base_target'].reshape(1,1,2).copy())
    return runner


def continue_episode(env,runner,data,steps,cap):
    observation=restore(env,data);states=[];commands=[];minimum=env.minimum
    for index in range(steps):
        action=np.asarray(runner.predict(observation[-1080:],(data['absolute_step']+index)*.025),np.float32)
        action[1]=np.clip(action[1],0.,cap);runner.record_command(*action)
        (observation,_),_,done,row=env.step(action)
        states.append(env.car.state.copy());commands.append(action.copy());minimum=min(minimum,env.minimum)
        if done:break
    survived=not done and len(states)==steps
    return dict(survived=survived,steps=len(states),progress_m=float(env.progress),
                minimum_body_clearance_m=minimum,states=np.asarray(states),commands=np.asarray(commands))
