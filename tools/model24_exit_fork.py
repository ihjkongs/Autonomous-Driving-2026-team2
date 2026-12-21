"""Paired exits with a feasible common driving history and actuator disturbance.

A frozen baseline drives to the J-turn exit. Each candidate observes the same
scans and executed commands in shadow mode. At the fork it takes control, with
one short unknown steering disturbance. No privileged hidden-state injection.
"""
from pathlib import Path
import numpy as np
from train_clearance_rl import StandalonePolicy

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'src/f1tenth/results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real/driving_policy_decel6_straight35.ts'


def evaluate(job):
    import evaluate_clearance_speed_caps as e
    file,digest,seed,params,cap,laps=job
    old_reset=e.ENV.reset;old_step=e.ENV.step;fork={}
    def reset(*args,**kwargs):
        obs,previous=old_reset(*args,**kwargs)
        env=e.ENV;candidate=e.RUNNERS[file];baseline=StandalonePolicy(BASE)
        if hasattr(env,'sensor_active'):
            env.sensor_active=False
            scan=env.scan(env.raw);env.history.clear()
            for _ in range(4):env.history.append(scan.copy())
            obs,previous=env.observation()
        for i in range(1200):
            desired=baseline.predict(obs[-1080:],i*.025)
            candidate.predict(obs[-1080:],i*.025)
            action=np.array([desired[0],min(desired[1],cap)],np.float32)
            candidate.record_command(*action);baseline.record_command(*action)
            (obs,previous),_,done,row=old_step(action)
            state=env.car.state
            if 16.4<state[0]<16.8 and .3<state[1]<.8 and np.cos(state[4])<-.85:
                break
            if done:raise RuntimeError('Common baseline failed before reaching the exit')
        else:raise RuntimeError('Common baseline did not reach exit')
        fork.update(state=state.tolist(),prefix_steps=i+1,disturbance_rad=.06 if seed%2 else -.06,
            disturbance_duration_s=.15,privileged_actor_initialization=False)
        env.steps=0;env.progress=0.;env.previous_s=env.position();env.trace=[]
        env.sum_v=0.;env.max_v=state[3];env.tv=0.;env.episode_return=0.
        env.minimum=float(env.geometry.distance([state[:2]],[state[4]])[0])
        env.initial_pose=state[:5].tolist();candidate.last_time=-.025
        if hasattr(env,'sensor_active'):env.sensor_active=True
        return obs,previous
    def step(command):
        action=np.array(command,np.float32)
        if e.ENV.steps<6:action[0]=np.clip(action[0]+fork['disturbance_rad'],-.48,.48)
        return old_step(action)
    e.ENV.reset=reset;e.ENV.step=step
    try:
        row=e.evaluate_episode(job);row['feasible_common_exit_fork']=fork
        return row
    finally:e.ENV.reset=old_reset;e.ENV.step=old_step
