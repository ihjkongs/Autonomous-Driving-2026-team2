"""Model11: distil the frozen fast expert into a LiDAR-only recurrent policy.

The teacher and its small wall margins are preserved. Adjustable runtime
clearance assistance is a separate future component, not silently trained here.
"""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import random
import shutil
import time

import numpy as np
import torch

from algorithm.imitation.response_policy import ResponsePolicy
from finalize_response_policy import assert_independent
from train_response_policy import ROOT,REPO,SequenceData,train,export,jobs_run
from utils.body_clearance import RasterBodyClearance
from utils.response_learning import randomized_parameters
from utils.response_rollouts import make_job

NAME='11_bc_gru_qualifying_fast_raceline_8mps_dagger_avgpool4_270pts_4frames'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2)+'\n')


def verified_data(directory):
    episodes=[];speeds=[]
    for file in sorted(directory.glob('episode*/episode.npz')):
        row=json.loads(file.with_name('episode.json').read_text())
        if row['outcome']!='complete' or not row['labels_accepted']:
            raise ValueError('Failed demonstrations may not label training')
        with np.load(file) as z:
            n=len(z['scans'])
            if z['scans'].shape!=(n,1080) or any(z[k].shape!=(n,2) for k in ('actions','previous','applied')):
                raise ValueError('Episode shape mismatch')
            if any(not np.isfinite(z[k]).all() for k in z.files):raise ValueError('Nonfinite training data')
            actions=z['actions']
            if np.any(abs(actions[:,0])>.48001) or np.any(actions[:,1]<0) or np.any(actions[:,1]>8.00001):
                raise ValueError('Expert labels exceed physical action range')
            speeds.append(actions[:,1].copy())
        episodes.append(dict(seed=row['seed'],frames=n,sha256=sha(file),
            teacher_fraction=row['teacher_steps']/row['steps'] if row.get('policy') else 1.,
            recovery_reference=row.get('recovery_reference')))
    speed=np.concatenate(speeds) if speeds else np.array([])
    return dict(episodes=len(episodes),frames=len(speed),
        mean_command_speed_mps=float(speed.mean()) if len(speed) else None,
        max_command_speed_mps=float(speed.max()) if len(speed) else None,
        command_above6_fraction=float(np.mean(speed>6)) if len(speed) else None,
        details=episodes)


def collection(run,base,teacher,stage,workers,policy=None):
    count=48 if stage==0 else 32;start=30000 if stage==0 else 35000+stage*1000
    directory=run/'data'/('base' if stage==0 else f'recovery{stage}')
    summary,rows=jobs_run([make_job(seed,randomized_parameters(base,seed),teacher,2,
        directory/f'episode{seed}',policy=policy,beta=.85 if stage==1 else .6,
        jitter=True,speed_cap=8.) for seed in range(start,start+count)],workers,run/f'collection_stage{stage}.json')
    checked=verified_data(directory);write(run/f'data/stage{stage}_audit.json',checked)
    required=36 if stage==0 else 16
    if checked['episodes']<required:
        raise RuntimeError(f'Stage{stage}: only{checked["episodes"]} verified episodes; require{required}. All attempts retained.')
    return directory,dict(summary=summary,data_audit=checked)


