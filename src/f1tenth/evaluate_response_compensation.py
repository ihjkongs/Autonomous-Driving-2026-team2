"""Closed-loop LiDAR policy tests: nominal simulator and identified surrogates.

Surrogates are hypotheses fitted from short failed drives, not physical truth.
No recorded LiDAR is replayed here: scans change with the simulated trajectory.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import json
from pathlib import Path
import random
import sys
import types

import numpy as np
from train_small_map_policy import configuration
from utils.env import F1Wrapper
from utils.policy_evaluation import initialize_policy, policy_action
from utils.rule_based import nearest_point_on_trajectory

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.response_compensation import ResponseCompensator
from f1tenth_stack.speed_limiter import SpeedLimiter


def rollout(job):
    plant,params,enabled,cap,mode,seed,profile=job
    args=configuration(REPO/'src/f1tenth/configs/experiment_qualifying_6mps.yaml')
    args.seed=seed;args.reset_config={'type':mode}
    args.longitudinal_response.pop('ranges',None)
    args.longitudinal_response.update(command_acceleration=1e9,command_deceleration=1e9)
    random.seed(seed);np.random.seed(seed)
    env=F1Wrapper(args,['Qualifying_20261201'])
    obs,info=env.reset(options={'map':'Qualifying_20261201'})
    native=env.unwrapped;car=native.sim.agents[0]
    limiter=SpeedLimiter(2.,3.)
    correction=ResponseCompensator(profile,cap,2.,3.) if enabled else None
    if params is not None:
        p=np.array(params);history_t=[-.5,0.];history_st=[0.,0.];history_v=[0.,0.]
        clock=[0.]
        def update_pose(self,steering,speed):
            dt=self.time_step;clock[0]+=dt;now=clock[0]
            history_t.append(now);history_st.append(float(steering));history_v.append(float(speed))
            delayed=np.interp(now-p[3],history_t,history_st)
            target=p[0]*delayed+p[1]
            delta=self.state[2]+np.clip((target-self.state[2])/p[2],-p[4],p[4])*dt
            vs=max(0.,p[5]*np.interp(now-p[8],history_t,history_v)+p[6])
            velocity=self.state[3]+np.clip((vs-self.state[3])/p[7],-p[10],p[9])*dt
            w=velocity*np.tan(delta)/.35
            beta=p[11]*delta+p[12]
            self.state[0]+=velocity*np.cos(self.state[4]+beta+w*dt/2)*dt
            self.state[1]+=velocity*np.sin(self.state[4]+beta+w*dt/2)*dt
            self.state[2:]=[delta,velocity,(self.state[4]+w*dt)%(2*np.pi),w,beta]
            self.lidar_pos=self.state[:2]+self.lidar_pos_offset*np.array(
                [np.cos(self.state[4]),np.sin(self.state[4])])
            return self.scan_simulator.scan(np.r_[self.lidar_pos,self.state[4]],None)
        car.update_pose=types.MethodType(update_pose,car)
    center=np.c_[native.track.centerline.xs,native.track.centerline.ys]
    center=np.vstack([center,center[0]])
    arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(center,axis=0),axis=1))]
    length=arc[-1]
    def position(raw):
        _,_,f,i=nearest_point_on_trajectory(np.array([raw['poses_x'][0],raw['poses_y'][0]]),center)
        return arc[i]+f*(arc[i+1]-arc[i])
    previous=position(info['obs_dict']);progress=0.;trace=[];outcome='timeout'
    for step in range(1,12001):
        now=(step-1)*args.timestep
        action=policy_action(obs)
        steering=float(action[0]*args.max_steer)
        speed=float(args.min_speed+(action[1]+1)*.5*(args.max_speed-args.min_speed))
        command_speed=limiter.update(min(cap,speed),now);command_steer=steering
        if correction:
            command_steer,command_speed=correction.update(steering,command_speed,now)
        raw,_,_,truncated,info=native.step(np.array([command_steer,command_speed]))
        obs=env.getObs(raw);current=position(raw)
        progress+=(current-previous+length/2)%length-length/2;previous=current
        if step%4==0:
            trace.append([float(native.current_time),*car.state[:2].tolist(),
                          float(car.state[4]),float(car.state[3]),steering,speed,
                          command_steer,command_speed])
        if native.collisions[0]:outcome='collision';break
        if progress>=2*length:outcome='complete';break
        if truncated:break
    row=dict(plant=plant,compensation=enabled,speed_cap=cap,mode=mode,seed=seed,
             outcome=outcome,completed_laps=int(max(0,progress)//length),
             progress_laps=float(progress/length),elapsed_s=float(native.current_time),
             trajectory=trace)
    env.close();return row


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--profile',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--workers',type=int,default=4)
    cli=parser.parse_args()
    fitted=json.loads(cli.report.read_text());profile=json.loads(cli.profile.read_text())
    jobs=[]
    scenarios=[(m,s) for m in ['cl_grid_static','cl_random_static'] for s in [613,22817]]
    for cap in [3.,6.]:
        jobs.extend(('nominal',None,False,cap,m,s,profile) for m,s in scenarios)
    for plant,key in [('identified_train','train_plant'),('identified_validation','validation_diagnostic_plant')]:
        for enabled in [False,True]:
            jobs.extend((plant,fitted[key],enabled,3.,m,s,profile) for m,s in scenarios)
    path=REPO/'src/f1tenth/results/imitation/8_bc_cnn_qualifying_6mps_dagger_avgpool4_270pts_4frames/sim2real/driving_policy.ts'
    trace_dir=REPO/'src/f1tenth/results/response_compensation_20261203'
    trace_dir.mkdir(parents=True,exist_ok=True)
    rows=[]
    with ProcessPoolExecutor(max_workers=cli.workers,mp_context=get_context('spawn'),
                             initializer=initialize_policy,initargs=(str(path),None)) as pool:
        for index,row in enumerate(pool.map(rollout,jobs)):
            np.savetxt(trace_dir/(f'trial{index:02d}.csv'),row.pop('trajectory'),delimiter=',',
                       header='t,x,y,yaw,v,policy_steer,policy_speed,command_steer,command_speed',comments='')
            row['trace']=str((trace_dir/f'trial{index:02d}.csv').relative_to(REPO))
            rows.append(row)
            print(row['plant'],row['compensation'],row['speed_cap'],row['mode'],row['seed'],row['outcome'],flush=True)
    groups={}
    for row in rows:
        key=f'{row["plant"]}_cap{row["speed_cap"]}_comp{row["compensation"]}'
        group=groups.setdefault(key,dict(episodes=0,complete=0,collision=0))
        group['episodes']+=1;group['complete']+=row['outcome']=='complete';group['collision']+=row['outcome']=='collision'
    report=dict(groups=groups,trials=rows,
                protocol='Frozen Model8 receives fresh simulated LiDAR.2 laps required;4 starts per group. Nominal response and2 separately identified effective-motion surrogates.',
                limitations=['Surrogates are local fits to short failed drives, not verified digital twins.',
                             'Starting poses are simulator centerline resets, not registered real-bag starts.',
                             'No physical corrected run; no claim of general or physical collision avoidance.'])
    cli.output.write_text(json.dumps(report,indent=2)+'\n')
    corrected_groups=[v for key,v in groups.items() if key.endswith('compTrue')]
    closed_loop_passed=all(v['complete']==v['episodes'] for v in corrected_groups)
    profile['closed_loop_gate_passed']=closed_loop_passed
    profile['recommended_mode']='active_candidate' if closed_loop_passed else 'shadow'
    profile['closed_loop_note']='Identified surrogates only, not physical validation. See model8_response_closed_loop_20261203.json.'
    cli.profile.write_text(json.dumps(profile,indent=2)+'\n')
    fitted['compensation_profile']=profile
    fitted['closed_loop_validation']=dict(
        groups=groups,passed=closed_loop_passed,report=str(cli.output),
        recommendation='shadow only; surrogate collisions remain' if not closed_loop_passed
                       else 'candidate only; still requires physical validation')
    cli.report.write_text(json.dumps(fitted,indent=2)+'\n')
    print(json.dumps(groups,indent=2),flush=True)


if __name__=='__main__':
    main()
