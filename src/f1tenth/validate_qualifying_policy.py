"""Frozen LiDAR-only policy stress test with position/yaw perturbations.

Uses pose only for scenario setup and scoring, never as a policy input.
"""
import argparse,json,pickle,random,traceback
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
import numpy as np
from utils.env import F1Wrapper,unnormalize_speed
from utils.policy_evaluation import initialize_policy,policy_action,summarize
from utils.rule_based import nearest_point_on_trajectory
from utils.racing_line import Corridor
from utils.expert_config import ROOT


def rollout(job):
    config,seed,laps,lateral,yaw=job
    config.seed=seed;config.reset_config={'type':'cl_random_static'}
    random.seed(seed);np.random.seed(seed);rng=np.random.RandomState(seed+79)
    row=dict(seed=seed,required_laps=laps,outcome='error',steps=0)
    env=None
    try:
        env=F1Wrapper(config,['Qualifying_20261201']);obs,info=env.reset(options={'map':'Qualifying_20261201'})
        poses=env.unwrapped.sim.agent_poses.copy();offset=rng.uniform(-lateral,lateral);angle=rng.uniform(-yaw,yaw)
        poses[0,:2]+=offset*np.array([-np.sin(poses[0,2]),np.cos(poses[0,2])]);poses[0,2]+=angle
        obs,info=env.reset(options={'map':'Qualifying_20261201','poses':poses})
        native=env.unwrapped;row.update(initial_pose=poses[0].tolist(),lateral_offset_m=float(offset),yaw_offset_rad=float(angle),response=native.sim.agents[0].response_parameters)
        center=np.c_[native.track.centerline.xs,native.track.centerline.ys];center=np.vstack([center,center[0]]);arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(center,axis=0),axis=1))];length=arc[-1]
        def position(raw):
            _,_,f,i=nearest_point_on_trajectory(np.array([raw['poses_x'][0],raw['poses_y'][0]]),center)
            return arc[i]+f*(arc[i+1]-arc[i])
        previous=position(info['obs_dict']);progress=0.;speeds=[];maxspeed=0.;trajectory=[]
        for step in range(1,12001):
            action=policy_action(obs);command=np.array([action[0]*config.max_steer,unnormalize_speed(action[1],config.min_speed,config.max_speed)])
            raw,_,_,truncated,info=native.step(command);obs=env.getObs(raw);current=position(raw)
            progress+=(current-previous+length/2)%length-length/2;previous=current
            velocity=float(native.sim.agents[0].state[3]);speeds.append(velocity);maxspeed=max(maxspeed,velocity)
            if step%4==0:trajectory.append([float(native.current_time),float(raw['poses_x'][0]),float(raw['poses_y'][0]),float(raw['poses_theta'][0]),velocity,float(command[0]),float(command[1])])
            row['steps']=step
            if native.collisions[0]:row['outcome']='collision';break
            if progress>=laps*length:row['outcome']='complete';break
            if truncated:row['outcome']='timeout';break
        else:row['outcome']='timeout'
        row.update(elapsed_s=float(native.current_time),progress_fraction=float(progress/(laps*length)),completed_laps=int(progress//length),mean_actual_speed_mps=float(np.mean(speeds)),max_actual_speed_mps=maxspeed,trajectory=trajectory)
    except Exception:row['error']=traceback.format_exc()
    finally:
        if env is not None:env.close()
    return row

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--seeds',nargs='+',type=int,default=list(range(9100,9120)));p.add_argument('--laps',type=int,default=5);p.add_argument('--workers',type=int,default=6);p.add_argument('--lateral',type=float,default=.08);p.add_argument('--yaw',type=float,default=.06);cli=p.parse_args()
    with (cli.run/'backup/args.pkl').open('rb') as f:args=pickle.load(f)
    cli.output.mkdir(exist_ok=False,parents=True);jobs=[(args,s,cli.laps,cli.lateral,cli.yaw) for s in cli.seeds];records=[]
    with ProcessPoolExecutor(max_workers=cli.workers,mp_context=get_context('spawn'),initializer=initialize_policy,initargs=(str(cli.run/'sim2real/driving_policy.ts'),None)) as pool,(cli.output/'episodes.jsonl').open('w') as stream:
        for row in pool.map(rollout,jobs):
            records.append(row);stream.write(json.dumps(row)+'\n');stream.flush();print(row['seed'],row['outcome'],row['steps'],flush=True)
    result=dict(protocol=dict(same_map=True,seed_selection='Independent stress seeds, no checkpoint selection here',lateral_jitter_m=cli.lateral,yaw_jitter_rad=cli.yaw,laps=cli.laps,policy_inputs='LiDAR only; no pose, route ID or expert'),summary=summarize(records))
    (cli.output/'summary.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
if __name__=='__main__':main()