def software_checks(policy):
    from f1tenth_stack.standalone_policy import StandalonePolicy
    extra={'metadata.json':''};cpu=torch.jit.load(str(policy),map_location='cpu',_extra_files=extra).eval()
    metadata=json.loads(extra['metadata.json']);rng=np.random.RandomState(11001)
    x=torch.from_numpy(rng.uniform(.1,15,(1,4320)).astype(np.float32))
    previous=torch.tensor([[0.,-1.]]);dt=torch.tensor([[.025]]);hidden=torch.zeros(1,1,96)
    with torch.no_grad():
        a,h=cpu(x,hidden,previous,dt)
    if not torch.isfinite(a).all() or abs(float(a[0,0]))>.48001 or not 0<=float(a[0,1])<=8:
        raise RuntimeError('Invalid exported policy output')
    runner=StandalonePolicy(policy);scan=x.numpy().reshape(4,1080)[-1].copy()
    first=runner.predict(scan,0.);runner.record_command(*first)
    runner.predict(scan,.025);runner.reset();again=runner.predict(scan,1.)
    if not np.array_equal(first,again):raise RuntimeError('Policy state did not reset exactly')
    latency=[]
    for i in range(120):
        start=time.perf_counter();action=runner.predict(scan,2.+i*.025);runner.record_command(*action)
        if i>=20:latency.append((time.perf_counter()-start)*1000)
    result=dict(metadata=metadata,finite_bounded_output=True,exact_reset=True,
        untrained_dt_column_zero=bool(torch.count_nonzero(cpu.memory.weight_ih_l0[:,-1])==0),
        cpu_latency_median_ms=float(np.median(latency)),cpu_latency_p95_ms=float(np.quantile(latency,.95)),
        latency_device='Laptop CPU, not Jetson',cuda_available=torch.cuda.is_available())
    if torch.cuda.is_available():
        gpu=torch.jit.load(str(policy),map_location='cuda').eval();gpu_h=hidden.cuda();cpu_h=hidden
        differences=[]
        with torch.no_grad():
            for i in range(32):
                xa=x+i*.001;ca,cpu_h=cpu(xa,cpu_h,previous,dt)
                ga,gpu_h=gpu(xa.cuda(),gpu_h,previous.cuda(),dt.cuda())
                differences.append(abs(ca.numpy()-ga.cpu().numpy()))
        maximum=np.max(differences,axis=(0,1));result['cpu_cuda_max_error']=maximum.tolist()
        if maximum.max()>1e-3:raise RuntimeError('CPU/CUDA exported policy disagreement')
        del gpu;torch.cuda.empty_cache()
    return result


