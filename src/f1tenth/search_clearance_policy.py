"""Model13: cross-entropy evolutionary search of a neural policy's correction layer.

Uses complete/crashed simulation rollouts to optimize9 coefficients, rather
than calling it full-network PPO. Selected weights and actor are one TorchScript
file. Only LiDAR and the previous selected command are used during inference.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
import json
import os
from multiprocessing import get_context
from pathlib import Path
import shutil
import time

import numpy as np
import torch

from algorithm.imitation.adaptive_clearance_policy import AdaptiveClearancePolicy
from algorithm.imitation.clearance_policy import export_clearance_policy
from train_clearance_rl import ROOT,REPO,sha,write,load_plants,evaluate_job,summary,checkpoint_key
from utils.response_learning import randomized_parameters

NAME='13_rl_cem_qualifying_clearance_8mps_avgpool4_270pts_4frames'
LOW=np.array([-.1,-.06,0.,-.12,-.15,-.9,-.7,0.,-.18])
HIGH=np.array([.4,.08,3.,.12,.9,.15,.2,3.,.18])
MIN_STD=np.array([.02,.004,.1,.01,.03,.04,.04,.1,.01])


def write(path,data):
    """Atomic checkpoints: retain the previous complete file across a reboot."""
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_name(path.name+'.partial')
    with temporary.open('w') as stream:
        json.dump(data,stream,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,path)


def atomic_copy(source,destination):
    destination.parent.mkdir(parents=True,exist_ok=True)
    temporary=destination.with_name(destination.name+'.partial')
    shutil.copy2(source,temporary);os.replace(temporary,destination)


def rng_state(rng):
    name,keys,pos,has_gauss,cached=rng.get_state()
    return dict(name=name,keys=keys.tolist(),pos=pos,has_gauss=has_gauss,cached=cached)


def restore_rng(rng,state):
    rng.set_state((state['name'],np.array(state['keys'],np.uint32),state['pos'],state['has_gauss'],state['cached']))


def export(actor,path):
    metadata=export_clearance_policy(actor,path)
    metadata.update(optimization='CEM evolutionary episodic policy search, not full-network PPO',
        hidden_size=2,internal_state='Previous selected command and previous BASE steering/speed. No GRU.',
        structured_correction_coefficients=actor.coefficients.detach().cpu().tolist(),
        correction_features=['base_steer','constant','base_minus_previous_steer','left_right_clearance_balance',
            'base_speed','base_speed_times_abs_steer','base_speed_times_frontal_approach','base_speed_derivative',
            'frontal_left_right_preview'])
    module=torch.jit.load(str(path));torch.jit.save(module,str(path),_extra_files={'metadata.json':json.dumps(metadata)})


def grouped_evaluation(pool,cases,seeds,parameters,laps,destination,teacher=None):
    cached={}
    for name,file in cases:
        path=destination/f'{name}.json'
        if not path.exists():break
        saved=json.loads(path.read_text());rows=saved['episodes']
        if (saved.get('policy_sha256')!=(sha(file) if file else 'expert') or len(rows)!=len(seeds)
            or any(r['seed']!=s or r['parameters']!=list(p) or r['required_laps']!=laps for r,s,p in zip(rows,seeds,parameters))):break
        cached[name]=(saved['summary'],rows)
    if len(cached)==len(cases):return cached
    jobs=[(str(file) if file else None,s,p,laps,teacher) for name,file in cases for s,p in zip(seeds,parameters)]
    rows=list(pool.map(evaluate_job,jobs));result={}
    for i,(name,file) in enumerate(cases):
        episodes=rows[i*len(seeds):(i+1)*len(seeds)];score=summary(episodes)
        result[name]=(score,episodes)
        write(destination/f'{name}.json',dict(summary=score,episodes=episodes,policy_sha256=sha(file) if file else 'expert'))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'results/imitation'/NAME)
    parser.add_argument('--generations',type=int,default=20)
    parser.add_argument('--population',type=int,default=24)
    parser.add_argument('--workers',type=int,default=8)
    parser.add_argument('--resume',action='store_true',help='Continue the last atomically completed generation')
    cli=parser.parse_args();run=cli.output.resolve();run.mkdir(parents=True,exist_ok=cli.resume)
    torch.set_num_threads(1);rng=np.random.RandomState(13004);torch.manual_seed(13004)
    families,names=load_plants();original=next((ROOT/'results/imitation').glob('8_*/sim2real/driving_policy.ts'))
    actor=AdaptiveClearancePolicy();actor.initialize(torch.jit.load(str(original),map_location='cpu'))
    files=['search_clearance_policy.py','algorithm/imitation/adaptive_clearance_policy.py',
        'algorithm/imitation/clearance_policy.py','utils/clearance_rl.py','train_clearance_rl.py',
        'utils/body_clearance.py','utils/response_learning.py']
    originals={str(p.relative_to(REPO)):sha(p) for n in [8,9,10,11]
        for p in (ROOT/'results/imitation').glob(str(n)+'_*/sim2real/driving_policy.ts')}
    protocol=dict(started_at=datetime.now().astimezone().isoformat(),model_number=13,
        method='Cross-entropy evolutionary episodic policy search of9 structured correction coefficients',
        pretrained_deep_encoder='Model8, frozen',new_full_deep_encoder_trained=False,
        actor_inputs='4LiDAR frames + internally stored previous selected command only',
        map_or_pose_at_inference=False,oracle_response_at_inference=False,
        clearance_reward='Full-body40Hz raster distances; native collision or body contact terminates episode',
        coefficient_names=['steer_gain_delta','steer_bias_rad','steer_lead','wall_balance_gain_rad',
                           'speed_gain_delta','corner_speed_gain','frontal_speed_gain','speed_lead','frontal_preview_gain'],
        bounds=[LOW.tolist(),HIGH.tolist()],population=cli.population,generations=cli.generations,
        training_seed_schedule='620000+generation*3+family, rotating starts, one lap per response family',
        training_families=names,selection_seeds=list(range(63000,63012)),final_seeds=list(range(66000,66024)),
        final_scores_used_for_selection=False,
        selection_rule='Most complete3lap development trials, then lowest completed-trial lap time, then partial progress.',
        source_sha256={f:sha(ROOT/f) for f in files},original_sha256=originals,
        initial_prior=[.1,.02,.8,0.,.35,-.2,-.2,.4,0.],elite_count=6,
        training_ranking='Completed one-lap trials first, then partial progress if incomplete, then faster mean lap, then minimum gap.',
        physical_vehicle_validated=False)
    if cli.resume:
        old=json.loads((run/'protocol.json').read_text())
        if old['source_sha256']!=protocol['source_sha256'] or old['population']!=cli.population or old['generations']!=cli.generations:
            raise ValueError('Resume requires identical source, population and generation count')
        protocol=old;protocol.setdefault('resumed_at',[]).append(datetime.now().astimezone().isoformat())
    else:
        for f in files:
            p=run/'backup'/f;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/f,p)
    protocol['cpu_affinity']=sorted(os.sched_getaffinity(0))
    protocol['cpu_thread_environment']={k:os.environ.get(k) for k in ['KMP_AFFINITY','OMP_PROC_BIND','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS']}
    write(run/'protocol.json',protocol)
    target=run/'sim2real/driving_policy.ts'
    if not cli.resume:
        export(actor,target);atomic_copy(target,run/'initial_policy.ts')
    dev=protocol['selection_seeds'];dev_p=[randomized_parameters(families[i%3],s,.6) for i,s in enumerate(dev)]
    mean=np.array(protocol['initial_prior']);std=np.array([.1,.025,.5,.03,.25,.25,.2,.5,.05])
    best_parameters=np.zeros(9);history=[];start=time.monotonic();selected=0;first_generation=1
    with ProcessPoolExecutor(cli.workers,mp_context=get_context('spawn')) as pool:
        scores=grouped_evaluation(pool,[('initial',run/'initial_policy.ts')],dev,dev_p,3,run/'development/initial')
        best=scores['initial'][0];best_key=checkpoint_key(best)
        if cli.resume and (run/'checkpoint.json').exists():
            saved=json.loads((run/'checkpoint.json').read_text())
            if sha(target)!=saved['selected_policy_sha256']:
                snapshot=run/saved['selected_policy_snapshot']
                if sha(snapshot)!=saved['selected_policy_sha256']:raise ValueError('Checkpoint policy snapshot corrupted')
                atomic_copy(snapshot,target)
            mean=np.array(saved['mean']);std=np.array(saved['std']);best_parameters=np.array(saved['best_parameters'])
            selected=saved['selected'];best=saved['best'];best_key=checkpoint_key(best);history=saved['history']
            first_generation=saved['generation']+1;restore_rng(rng,saved['rng_state'])
            print('[Resume] next generation',first_generation,flush=True)
        print('[Initial]',json.dumps(best),flush=True)
        for generation in range(first_generation,cli.generations+1):
            parameters=np.clip(rng.normal(mean,std,(cli.population,9)),LOW,HIGH)
            parameters[0]=best_parameters;parameters[1]=mean
            files=[]
            for i,p in enumerate(parameters):
                with torch.no_grad():actor.coefficients.copy_(torch.from_numpy(p).float())
                file=run/f'population/generation{generation}/candidate{i}.ts';export(actor,file);files.append((str(i),file))
            seeds=[620000+generation*3+i for i in range(3)]
            plants=[randomized_parameters(families[i],s,.6) for i,s in enumerate(seeds)]
            results=grouped_evaluation(pool,files,seeds,plants,1,run/f'search/generation{generation}')
            def rank(i):
                score=results[str(i)][0]
                return (score['completed'],score['mean_progress_laps'] if score['completed']<3 else 1.,
                        -(score['mean_lap_s'] or 1e6),score['minimum_body_clearance_40hz_m'])
            order=sorted(range(cli.population),key=rank,reverse=True);elite=parameters[order[:6]]
            mean=.4*mean+.6*elite.mean(0);std=np.maximum(MIN_STD,.3*std+.7*elite.std(0))
            candidate=order[0];record=dict(generation=generation,elapsed_s=time.monotonic()-start,
                training_best=results[str(candidate)][0],parameters=parameters[candidate].tolist(),
                search_mean=mean.tolist(),search_std=std.tolist())
            if generation%2==0 or generation==cli.generations:
                candidates=[('winner',files[candidate][1])]
                score,rows=grouped_evaluation(pool,candidates,dev,dev_p,3,run/f'development/generation{generation}')['winner']
                record['development']=score
                if checkpoint_key(score)>best_key:
                    best_key=checkpoint_key(score);best=score;selected=generation;best_parameters=parameters[candidate].copy()
                    atomic_copy(files[candidate][1],target)
                record['selected_generation']=selected
            history.append(record)
            snapshot=run/f'checkpoint_policies/generation{generation}.ts'
            atomic_copy(target,snapshot)
            write(run/'checkpoint.json',dict(generation=generation,mean=mean.tolist(),std=std.tolist(),
                best_parameters=best_parameters.tolist(),selected=selected,best=best,history=history,
                rng_state=rng_state(rng),selected_policy_sha256=sha(target),
                selected_policy_snapshot=str(snapshot.relative_to(run))))
            write(run/'history.json',history)
            print('[Search]',json.dumps(record),flush=True)
        selection=dict(generation=selected,parameters=best_parameters.tolist(),development=best,
            policy_sha256=sha(target),frozen_at=datetime.now().astimezone().isoformat(),final_scores_used_for_selection=False)
        write(run/'frozen_selection.json',selection)
        final=protocol['final_seeds'];teacher=json.loads((ROOT/'results/response_speed_routes_20261204/frozen_teacher.json').read_text())['teacher']
        results={};paired={}
        for world,parameters in [('primary_erpm',[families[0]]*len(final)),
            ('response_family_stress',[randomized_parameters(families[i%3],s,1.25) for i,s in enumerate(final)])]:
            scores=grouped_evaluation(pool,[('initial',run/'initial_policy.ts'),('model13',target),('expert',None)],
                final,parameters,5,run/f'evaluation/{world}',teacher)
            reference=scores['initial'][1]
            for case,(score,rows) in scores.items():
                for a,b in zip(reference,rows):
                    if a['seed']!=b['seed'] or a['parameters']!=b['parameters'] or a['initial_pose']!=b['initial_pose']:
                        raise RuntimeError('Changed final start or response')
                results[f'{world}/{case}']=score
                print('[Final]',world,case,json.dumps(score),flush=True)
            pairs=[(a,b) for a,b in zip(reference,scores['model13'][1]) if a['outcome']==b['outcome']=='complete']
            old=float(np.mean([a['elapsed_s']/5 for a,b in pairs])) if pairs else None
            new=float(np.mean([b['elapsed_s']/5 for a,b in pairs])) if pairs else None
            paired[world]=dict(common_completed=len(pairs),initial_lap_s=old,model13_lap_s=new,
                reduction_percent=100*(1-new/old) if pairs else None)
    for file,value in protocol['source_sha256'].items():
        if sha(ROOT/file)!=value:raise RuntimeError('Changed training source')
    for file,value in originals.items():
        if sha(REPO/file)!=value:raise RuntimeError('Changed original model')
    result=dict(model_number=13,name=NAME,artifact=str(target.relative_to(REPO)),sha256=sha(target),
        protocol=protocol,selection=selection,results=results,paired_completed_comparison=paired,
        simulation_passed=all(v['completed']==v['episodes'] for k,v in results.items() if k.endswith('/model13')),
        deployment_ready=False,physical_vehicle_validated=False,finished_at=datetime.now().astimezone().isoformat(),
        limitations=['Known response families with fresh final starts and wider variation, not an unseen physical vehicle.',
            'Deep Model8 encoder is frozen.9 correction coefficients are optimized by evolutionary episodic search.',
            'No identified tyre saturation, motor faults, current or battery limits. High speed is extrapolation.',
            'Full-body raster checks40Hz are not a formal continuous physical collision guarantee.'])
    write(run/'sim2real/deployment.json',result);write(REPO/'reports/model13_clearance_search_20261204.json',result)


if __name__=='__main__':main()
