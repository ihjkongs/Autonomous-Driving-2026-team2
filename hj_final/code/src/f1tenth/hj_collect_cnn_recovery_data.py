"""Save exact four-scan+speed student inputs with recovery-oracle BC labels."""
from utils.artifact_paths import artifact_stamp,valid_artifact_output
import argparse
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from datetime import datetime
import hashlib
import json
from multiprocessing import get_context
from pathlib import Path
import random
from types import SimpleNamespace

import numpy as np
import torch
from easydict import EasyDict
from ruamel.yaml import YAML

from utils.env import F1Wrapper, normalize_speed, unnormalize_speed
from utils.expert_config import MAPS
from utils.policy_evaluation import initialize_policy, policy_action
from utils.rule_based import PurePursuitPlanner, nearest_point_on_trajectory
from utils.speed_profile import curvature_speed_profile
from utils.artifact_paths import DISPOSABLE_ROOT
from utils.policy_contract import PolicyContract


def config_for(seed, max_steps):
    config = EasyDict(seed=seed)
    for name in ('f1tenth', 'dynamic'):
        config.update(YAML(typ='safe').load((Path(__file__).resolve().parent/'configs/task'/(name+'.yaml')).read_text()))
    config.update(lidar_frames=4, obs_dim=4320, min_speed=1., max_speed=8.,
                  max_episode_steps=max_steps, reset_config={'type': 'cl_random_static'})
    return config


def input_with_speed(observation, raw):
    """Input BEFORE action, in the same order/units as the closed-loop evaluator."""
    speed = np.hypot(raw['linear_vels_x'][0], raw['linear_vels_y'][0])
    value = np.r_[observation, speed].astype(np.float32)
    if value.shape != (4321,) or not np.isfinite(value).all():
        raise ValueError('Expected finite four-frame LiDAR + current m/s')
    return value