def final_evaluation(run,protocol,base,teacher,workers,originals):
    policy=run/'sim2real/driving_policy.ts'
    frozen=dict(selected_stage=protocol['selected_stage'],artifact_sha256=sha(policy),
        training_seeds=protocol['training_seeds'],selection_seeds=protocol['selection_seeds'],
        final_stress_seeds=protocol['final_stress_seeds'],reference_seeds=protocol['reference_seeds'],
        frozen_at=datetime.now().astimezone().isoformat(),final_scores_used_for_selection=False,
        external_clearance_guard=False)
    write(run/'frozen_selection.json',frozen)
    clearance=RasterBodyClearance(ROOT/'installation/maps/Qualifying_20261201/Qualifying_20261201_map.yaml')
    comparator=next(run.parent.glob('10_*/sim2real/driving_policy.ts'))
    results={};gaps={};paired={}
    worlds=[('training_response_stress',None,protocol['final_stress_seeds']),
        ('raw8_erpm',json.loads((REPO/'reports/data/model9_independent_raw8_erpm_response_20261204/plant.json').read_text())['parameters'],protocol['reference_seeds']),
        ('raw8_lidar',json.loads((REPO/'reports/data/model9_independent_raw8_response_20261204/plant.json').read_text())['parameters'],protocol['reference_seeds'])]
    for world,parameters,seeds in worlds:
        reference_rows=None
        for case,file in [('expert',None),('model10',comparator),('model11',policy)]:
            key=f'{world}/{case}'
            results[key],rows=jobs_run([make_job(seed,
                randomized_parameters(base,seed,1.25) if parameters is None else parameters,
                teacher,5,policy=file,jitter=True,speed_cap=8.) for seed in seeds],
                workers,run/f'evaluation/{key}.json')
            gaps[key]=clearance.score(rows)
            if reference_rows is None:reference_rows=rows
            else:
                pairs=[]
                for a,b in zip(reference_rows,rows):
                    if a['seed']!=b['seed'] or a['parameters']!=b['parameters'] or a['initial_pose']!=b['initial_pose']:
                        raise RuntimeError('Final comparison changed start or physical response')
                    if a['outcome']==b['outcome']=='complete':pairs.append((a,b))
                paired[key]=dict(common_completed=len(pairs),
                    expert_lap_s=float(np.mean([a['elapsed_s']/5 for a,b in pairs])) if pairs else None,
                    learner_lap_s=float(np.mean([b['elapsed_s']/5 for a,b in pairs])) if pairs else None)
            write(run/'final_progress.json',dict(results=results,clearance=gaps,paired=paired))
    if sha(policy)!=frozen['artifact_sha256']:raise RuntimeError('Frozen candidate changed during final evaluation')
    for name,value in originals.items():
        if sha(ROOT/name)!=value:raise RuntimeError('An original policy changed')
    software=software_checks(policy);write(run/'software_checks.json',software)
    result=dict(model_number=11,name=NAME,artifact=str(policy.relative_to(REPO)),sha256=sha(policy),
        finished_at=datetime.now().astimezone().isoformat(),protocol=protocol,selection=frozen,
        results=results,clearance=gaps,paired_with_expert=paired,software_checks=software,
        physical_vehicle_validated=False,external_response_compensation=False,external_clearance_guard=False,
        sources_and_original_models_preserved=True,
        limitations=[
            'Fast teacher geometry and its small wall margins are unchanged. Runtime adjustable clearance assistance is not implemented.',
            'Input is LiDAR history plus internal previous-command/GRU memory. No map, pose, response coefficients or expert at inference.',
            'Reference response fits were inspected in earlier experiments; these are new-start comparisons, not new physical measurements.',
            'Reference response coefficients do not supply training labels or checkpoint selection scores.',
            'Lap means use completed trials only. Failed trials and body-clearance results remain in the report.',
            'Clearance is sampled at10Hz against5cm raster geometry, not continuous collision certification or measured physical clearance.',
            'No identified tyre saturation, motor-current faults, thermal or battery limits; high speed is extrapolation.',
            'This is qualifying-map training, not a guarantee on arbitrary tracks.'])
    write(run/'sim2real/deployment.json',result)
    write(REPO/'reports/model11_fast_response_training_20261204.json',result)
    print('[FINAL]',json.dumps(results),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'results/imitation'/NAME)
    parser.add_argument('--reuse-attempt',type=Path,
        help='Reuse its verified base/recovery episodes and initial learned weights; keep the original attempt unchanged')
    parser.add_argument('--workers',type=int,default=8);cli=parser.parse_args()
    run=cli.output.resolve();run.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(1);torch.manual_seed(11001);np.random.seed(11001);random.seed(11001)
    device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    frozen_source=ROOT/'results/response_speed_routes_20261204/frozen_teacher.json'
    teacher=json.loads(frozen_source.read_text())['teacher']
    plant=REPO/'reports/model9_response_identification_20261204.json'
    base=json.loads(plant.read_text())['parameters']
    originals={str(p.relative_to(ROOT)):sha(p) for n in [8,9,10]
        for p in (ROOT/'results/imitation').glob(str(n)+'_*/sim2real/driving_policy.ts')}
    source_names=['train_fast_response_policy.py','train_response_policy.py','algorithm/imitation/response_policy.py',
        'utils/response_learning.py','utils/response_rollouts.py','utils/body_clearance.py',
        'utils/rule_based.py','utils/speed_profile.py','configs/experiment_qualifying_selected_6mps.yaml']
    for name in source_names:
        dest=run/'backup'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,dest)
    shutil.copy2(plant,run/'backup/response_identification.json')
    shutil.copy2(frozen_source,run/'backup/frozen_fast_teacher.json')
    route=ROOT/teacher['raceline_directory']/'Qualifying_20261201.npz'
    shutil.copy2(route,run/'backup/Qualifying_20261201.npz')
    protocol=dict(started_at=datetime.now().astimezone().isoformat(),model_number=11,seed=11001,device=str(device),
        teacher=teacher,teacher_sha256=sha(frozen_source),route_sha256=sha(route),
        plant_sha256=sha(plant),plant_parameters=base,
        command_speed_cap_mps=8.,input='4 chronological1080-ray frames; spatial avgpool4->270 per frame; CNN+GRU96',
        method='Final-actuator-command BC plus2 simulated DAgger collection rounds; no slow real auxiliary labels',
        initial_updates=4800,recovery_updates=1600,selection_seeds=list(range(33000,33012)),
        final_stress_seeds=list(range(34000,34024)),reference_seeds=list(range(35000,35012)),
        source_sha256={name:sha(ROOT/name) for name in source_names},original_policy_sha256=originals,
        selection_rule='Most completed three-lap development trials, then lowest completed-trial mean lap. Final results never choose weights.',
        external_clearance_guard=False,teacher_margin_redesign=False,
        original_wall_margin_audit='reports/fast_expert_clearance_audit_20261204.json',
        physical_vehicle_validated=False,
        neural_structure=dict(internal_command_rates=dict(steering_radps=3.5,acceleration_mps2=3.,
            deceleration_mps2=4.,nominal_step_s=.025),steering_saturation_scale=1.1,
            auxiliary_absolute_candidate_loss_weight=.5),
        recovery_teacher_probabilities=[.85,.6],initial_attempt='reports/model11_initial_training_attempt_20261204.json')
    write(run/'protocol.json',protocol)
    actor=ResponsePolicy(max_speed=8.,steering_saturation=1.1,command_limits=True)
    warm=next(run.parent.glob('8_*/sim2real/driving_policy.ts'))
    actor.initialize_from_model8(torch.jit.load(str(warm),map_location='cpu'))
    reused_base=None;extra_data=[]
    if cli.reuse_attempt:
        source=cli.reuse_attempt.resolve();old=json.loads((source/'protocol.json').read_text())
        if old['teacher_sha256']!=protocol['teacher_sha256'] or old['route_sha256']!=protocol['route_sha256'] or old['plant_parameters']!=base:
            raise ValueError('Reuse requires identical fast teacher, route and response family')
        reused_base=run/'data/base';shutil.copytree(source/'data/base',reused_base)
        shutil.copy2(source/'collection_stage0.json',run/'collection_stage0.json')
        previous_recovery=source/'data/recovery1'
        if previous_recovery.exists():
            destination=run/'data/initial_recovery'
            for ep in previous_recovery.glob('episode*'):
                if (ep/'episode.npz').exists():shutil.copytree(ep,destination/ep.name)
            if destination.exists():extra_data.append(destination)
        weights=source/'stages/0/weights.pt';actor.load_state_dict(torch.load(weights,map_location='cpu'))
        protocol['reused_attempt']=dict(path=str(source.relative_to(REPO)),weights_sha256=sha(weights),
            base_data=verified_data(reused_base),extra_recovery=[verified_data(p) for p in extra_data])
        write(run/'protocol.json',protocol)
    datasets=[];stages=[];best=None;selected=None;target=run/'sim2real/driving_policy.ts'
    with (run/'training.jsonl').open('w') as log:
        for stage in range(3):
            if stage:actor.load_state_dict(torch.load(run/'best_weights.pt',map_location='cpu'))
            if stage==0 and reused_base:
                directory=reused_base
                collection_report=dict(reused=True,data_audit=verified_data(directory))
            else:
                directory,collection_report=collection(run,base,teacher,stage,cli.workers,target if stage else None)
            datasets.append(directory)
            if stage==0:datasets.extend(extra_data)
            sampler=SequenceData(datasets,real_path=None,seed=11001+stage,max_speed=8.)
            train(actor,sampler,device,4800 if stage==0 else 1600,4e-5 if stage==0 else 3e-5,log,stage)
            checkpoint=run/f'stages/{stage}';checkpoint.mkdir(parents=True)
            torch.save(actor.state_dict(),checkpoint/'weights.pt');export(actor,checkpoint/'driving_policy.ts')
            development,_=jobs_run([make_job(seed,randomized_parameters(base,seed),teacher,3,
                policy=checkpoint/'driving_policy.ts',jitter=True,speed_cap=8.) for seed in protocol['selection_seeds']],
                cli.workers,checkpoint/'development.json')
            score=(development['completed'],-(development['mean_lap_s'] or 1e6))
            if best is None or score>best:
                best,selected=score,stage;torch.save(actor.state_dict(),run/'best_weights.pt')
                target.parent.mkdir(exist_ok=True);shutil.copy2(checkpoint/'driving_policy.ts',target)
            stages.append(dict(stage=stage,collection=collection_report,development=development,selected_stage=selected))
            write(run/'stages.json',stages)
    attempted=[json.loads(file.read_text())['seed'] for file in (run/'data').glob('*/episode*/episode.json')]
    assert_independent(attempted,protocol['selection_seeds'],protocol['final_stress_seeds']+protocol['reference_seeds'])
    if set(protocol['final_stress_seeds'])&set(protocol['reference_seeds']):raise ValueError('Final seed overlap')
    protocol.update(selected_stage=selected,stages=stages,training_seeds=sorted(set(attempted)),
        trained_at=datetime.now().astimezone().isoformat())
    write(run/'protocol.json',protocol)
    if any(sha(ROOT/name)!=value for name,value in protocol['source_sha256'].items()):
        raise RuntimeError('Training source changed during the experiment')
    final_evaluation(run,protocol,base,teacher,cli.workers,originals)


if __name__=='__main__':main()
