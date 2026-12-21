"""Frozen-candidate blind twelve-lap tests in the identified-response simulator."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from datetime import datetime
import json
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import torch

from train_clearance_rl import ROOT,REPO,MAP,load_plants,sha,summary
from evaluate_clearance_speed_caps import initialize_worker,evaluate_episode
from utils.response_learning import randomized_parameters
from search_clearance_policy import write


def aggregate(rows):
    result=summary(rows);good=[r for r in rows if r['outcome']=='complete']
    flying=[x for r in good for x in r['flying_lap_times_s']]
    result.update(required_continuous_laps=12,all_trials_complete=len(good)==len(rows),
        total_whole_laps=sum(r['whole_laps_completed'] for r in rows),
        flying_lap_mean_s=float(np.mean(flying)) if flying else None,
        max_command_speed_mps=max(r['max_command_speed_mps'] for r in rows))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--model',type=int,required=True)
    parser.add_argument('--workers',type=int,default=8);parser.add_argument('--seed-start',type=int,default=164000)
    cli=parser.parse_args();torch.set_num_threads(1)
    directory=next((ROOT/'results/imitation').glob(f'{cli.model}_*'))
    selection=directory/'selection.json'
    if not selection.exists():raise ValueError('Freeze a completed development selection first')
    candidate=directory/'sim2real/driving_policy.ts'
    baseline=next((ROOT/'results/imitation').glob('13_*/sim2real/driving_policy.ts'))
    files=dict(candidate=candidate,model13=baseline);hashes={n:sha(f) for n,f in files.items()}
    run=ROOT/f'results/fast_response_blind_model{cli.model}_seed{cli.seed_start}_20261205';run.mkdir(parents=True,exist_ok=True)
    families,names=load_plants();seeds=list(range(cli.seed_start,cli.seed_start+24))
    source_names=['validate_fast_response_candidate.py','evaluate_clearance_speed_caps.py','utils/clearance_rl.py',
                  'utils/body_clearance.py','utils/response_learning.py','../f1tenth_ros/f1tenth_stack/f1tenth_stack/standalone_policy.py']
    source_hashes={name:sha(ROOT/name) for name in source_names}
    protocol=dict(model_number=cli.model,started_at=datetime.now().astimezone().isoformat(),
        selected_policy_sha256=hashes['candidate'],selection_json_sha256=sha(selection),
        model_sha256=hashes,source_sha256=source_hashes,map_yaml_sha256=sha(MAP),
        map_image_sha256=sha(MAP.parent/'Qualifying_20261201_map.png'),
        simulator='identified-response ResponseSim, not the original vehicle model',
        test_seeds=seeds,used_for_training_or_selection=False,laps=12,
        command_speed_caps_mps=[6.,8.],family_names=names,stress_strength=1.25,
        collision_rule='Native collision OR full0.57x0.29m body touching occupied5cm raster, at40Hz',
        target_primary_cap8_mean_lap_s=15.5,required_successful_trials_per_case=24,
        previous_command_feedback_after_cap=True,external_assistance=False,
        physical_vehicle_validated=False)
    pfile=run/'protocol.json'
    if pfile.exists():
        old=json.loads(pfile.read_text())
        for key in ['model_sha256','source_sha256','test_seeds','selection_json_sha256']:
            if old[key]!=protocol[key]:raise ValueError('Changed blind test protocol')
        protocol=old
    else:write(pfile,protocol)
    all_rows={};pending=[]
    for world in ['primary','stress']:
        params=[families[0] if world=='primary' else randomized_parameters(families[i%3],s,1.25).tolist() for i,s in enumerate(seeds)]
        for name,file in files.items():
            for cap in [6,8]:
                for seed,p in zip(seeds,params):
                    key=(world,name,cap,seed);path=run/f'episodes/{world}/{name}/cap{cap}/{seed}.json'
                    if path.exists():
                        row=json.loads(path.read_text())
                        if row['policy_sha256']!=hashes[name] or row['required_laps']!=12 or row['parameters']!=list(p):raise ValueError('Changed cached episode')
                        all_rows[key]=row
                    else:pending.append((key,path,(str(file),hashes[name],seed,list(p),float(cap),12)))
    print('[Start]',len(pending),'pending/192',flush=True)
    with ProcessPoolExecutor(cli.workers,mp_context=get_context('spawn'),initializer=initialize_worker) as pool:
        futures={pool.submit(evaluate_episode,item[-1]):item for item in pending}
        for future in as_completed(futures):
            key,path,job=futures[future];row=future.result();write(path,row);all_rows[key]=row
            if len(all_rows)%8==0:print('[Progress]',len(all_rows),'/192',key[:3],row['outcome'],round(row['progress_laps'],3),flush=True)
    results={};groups={};paired={}
    for world in ['primary','stress']:
        for name in files:
            for cap in [6,8]:
                key=f'{world}/{name}/cap{cap}';rows=[all_rows[(world,name,cap,s)] for s in seeds]
                groups[key]=rows;results[key]=aggregate(rows);print('[Result]',key,json.dumps(results[key]),flush=True)
        for cap in [6,8]:
            a=groups[f'{world}/model13/cap{cap}'];b=groups[f'{world}/candidate/cap{cap}']
            for x,y in zip(a,b):
                if x['initial_pose']!=y['initial_pose'] or x['parameters']!=y['parameters']:raise RuntimeError('Unpaired states')
            pairs=[(x,y) for x,y in zip(a,b) if x['outcome']==y['outcome']=='complete']
            old=float(np.mean([x['elapsed_s']/12 for x,y in pairs])) if pairs else None
            new=float(np.mean([y['elapsed_s']/12 for x,y in pairs])) if pairs else None
            paired[f'{world}/cap{cap}']=dict(common_completed=len(pairs),model13_lap_s=old,candidate_lap_s=new,
                reduction_percent=100*(1-new/old) if pairs else None)
    for name,file in files.items():
        if sha(file)!=hashes[name]:raise RuntimeError('Changed policy')
    for name,digest in source_hashes.items():
        if sha(ROOT/name)!=digest:raise RuntimeError('Changed evaluation source')
    completion_passed=all(results[f'{world}/candidate/cap{cap}']['all_trials_complete'] for world in ['primary','stress'] for cap in [6,8])
    speed=results['primary/candidate/cap8']['mean_lap_s'];speed_passed=speed is not None and speed<=15.5
    report=dict(protocol=protocol,results=results,paired_completed_comparison=paired,
        all_12lap_completion_conditions_passed=completion_passed,primary_cap8_speed_target_passed=speed_passed,
        simulation_target_passed=completion_passed and speed_passed,physical_vehicle_validated=False,
        deploy_to_physical_vehicle_automatically=False,finished_at=datetime.now().astimezone().isoformat(),
        episode_directory=str((run/'episodes').relative_to(REPO)),
        limitations=['Known fitted response families, fresh starts and randomized parameters; not a full physical digital twin.',
            'No identified tyre saturation, motor fault/current, battery or temperature model.',
            'Different survivor sets must not be compared as a paired lap-time gain.'])
    output=REPO/f'reports/model{cli.model}_response_sim_final12laps_20261205.json';write(output,report)
    print('[Done]',output,'simulation_target_passed',report['simulation_target_passed'],flush=True)


if __name__=='__main__':main()