def collect_episode(job):
    name, seed, cli = job
    config = config_for(seed, cli['max_steps'])
    if cli.get('experiment'):
        from utils.experiment import apply_experiment
        apply_experiment(config,cli['experiment'])
    contract=PolicyContract(**cli.get('actor_contract',dict(min_speed=1.,max_speed=8.)))
    if contract.max_speed!=8. or config.max_speed!=8. or contract.min_speed not in (0.,1.):raise ValueError('Expected explicit0..8 or1..8m/s contract')
    config.min_speed=contract.min_speed;config.max_speed=contract.max_speed
    expert_only=cli.get('expert_only',False)
    expert_actor=cli.get('expert_actor')
    if expert_actor:
        if not expert_only or cli.get('record_pursuit_targets') or cli.get('research_static_reference'):raise ValueError('Frozen nominal teacher requires pure expert collection without reference/pursuit inputs')
        initialize_policy(expert_actor)
        import utils.policy_evaluation as evaluation
        from algorithm.imitation.highspeed_lidar import HighSpeedLidarPolicy
        if (not isinstance(evaluation._ACTOR,HighSpeedLidarPolicy) or evaluation._ACTOR.obs_dim!=4321
            or hasattr(evaluation._ACTOR,'reference_encoder') or PolicyContract.from_actor(evaluation._ACTOR)!=contract):
            raise ValueError('Frozen nominal teacher input/output contract mismatch')
    noise_settings=cli.get('expert_command_noise')
    if noise_settings is not None and not expert_only:raise ValueError('Command perturbations require explicit pure-expert qualification')
    from utils.expert_command_noise import ExpertCommandNoise
    command_noise=ExpertCommandNoise(noise_settings['covariance'],noise_settings['rho'],noise_settings['seed']) if noise_settings is not None else None
    mode=cli.get('mode','cl_random_static')
    config.reset_config={'type':mode}
    random.seed(seed); np.random.seed(seed)
    rng = np.random.default_rng(seed+377)
    env = F1Wrapper(config, [name])
    from utils.reference_capture import ReferenceCapture
    inputs, labels, applied, states, errors, teachers, students, hard = [], [], [], [], [], [], [], []
    pursuit_targets=[]
    expert_commands=[];command_changes=[];pre_action_states=[];max_actual_speed=0.
    record = dict(map=name, seed=seed, mode=mode, validation=cli.get('validation',False),outcome='timeout', label_source='centerline curvature PP with recovery speed cap')
    try:
        reference_capture=ReferenceCapture.from_settings(cli,name,getattr(config,'expert_parameters',{}))
        observation, info = env.reset(options={'map': name})
        poses = env.unwrapped.sim.agent_poses.copy()
        lateral_limit,yaw_limit=cli.get('lateral_offset',.2),cli.get('yaw_offset',.08)
        lateral, yaw = rng.uniform(-lateral_limit,lateral_limit), rng.uniform(-yaw_limit,yaw_limit)
        poses[0,:2] += lateral*np.array([-np.sin(poses[0,2]), np.cos(poses[0,2])])
        poses[0,2] += yaw
        explicit_pose=cli.get('initial_pose')
        if explicit_pose is not None:
            pose=np.asarray(explicit_pose,dtype=np.float64)
            if pose.shape!=(3,) or not np.isfinite(pose).all() or lateral_limit or yaw_limit:raise ValueError('Explicit finite pose requires zero offset limits')
            poses[0]=pose
        if lateral_limit or yaw_limit or explicit_pose is not None:
            observation, info = env.reset(seed=seed, options={'map':name,'poses':poses})
        from utils.policy_evaluation import ScanObservation
        sensor=ScanObservation(dict(scan_delay_frames=cli.get('scan_delay_frames',0)))
        initial_observed=sensor.observe(info['obs_dict'],0)
        if cli.get('scan_delay_frames',0):observation=env.getObs(initial_observed,reset=True)
        record['scan_delay_frames']=cli.get('scan_delay_frames',0)
        track = env.unwrapped.track
        line = track.centerline
        planner = PurePursuitPlanner(SimpleNamespace(raceline=line), config.length_f+config.length_r)
        params = dict(mass=3.463388126201571,lf=.15597534362552312,tlad=.8246188789771397,
                      vgain=.35,lookahead_time=.08,max_lookahead=1.5)
        profile = curvature_speed_profile(line,1.,8.,1.,1.5,2.)
        points = np.column_stack((line.xs,line.ys))
        closed=np.vstack([points,points[0]])
        arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(closed,axis=0),axis=1))]
        length=float(arc[-1])
        def position_s(raw):
            _,_,fraction,index=nearest_point_on_trajectory(np.array([raw['poses_x'][0],raw['poses_y'][0]]),closed)
            return float(arc[index]+fraction*(arc[index+1]-arc[index]))
        previous,progress=position_s(info['obs_dict']),0.
        nearest = np.argmin(((planner.waypoints[:,None,:2]-points[None,:,:])**2).sum(axis=2),axis=1)
        planner.waypoints[:,2] = profile[nearest]/params['vgain']
        if cli.get('experiment'):
            params=dict(config.expert_parameters)
            planner=PurePursuitPlanner(track,config.length_f+config.length_r,params['reference'])
            if cli.get('optimized_line',False):
                from utils.racing_line import optimize_line,occupancy_clearance
                from utils.expert_config import ROOT
                original=np.loadtxt(ROOT/'installation/maps'/name/(name+'_centerline.csv'),delimiter=',')
                try:
                    route,_,optimization=optimize_line(original[:,:2],original[:,2],original[:,3],params,
                                                       margin=.55,clearance=occupancy_clearance(track))
                    record['line_optimization']=optimization
                    if optimization['accepted_objective']:
                        route=route.astype(np.float32)
                        source=SimpleNamespace(xs=route[:,0],ys=route[:,1],vxs=np.full(len(route),8.,dtype=np.float32))
                        planner=PurePursuitPlanner(SimpleNamespace(raceline=source),config.length_f+config.length_r,'raceline')
                        record['label_source']='occupancy-constrained approximate time line + curvature/advance braking PP'
                    else:record['reference_fallback']='Candidate rejected by map/objective check; native centerline retained'
                except ValueError as error:
                    record['reference_fallback']=str(error)+'; native centerline retained for explicit rollout qualification'
            from utils.speed_profile import speed_profile
            _,planned,_=speed_profile(planner.waypoints[:-1,:2],planner.waypoints[:-1,2],params)
            lookup=np.argmin(((points[:,None,:]-planner.waypoints[None,:-1,:2])**2).sum(axis=2),axis=1)
            profile=planned[lookup]
        record.update(initial_pose=poses[0].tolist(),lateral_offset_m=float(lateral),yaw_offset_rad=float(yaw))
        for step in range(cli['max_steps']):
            raw=info['obs_dict']
            _,distance,_,_=nearest_point_on_trajectory(np.array([raw['poses_x'][0],raw['poses_y'][0]]),planner.waypoints[:,:2])
            if distance>1.25:
                record['outcome']='off_route_limit';break
            try: speed,steer=planner.plan(raw,params)
            except RuntimeError:
                record['outcome']='oracle_lost_path';break
            if not expert_only and distance>.15:speed=min(speed,2.5)
            if not expert_only and distance>.5:speed=min(speed,1.5)
            label=np.clip([steer/config.max_steer,normalize_speed(speed,contract.min_speed,8.)],-1.,1.).astype(np.float32)
            if cli.get('record_pursuit_targets'):
                from utils.pursuit_targets import pursuit_target
                pursuit_targets.append(pursuit_target(planner,raw,contract.decode(label),max_steer=config.max_steer))
            exact=input_with_speed(observation,raw)
            if expert_actor:label=policy_action(exact).astype(np.float32)
            if reference_capture is not None:reference_capture.append(raw,env.unwrapped.current_time,exact)
            student=label.copy() if expert_only else policy_action(exact)
            teacher=expert_only or step<cli.get('warmup_steps',20) or distance>cli.get('intervention_distance',.35) or rng.random()<cli['beta']
            command=label if teacher else student
            inputs.append(exact);labels.append(label);applied.append(command.copy());teachers.append(teacher)
            students.append(student.copy())
            hard.append(abs(label[0]-student[0])>.03 or abs(label[1]-student[1])>.15 or distance>.12 or step%12==0)
            errors.append(distance)
            physical=np.array([command[0]*config.max_steer,unnormalize_speed(command[1],contract.min_speed,8.)])
            if contract.stop_deadband and physical[1]<=contract.stop_deadband:physical[1]=0.
            if command_noise is not None:
                expert_commands.append(physical.copy())
                clean=physical.copy();physical=command_noise.apply(clean)
                command_changes.append(physical-clean)
                applied[-1]=contract.encode(physical).astype(np.float32)
                pre_action_states.append([env.unwrapped.current_time,raw['poses_x'][0],raw['poses_y'][0],exact[-1],raw['poses_theta'][0]])
            states.append([env.unwrapped.current_time,raw['poses_x'][0],raw['poses_y'][0],exact[-1],*physical])
            raw,_,terminated,truncated,info=env.unwrapped.step(physical)
            max_actual_speed=max(max_actual_speed,float(np.hypot(raw['linear_vels_x'][0],raw['linear_vels_y'][0])))
            observation=env.getObs(sensor.observe(raw,step+1));info['obs_dict']=raw
            current=position_s(raw)
            progress+=(current-previous+length/2.)%length-length/2.;previous=current
            laps=cli.get('laps',1)
            reached=progress>=laps*length-.5 if laps>1 else bool(np.asarray(info['checkpoint_done']).all())
            if raw['collisions'][0] or truncated or reached or (terminated and laps==1):
                record['outcome']='collision' if raw['collisions'][0] else 'complete' if reached else 'timeout'
                break
        keep=len(inputs)-(min(cli['drop_collision_tail'],len(inputs)) if record['outcome']=='collision' else 0)
        # Every retained row already contains its real contiguous history; no sparse reconstruction.
        data=dict(observations=np.asarray(inputs,dtype=np.float32).reshape(-1,4321)[:keep],
                  actions=np.asarray(labels,dtype=np.float32).reshape(-1,2)[:keep],
                  applied_actions=np.asarray(applied,dtype=np.float32).reshape(-1,2)[:keep],
                  cross_track_error_m=np.asarray(errors,dtype=np.float32)[:keep],
                  teacher_applied=np.asarray(teachers,dtype=bool)[:keep])
        data['student_actions']=np.asarray(students,dtype=np.float32).reshape(-1,2)[:keep]
        if cli.get('record_pursuit_targets'):data['pursuit_targets']=np.asarray(pursuit_targets,dtype=np.float32).reshape(-1,3)[:keep]
        data['timestep_indices']=np.arange(keep,dtype=np.int32)
        if command_noise is not None:
            data.update(expert_actions=np.asarray(expert_commands,dtype=np.float64).reshape(-1,2)[:keep],
                command_perturbations=np.asarray(command_changes,dtype=np.float64).reshape(-1,2)[:keep],
                pre_action_states=np.asarray(pre_action_states,dtype=np.float64).reshape(-1,5)[:keep])
        if reference_capture is not None:data.update(reference_capture.arrays(slice(0,keep)))
        mask=np.arange(keep)%cli.get('stride',1)==0
        if cli.get('sample_hard',False):
            mask &= np.asarray(hard,dtype=bool)[:keep]
        maximum=cli.get('max_samples',0)
        if maximum and mask.sum()>maximum:
            selected=rng.choice(np.flatnonzero(mask),maximum,replace=False)
            mask[:]=False;mask[selected]=True
        data={key:value[mask] for key,value in data.items()}
        record.update(steps=len(inputs),kept=len(data['actions']),required_laps=cli.get('laps',1),
                      completed_laps=max(0,int((progress+.5)/length)),teacher_steps=int(sum(teachers)),
                      longitudinal_response=env.unwrapped.sim.agents[0].response_parameters if hasattr(env.unwrapped.sim,'agents') else None,
                      max_cross_track_error_m=float(max(errors,default=0.)))
        if cli.get('record_pursuit_targets'):record.update(pursuit_target_rows=len(pursuit_targets),pursuit_unavailable_rows=0,pursuit_invalid_handling='Fail collection immediately;never fabricate targets')
        if reference_capture is not None:record.update(reference_capture.metadata(data['timestep_indices']))
        if command_noise is not None:record.update(expert_command_noise=noise_settings,
            role='Perturbed expert qualification,not student driving',research_only=True,adoption_eligible=False,
            label_role='Noiseless expert at current perturbed state;applied_actions are separately perturbed commands',
            max_actual_speed_mps=max_actual_speed,steering_response=getattr(config,'steering_response','legacy'),timestep_s=config.timestep)
        if expert_actor:record.update(label_source='Frozen nominal BC teacher at current state,not new obstacle expertise',
            nominal_teacher_actor=str(expert_actor),nominal_teacher_actor_sha256=hashlib.sha256(Path(expert_actor).read_bytes()).hexdigest(),
            role='Frozen nominal-policy teacher with optional external command perturbation,not a new student model')
        reference=(np.column_stack((planner.waypoints[:-1,:2],planned)) if cli.get('experiment')
                   else np.column_stack((line.xs,line.ys,profile)))
        return data, np.asarray(states,dtype=np.float32).reshape(-1,6), record, reference
    finally:env.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--actor',type=Path)
    p.add_argument('--expert-only',action='store_true',help='Collect pure expert demonstrations, no student checkpoint')
    p.add_argument('--experiment',type=Path)
    p.add_argument('--forbidden-maps',nargs='*',default=[])
    p.add_argument('--map-dataset',type=Path,help='Frozen manifest; collect training split only, including approved public training maps')
    p.add_argument('--optimized-line',action='store_true',help='Qualified occupancy-constrained line candidate; record native-centerline fallback explicitly')
    p.add_argument('--stride',type=int,default=1,help='Subsample exact histories, never reconstruct sparse history')
    p.add_argument('--scan-delay-frames',type=int,default=0,help='Actual delayed scan histories; labels and measured speed remain current')
    p.add_argument('--stream-output',action='store_true',help='Stage large collections in disposable memory-mapped files')
    p.add_argument('--map-seed-offset',type=int,default=0,help='Use distinct seeded dynamics for each training map')
    p.add_argument('--max-samples',type=int,default=0,help='Cap stored exact-input rows per episode;0 keeps all selected rows')
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--maps',nargs='+',default=['Shanghai','Montreal','YasMarina'])
    p.add_argument('--seeds',nargs='+',type=int,default=[271101,271102,271103])
    p.add_argument('--validation-seeds',nargs='+',type=int,default=[271104])
    p.add_argument('--workers',type=int,default=3)
    p.add_argument('--max-steps',type=int,default=6000)
    p.add_argument('--laps',type=int,default=1)
    p.add_argument('--modes',nargs='+',choices=['cl_grid_static','cl_random_static'],default=['cl_random_static'])
    p.add_argument('--sample-hard',action='store_true',help='Store disagreement/error states plus every12th row, each with exact real history')
    p.add_argument('--record-pursuit-targets',action='store_true',help='Record the actual pre-action teacher pursuit point in ego coordinates plus0..8 speed label')
    p.add_argument('--warmup-steps',type=int,default=20)
    p.add_argument('--intervention-distance',type=float,default=.35)
    p.add_argument('--lateral-offset',type=float,default=.2)
    p.add_argument('--yaw-offset',type=float,default=.08)
    p.add_argument('--beta',type=float,default=.15)
    p.add_argument('--drop-collision-tail',type=int,default=20)
    args=p.parse_args()
    if args.scan_delay_frames<0:p.error('Nonnegative scan delay required')
    if args.optimized_line and not args.experiment:p.error('--optimized-line requires an explicit --experiment')
    if args.map_dataset:
        from utils.map_dataset import load_map_dataset,split_maps
        corpus=load_map_dataset(args.map_dataset,verify_files=True)
        args.maps=split_maps(corpus,'train',include_public=True)
        args.forbidden_maps=sorted(set(args.forbidden_maps+split_maps(corpus,'val')+split_maps(corpus,'test')+
                                      corpus['public_external_test_maps']+corpus['previous_novel_regression_maps']))
    if set(args.seeds)&set(args.validation_seeds):p.error('Disjoint collection splits required')
    if set(args.maps)&set(args.forbidden_maps):p.error('Held-out maps cannot enter collection')
    map_root=Path(__file__).resolve().parent/'installation/maps'
    if any(Path(n).name!=n or not (map_root/n).is_dir() for n in args.maps):p.error('Unknown local track')
    if args.stride<1:p.error('Positive stride required')
    if min(args.workers,args.max_steps,args.laps)<1 or not 0<=args.beta<=1 or min(args.drop_collision_tail,args.warmup_steps,args.lateral_offset,args.yaw_offset)<0 or args.intervention_distance<=0:p.error('Invalid collection limits')
    if not args.expert_only and args.actor is None:p.error('--actor required unless --expert-only')
    actor=torch.load(args.actor,map_location='cpu',weights_only=False) if args.actor else None
    from algorithm.imitation.highspeed_lidar import HighSpeedLidarPolicy
    if not args.expert_only and (not isinstance(actor,HighSpeedLidarPolicy) or actor.frames!=4 or not actor.speed_input or actor.max_speed!=8.):
        p.error('Requires four-frame speed-input 8 m/s HighSpeedLidarPolicy')
    args.actor_contract=vars(PolicyContract.from_actor(actor)) if actor is not None else vars(PolicyContract(1.,8.))
    args.output.mkdir(parents=True,exist_ok=False)
    stamp=artifact_stamp(args.output)
    jobs=[(name,seed+i*args.map_seed_offset,dict(vars(args),mode=mode,validation=seed in args.validation_seeds)) for i,name in enumerate(args.maps) for mode in args.modes for seed in args.seeds+args.validation_seeds]
    records=[];pieces=[]
    staging=DISPOSABLE_ROOT/datetime.now().strftime('%y%m%d')/'collection_shards'/hashlib.sha256(str(args.output.resolve()).encode()).hexdigest()[:12]
    if args.stream_output:staging.mkdir(parents=True,exist_ok=False)
    with ProcessPoolExecutor(max_workers=args.workers,mp_context=get_context('spawn'),initializer=None if args.expert_only else initialize_policy,initargs=() if args.expert_only else (str(args.actor),None)) as pool:
        for index,(data,states,record,reference) in enumerate(pool.map(collect_episode,jobs)):
            n=len(data['actions'])
            data['episode_indices']=np.full(n,index,dtype=np.int32)
            data['is_validation']=np.full(n,record['validation'])
            data['map_indices']=np.full(n,args.maps.index(record['map']),dtype=np.int16)
            if args.stream_output:
                shard=staging/f'{stamp}_episode_{index:03d}.npz'
                np.savez(shard,**data);pieces.append((shard,n))
            else:pieces.append(data)
            path=args.output/(stamp+f"_{record['map']}_{record['mode']}_{record['seed']}_trajectory.npz")
            np.savez_compressed(path,samples=states,columns=['time_s','x','y','actual_speed_mps','steering_rad','target_speed_mps'],expert_reference=reference)
            record.update(trajectory=str(path),split='validation' if record['validation'] else 'train')
            records.append(record);print(json.dumps(record),flush=True)
    if args.stream_output:
        total=sum(n for _,n in pieces)
        with np.load(pieces[0][0]) as first:
            data={key:np.lib.format.open_memmap(staging/(stamp+'_'+key+'.npy'),mode='w+',dtype=first[key].dtype,shape=(total,*first[key].shape[1:])) for key in first.files}
        cursor=0
        for shard,n in pieces:
            with np.load(shard) as part:
                for key,value in data.items():value[cursor:cursor+n]=part[key]
            cursor+=n
        for value in data.values():value.flush()
    else:data={key:np.concatenate([piece[key] for piece in pieces]) for key in pieces[0]}
    if not len(data['actions']) or not data['is_validation'].any() or data['is_validation'].all():raise RuntimeError('Empty collection split')
    role='expert' if args.expert_only else 'recovery'
    cfg=config_for(0,1)
    pursuit_metadata=dict(pursuit_goal_scale=4.,pursuit_wheelbase=cfg.length_f+cfg.length_r,pursuit_min_speed=0.,pursuit_max_speed=8.,pursuit_frame='ego_pose_forward_left_pre_action') if args.record_pursuit_targets else {}
    np.savez_compressed(args.output/(stamp+'_'+role+'_data.npz'),map_names=np.asarray(args.maps),**pursuit_metadata,
                        action_min_speed=args.actor_contract['min_speed'],action_max_speed=8.,**data)
    meta=dict(format='exact_cnn_inputs_v1',input='oldest to newest 4x1080 metres + current m/s',
        actor=str(args.actor.resolve()) if args.actor else None,actor_sha256=hashlib.sha256(args.actor.read_bytes()).hexdigest() if args.actor else None,
        arguments={k:str(v) if isinstance(v,Path) else v for k,v in vars(args).items()},episodes=records,
        samples_train=int((~data['is_validation']).sum()),samples_validation=int(data['is_validation'].sum()),
        min_speed=args.actor_contract['min_speed'],max_speed=8.,contract=args.actor_contract,teacher_used_only_during_collection=True,
        label_caveat='Oracle feasibility not guaranteed; failed episodes and collision tails are explicitly reported.')
    (args.output/(stamp+'_'+role+'_metadata.json')).write_text(json.dumps(meta,indent=2)+'\n')
    if args.expert_only and any(r['outcome']!='complete' for r in records):raise RuntimeError('Expert did not complete every requested lap; inspect records before training')


if __name__=='__main__':main()
