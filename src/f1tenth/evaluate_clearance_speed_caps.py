"""Frozen Model8 baseline versus Model13, at command caps6/8, ten continuous laps.

Independent evaluation only: never selects or updates model weights. Fresh
starts are paired across both models and both caps. Each episode is resumable.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from datetime import datetime
import json
from multiprocessing import get_context
from pathlib import Path
import time

import numpy as np
import torch

from train_clearance_rl import ROOT,REPO,MAP,StandalonePolicy,load_plants,sha,summary
from search_clearance_policy import write
from utils.body_clearance import RasterBodyClearance
from utils.clearance_rl import ClearanceEnvironment
from utils.response_learning import randomized_parameters

ENV=None
RUNNERS={}


def initialize_worker():
    global ENV
    torch.set_num_threads(1)
    ENV=ClearanceEnvironment(RasterBodyClearance(MAP),max_steps=24000)


def capped_command(runner,scan,now,cap):
    action=np.array(runner.predict(scan,now),dtype=np.float32)
    action[1]=np.clip(action[1],0.,cap)
    # Crucial: recurrent policies must remember the selected capped command,
    # rather than the uncapped prediction, as on the vehicle runner.
    runner.record_command(float(action[0]),float(action[1]))
    return action


def evaluate_episode(job):
    file,expected_hash,seed,parameters,cap,laps=job
    if sha(Path(file))!=expected_hash:raise RuntimeError('Policy changed during evaluation')
    if file not in RUNNERS:RUNNERS[file]=StandalonePolicy(file)
    runner=RUNNERS[file];runner.reset()
    obs,previous=ENV.reset(seed,parameters,laps)
    crossing_times=[];next_lap=1;last_progress=0.;max_command=0.;capped_steps=0
    for i in range(ENV.max_steps):
        action=capped_command(runner,obs[-1080:],i*.025,cap)
        max_command=max(max_command,float(action[1]))
        capped_steps+=int(action[1]>=cap-1e-5)
        (obs,previous),_,done,row=ENV.step(action)
        progress=ENV.progress/ENV.length
        while next_lap<=laps and progress>=next_lap:
            fraction=(next_lap-last_progress)/(progress-last_progress)
            crossing_times.append((i+float(np.clip(fraction,0.,1.)))*.025)
            next_lap+=1
        last_progress=progress
        if done:
            lap_times=np.diff([0.]+crossing_times).tolist()
            row.update(policy=file,policy_sha256=expected_hash,command_speed_cap_mps=cap,
                whole_laps_completed=len(crossing_times),lap_times_s=lap_times,
                first_lap_includes_standing_start=True,
                flying_lap_times_s=lap_times[1:],max_command_speed_mps=max_command,
                fraction_commands_at_cap=capped_steps/(i+1),
                timeout_s=ENV.max_steps*.025)
            return row
    raise RuntimeError('Evaluation environment did not terminate')


def aggregate(rows):
    result=summary(rows)
    completed=[r for r in rows if r['outcome']=='complete']
    flying=[v for r in completed for v in r['flying_lap_times_s']]
    result.update(required_continuous_laps=10,
        all_trials_complete=len(completed)==len(rows),
        total_whole_laps=sum(r['whole_laps_completed'] for r in rows),
        completed_trial_flying_lap_mean_s=float(np.mean(flying)) if flying else None,
        completed_trial_flying_lap_fastest_s=float(min(flying)) if flying else None,
        max_command_speed_mps=max(r['max_command_speed_mps'] for r in rows),
        other_failures={name:sum(r['outcome']==name for r in rows)
                        for name in ['timeout','progress_jump']})
    return result


def comparison(a,b):
    pairs=[(x,y) for x,y in zip(a,b) if x['outcome']==y['outcome']=='complete']
    old=float(np.mean([x['elapsed_s']/10 for x,y in pairs])) if pairs else None
    new=float(np.mean([y['elapsed_s']/10 for x,y in pairs])) if pairs else None
    return dict(common_completed_trials=len(pairs),reference_lap_s=old,
        candidate_lap_s=new,reduction_percent=100*(1-new/old) if pairs else None)


def plot(report,output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(2,2,figsize=(12,8),layout='constrained')
    names=['baseline / cap6','baseline / cap8','Model13 / cap6','Model13 / cap8']
    keys=[f'{model}/cap{cap}' for model in ['baseline','model13'] for cap in [6,8]]
    colors=['#8295ab','#8295ab','#258b78','#258b78']
    for i,world in enumerate(['primary_erpm','response_family_stress']):
        rows=[report['results'][world+'/'+key] for key in keys]
        ax=axes[i,0];counts=[r['completed'] for r in rows]
        ax.bar(names,counts,color=colors);ax.set_ylim(0,25)
        ax.set_title(world+' | continuous10-lap completion')
        ax.set_ylabel('Completed trials /24');ax.tick_params(axis='x',rotation=15)
        for j,n in enumerate(counts):ax.text(j,n+.3,str(n),ha='center')
        ax=axes[i,1]
        for j,r in enumerate(rows):
            value=r['mean_lap_s']
            if value is not None:
                ax.bar(j,value,color=colors[j]);ax.text(j,value+.15,f'{value:.2f}',ha='center')
        ax.set_xticks(range(4),names,rotation=15)
        ax.set_ylabel('Seconds /lap, successful trials only')
        ax.set_title('Survivor means: use paired comparisons in JSON')
    fig.suptitle('Frozen policies |6 vs8 m/s command caps |24 paired starts | no retraining\n'
                 'Cap is not achieved vehicle speed; calibrated-response simulation, not physical validation')
    output.parent.mkdir(parents=True,exist_ok=True);fig.savefig(output,dpi=170);plt.close(fig)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers',type=int,default=8)
    parser.add_argument('--output',type=Path,default=REPO/'reports/model13_6vs8_10laps_20261204.json')
    cli=parser.parse_args();torch.set_num_threads(1)
    run=ROOT/'results/clearance_6vs8_10laps_20261204';run.mkdir(parents=True,exist_ok=True)
    model_dir=next((ROOT/'results/imitation').glob('13_*'))
    files=dict(baseline=model_dir/'initial_policy.ts',model13=model_dir/'sim2real/driving_policy.ts')
    hashes={name:sha(file) for name,file in files.items()}
    sources=['evaluate_clearance_speed_caps.py','utils/clearance_rl.py',
             'utils/body_clearance.py','utils/response_learning.py',
             '../f1tenth_ros/f1tenth_stack/f1tenth_stack/standalone_policy.py']
    source_hashes={name:sha(ROOT/name) for name in sources}
    families,family_names=load_plants();seeds=list(range(68000,68024))
    protocol=dict(started_at=datetime.now().astimezone().isoformat(),
        purpose='Compare speed caps6 and8 with ten continuous laps; frozen weights, no training/selection',
        baseline='Frozen Model8 CNN plus same internal3m/s2 acceleration,4m/s2 deceleration and3.5rad/s steering rates; zero learned correction',
        candidate='Frozen Model13 generation16; same internal command rates',
        command_speed_caps_mps=[6.,8.],required_continuous_laps=10,
        evaluation_seeds=seeds,seed_set_previously_used_for_training_or_selection=False,
        primary_response=family_names[0],stress_response_families=family_names,
        stress_strength=1.25,paired_initial_poses=True,timeout_s=600.,
        full_body_collision_hz=40.,external_response_compensation=False,
        physical_vehicle_validated=False,model_sha256=hashes,source_sha256=source_hashes,
        historical_5lap_training_sources_preserved_in_model_backup=True,
        evaluation_source_change='Only environment timeout made configurable; default remains4800steps. No model weights or physical response changed.')
    saved_protocol=run/'protocol.json'
    if saved_protocol.exists():
        old=json.loads(saved_protocol.read_text())
        if any(old[k]!=protocol[k] for k in ['model_sha256','source_sha256','evaluation_seeds']):
            raise ValueError('Existing run has different source, models or seeds')
        protocol=old
    else:write(saved_protocol,protocol)
    specifications=[]
    for world in ['primary_erpm','response_family_stress']:
        parameters=[families[0] if world=='primary_erpm' else
            randomized_parameters(families[i%3],seed,1.25).tolist()
            for i,seed in enumerate(seeds)]
        for model,file in files.items():
            for cap in [6,8]:
                for seed,p in zip(seeds,parameters):
                    path=run/f'episodes/{world}/{model}/cap{cap}/{seed}.json'
                    job=(str(file),hashes[model],seed,list(p),float(cap),10)
                    specifications.append((world,model,cap,seed,path,job))
    rows={};pending=[]
    for spec in specifications:
        world,model,cap,seed,path,job=spec
        if path.exists():
            row=json.loads(path.read_text())
            if (row['seed']!=seed or row['parameters']!=job[3] or
                row['policy_sha256']!=job[1] or row['command_speed_cap_mps']!=cap or
                row['required_laps']!=10):raise ValueError('Cached episode mismatch')
            rows[(world,model,cap,seed)]=row
        else:pending.append(spec)
    start=time.monotonic();print('[Start]',len(pending),'pending /',len(specifications),'total',flush=True)
    with ProcessPoolExecutor(cli.workers,mp_context=get_context('spawn'),initializer=initialize_worker) as pool:
        futures={pool.submit(evaluate_episode,spec[-1]):spec for spec in pending}
        for future in as_completed(futures):
            world,model,cap,seed,path,job=futures[future]
            row=future.result();write(path,row);rows[(world,model,cap,seed)]=row
            if len(rows)%8==0 or len(rows)==len(specifications):
                print('[Progress]',len(rows),'/',len(specifications),'elapsed',round(time.monotonic()-start,1),
                    'last',world,model,cap,row['outcome'],round(row['progress_laps'],3),flush=True)
    results={};groups={}
    for world in ['primary_erpm','response_family_stress']:
        for model in files:
            for cap in [6,8]:
                key=f'{world}/{model}/cap{cap}';group=[rows[(world,model,cap,s)] for s in seeds]
                groups[key]=group;results[key]=aggregate(group)
                print('[Result]',key,json.dumps(results[key]),flush=True)
        reference=groups[f'{world}/baseline/cap6']
        for model in files:
            for cap in [6,8]:
                for a,b in zip(reference,groups[f'{world}/{model}/cap{cap}']):
                    if a['initial_pose']!=b['initial_pose'] or a['parameters']!=b['parameters']:
                        raise RuntimeError('Unpaired initial conditions')
    paired={}
    for world in ['primary_erpm','response_family_stress']:
        for cap in [6,8]:
            paired[f'{world}/model13_vs_baseline/cap{cap}']=comparison(
                groups[f'{world}/baseline/cap{cap}'],groups[f'{world}/model13/cap{cap}'])
        for model in files:
            paired[f'{world}/{model}/cap8_vs_cap6']=comparison(
                groups[f'{world}/{model}/cap6'],groups[f'{world}/{model}/cap8'])
    for name,file in files.items():
        if sha(file)!=hashes[name]:raise RuntimeError('Model was changed')
    for name,digest in source_hashes.items():
        if sha(ROOT/name)!=digest:raise RuntimeError('Evaluation source was changed')
    figure=REPO/'reports/figures/model13_6vs8_10laps_20261204.png'
    report=dict(protocol=protocol,results=results,paired_completed_comparison=paired,
        outcome_criteria='Ten continuous laps with no reset/contact; any collision/progress jump/timeout fails that trial',
        acceptance='24/24 ten-lap trials per response condition. Compare speed only alongside completion; paired successful trials for lap-time differences.',
        all_conditions_passed=all(r['all_trials_complete'] for r in results.values()),
        physical_vehicle_validated=False,weights_changed=False,
        finished_at=datetime.now().astimezone().isoformat(),
        episode_directory=str((run/'episodes').relative_to(REPO)),
        comparison_figure=str(figure.relative_to(REPO)),
        limitations=['Previously known response fits, fresh starts; not an unseen physical system.',
            'No tyre/current/thermal identification;8m/s cap does not establish safe physical top speed.',
            'Means over different surviving starts are not a matched speed comparison.',
            'First lap includes acceleration from rest; flying laps also reported.',
            'Finite40Hz body checks on5cm raster are not continuous collision certification.'])
    write(cli.output,report);plot(report,figure)
    print('[Done]',cli.output,flush=True)


if __name__=='__main__':main()
