"""Closed-loop replay of deployed Model 5 + frozen assist V2 on qualifying map.

Use the deployed command limiter once, outside the physical response. Native
command slew is bypassed to avoid counting the 2/3 m/s^2 limiter twice. Pose is
used only to initialize and score; neural policy and assist receive LiDAR only.
"""
import argparse,hashlib,json,random,subprocess,sys,types,traceback
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
import numpy as np
from train_small_map_policy import configuration
from utils.env import F1Wrapper
from utils.expert_config import ROOT
from utils.policy_evaluation import initialize_policy,policy_action
from utils.rule_based import nearest_point_on_trajectory

REPO=ROOT.parents[1]
sys.path.insert(0,str(REPO/'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.speed_limiter import SpeedLimiter


def simulate(job):
    seed,mode,kind,laps,assist_source=job
    args=configuration(ROOT/'configs/experiment_qualifying_6mps.yaml')
    args.seed=seed;args.reset_config={'type':'cl_grid_static' if mode=='mapped_start' else mode};args.max_episode_steps=24000
    if kind=='nominal':args.longitudinal_response.pop('ranges',None)
    args.longitudinal_response['command_acceleration']=1e9
    args.longitudinal_response['command_deceleration']=1e9
    random.seed(seed);np.random.seed(seed)
    module=types.ModuleType('frozen_left_assist_v2');exec(compile(assist_source,'left_turn_assist_v2.py','exec'),module.__dict__)
    assist=module.LeftTurnAssist();limiter=SpeedLimiter(2.,3.)
    row=dict(seed=seed,reset=mode,response_kind=kind,required_laps=laps,outcome='error',steps=0)
    env=None;events=[];crossings=[];trace=[];velocities=[]
    try:
        env=F1Wrapper(args,['Qualifying_20261201']);obs,info=env.reset(options={'map':'Qualifying_20261201'})
        if mode=='mapped_start':obs,info=env.reset(options={'map':'Qualifying_20261201','poses':np.array([[-.13,0.,0.]])})
        native=env.unwrapped;row['initial_pose']=native.sim.agent_poses[0].tolist()
        response=dict(native.sim.agents[0].response_parameters);response['command_acceleration']=2.;response['command_deceleration']=3.;row['physical_response_and_external_command_rates']=response
        center=np.c_[native.track.centerline.xs,native.track.centerline.ys];center=np.vstack([center,center[0]])
        arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(center,axis=0),axis=1))];length=float(arc[-1])
        def position(raw):
            _,_,f,i=nearest_point_on_trajectory(np.array([raw['poses_x'][0],raw['poses_y'][0]]),center)
            return float(arc[i]+f*(arc[i+1]-arc[i]))
        previous=position(info['obs_dict']);progress=0.;last_state=assist.state
        for step in range(1,args.max_episode_steps+1):
            now=(step-1)*args.timestep
            action=policy_action(obs);steer=float(action[0]*args.max_steer);speed=float(args.min_speed+(action[1]+1.)*.5*(args.max_speed-args.min_speed))
            cmd_steer,target=assist.update(obs[-1080:],steer,min(speed,6.),now)
            if assist.blocked:limiter.reset();command_speed=0.
            else:command_speed=limiter.update(target,now)
            if assist.state!=last_state:
                events.append(dict(time_s=now,state=assist.state,progress_m=progress));last_state=assist.state
            raw,_,_,truncated,info=native.step(np.array([cmd_steer,command_speed]));obs=env.getObs(raw)
            current=position(raw);progress+=(current-previous+length/2)%length-length/2;previous=current
            v=float(native.sim.agents[0].state[3]);velocities.append(v);row['steps']=step
            if step%4==0:trace.append([float(native.current_time),float(raw['poses_x'][0]),float(raw['poses_y'][0]),v,steer,speed,cmd_steer,command_speed])
            while progress>=(len(crossings)+1)*length:crossings.append(float(native.current_time))
            if native.collisions[0]:row['outcome']='collision';break
            if len(crossings)>=laps:row['outcome']='complete';break
            if assist.blocked and abs(v)<.05:row['outcome']='assist_stop';break
            if truncated:row['outcome']='timeout';break
        else:row['outcome']='timeout'
        entries=[e for e in events if e['state']=='turning'];intervals=[]
        for a,b in zip(entries[:-1],entries[1:]):
            fraction=(b['progress_m']-a['progress_m'])/length
            if .85<=fraction<=1.15:intervals.append(dict(time_s=b['time_s']-a['time_s'],lap_progress_fraction=fraction))
        row.update(elapsed_s=float(native.current_time),completed_laps=len(crossings),crossing_times_s=crossings,full_progress_lap_times_s=np.diff([0.]+crossings).tolist(),assist_events=events,comparable_assist_lap_intervals=intervals,progress_fraction=progress/(laps*length),mean_actual_speed_mps=float(np.mean(velocities)),max_actual_speed_mps=float(np.max(velocities)),trajectory=trace)
    except Exception:row['error']=traceback.format_exc()
    finally:
        if env is not None:env.close()
    return row


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--laps',type=int,default=5);parser.add_argument('--workers',type=int,default=4);parser.add_argument('--mapped-start-only',action='store_true');cli=parser.parse_args()
    source=subprocess.check_output(['git','show','9802d88:src/f1tenth_ros/f1tenth_stack/f1tenth_stack/left_turn_assist.py'],cwd=REPO).decode()
    artifact=next((ROOT/'results/imitation').glob('5_*'))/'sim2real/driving_policy.ts'
    cli.output.mkdir(parents=True,exist_ok=False);(cli.output/'left_turn_assist_v2.py').write_text(source)
    jobs=[(seed,mode,kind,cli.laps,source) for kind in ['nominal','randomized'] for mode in (['mapped_start'] if cli.mapped_start_only else ['cl_grid_static','cl_random_static']) for seed in [613,22817]]
    records=[]
    with ProcessPoolExecutor(max_workers=cli.workers,mp_context=get_context('spawn'),initializer=initialize_policy,initargs=(str(artifact),None)) as pool,(cli.output/'episodes.jsonl').open('w') as f:
        for row in pool.map(simulate,jobs):
            records.append(row);f.write(json.dumps(row)+'\n');f.flush();print(row['response_kind'],row['reset'],row['seed'],row['outcome'],row.get('completed_laps'),flush=True)
    groups={}
    for kind in ['nominal','randomized']:
        rows=[r for r in records if r['response_kind']==kind];intervals=[x['time_s'] for r in rows for x in r.get('comparable_assist_lap_intervals',[])];complete=[r for r in rows if r['outcome']=='complete']
        groups[kind]=dict(episodes=len(rows),outcomes={k:sum(r['outcome']==k for r in rows) for k in sorted({r['outcome'] for r in rows})},completed_full_laps=sum(r.get('completed_laps',0) for r in rows),comparable_same_passage_intervals=len(intervals),mean_comparable_lap_s=float(np.mean(intervals)) if intervals else None,fastest_comparable_lap_s=min(intervals) if intervals else None,slowest_comparable_lap_s=max(intervals) if intervals else None,complete_episodes_mean_lap_s=float(np.mean([r['elapsed_s']/r['required_laps'] for r in complete])) if complete else None)
    report=dict(model='5',artifact_sha256=hashlib.sha256(artifact.read_bytes()).hexdigest(),settings=dict(speed_limit_mps=6.,max_acceleration=2.,max_deceleration=3.,assist_version_commit='9802d88',assist_sha256=hashlib.sha256(source.encode()).hexdigest(),assist_speed_cap=.8,assist_steer_rad=.45,assist_model_steer_max=.35,assist_stop_distance_m=.4),protocol='Closed-loop rollout, not recorded-scan replay. Same physical map reconstruction and 4-frame LiDAR input. One external deployment command limiter; native command limiter bypassed. All whole-track completed laps and same-passage assist intervals reported, including completed laps preceding a terminal collision/stop.',results=groups,real_reference=dict(bag='drive_model5_leftassist_v2_limit6_20261201_223337',same_passage_intervals=11,mean_lap_s=24.684287718181817,fastest_lap_s=24.19563553),limitations=['Physical response is assumed, not independently identified; ERPM gain3350 calibration does not establish delay or braking response.','Reconstructed map and simulation initial poses differ from the actual run.','Interval averages from episodes that later fail are not a collision-free completion claim.'])
    (cli.output/'summary.json').write_text(json.dumps(report,indent=2)+'\n');(REPO/'reports/model5_v2_matched_simulation_20261202.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2),flush=True)
if __name__=='__main__':main()
