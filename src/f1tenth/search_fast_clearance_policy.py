"""Model16: closed-loop refinement of the learned15-second Model14."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
import json
from multiprocessing import get_context
from pathlib import Path
import shutil
import time

import numpy as np
import torch

from algorithm.imitation.fast_clearance_policy import FastClearancePolicy,export_fast_clearance
from train_clearance_rl import ROOT,REPO,load_plants,summary,sha
from search_clearance_policy import write,rng_state,restore_rng,atomic_copy
from evaluate_clearance_speed_caps import initialize_worker,evaluate_episode
from utils.response_learning import randomized_parameters

NAME='16_cem_refined_model14_qualifying_8mps_270pts_4frames'
LOW=np.array([-.12,-.025,-.2,-.08,-.20,-.25,-.06,-.12,-.4,-.2])
HIGH=np.array([.15,.025,1.,.06,.08,0.,.06,.12,.4,.2])
MIN_STD=np.array([.01,.002,.04,.008,.015,.015,.006,.01,.025,.015])


def evaluate(pool,cases,seeds,parameters,laps,directory):
    output={};todo=[]
    for name,file in cases:
        path=directory/f'{name}.json';digest=sha(file)
        if path.exists():
            saved=json.loads(path.read_text())
            if (saved['policy_sha256']==digest and len(saved['episodes'])==len(seeds) and
                all(r['seed']==s and r['parameters']==list(p) and r['required_laps']==laps
                    for r,s,p in zip(saved['episodes'],seeds,parameters))):
                output[name]=(saved['summary'],saved['episodes']);continue
        todo.append((name,file,path,digest))
    jobs=[(str(file),digest,s,list(p),8.,laps) for name,file,path,digest in todo for s,p in zip(seeds,parameters)]
    rows=list(pool.map(evaluate_episode,jobs))
    for i,(name,file,path,digest) in enumerate(todo):
        episodes=rows[i*len(seeds):(i+1)*len(seeds)];score=summary(episodes)
        write(path,dict(summary=score,episodes=episodes,policy_sha256=digest));output[name]=(score,episodes)
    return output


def dev_key(rows):
    a=summary(rows[:6]);b=summary(rows[6:])
    return (min(a['completed'],b['completed']),a['completed']+b['completed'],-(a['mean_lap_s'] or 1e6))


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--workers',type=int,default=8)
    parser.add_argument('--generations',type=int,default=20);parser.add_argument('--population',type=int,default=24)
    parser.add_argument('--resume',action='store_true');cli=parser.parse_args()
    run=ROOT/'results/imitation'/NAME;run.mkdir(parents=True,exist_ok=cli.resume)
    source=next((ROOT/'results/imitation').glob('14_*/sim2real/driving_policy.ts'))
    torch.set_num_threads(1);torch.manual_seed(16005);rng=np.random.RandomState(16005)
    actor=FastClearancePolicy(torch.jit.load(str(source)));families,names=load_plants()
    files=['search_fast_clearance_policy.py','algorithm/imitation/fast_clearance_policy.py']
    protocol=dict(model_number=16,started_at=datetime.now().astimezone().isoformat(),source_policy=str(source.relative_to(REPO)),
        source_policy_sha256=sha(source),method='CEM optimization of10 observation-dependent refinement coefficients; Model14 CNN frozen',
        generations=cli.generations,population=cli.population,training_seed_schedule='830000+3*generation+family',
        development_seeds=list(range(76000,76006)),development_laps=10,final_seeds_reserved=list(range(156000,156024)),
        response_families=names,actor_inputs='LiDAR and internal previous commands/base outputs only',
        privileged_runtime_inputs=False,source_sha256={f:sha(ROOT/f) for f in files},physical_vehicle_validated=False)
    path=run/'protocol.json'
    if cli.resume:
        old=json.loads(path.read_text())
        for key in ['source_policy_sha256','source_sha256','generations','population']:
            if old[key]!=protocol[key]:raise ValueError('Changed resume protocol')
        protocol=old
    else:
        write(path,protocol)
        for f in files:
            dest=run/'backup'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/f,dest)
    target=run/'sim2real/driving_policy.ts'
    if not cli.resume:export_fast_clearance(actor,target);atomic_copy(target,run/'initial_policy.ts')
    dev=list(range(76000,76006))*2
    dev_p=[families[0]]*6+[randomized_parameters(families[i%3],s,1.25).tolist() for i,s in enumerate(range(76000,76006))]
    mean=np.zeros(10);std=np.array([.05,.008,.25,.03,.07,.06,.025,.04,.12,.07]);best_params=np.zeros(10)
    first=1;history=[];selected=0;start=time.monotonic()
    with ProcessPoolExecutor(cli.workers,mp_context=get_context('spawn'),initializer=initialize_worker) as pool:
        initial=evaluate(pool,[('initial',run/'initial_policy.ts')],dev,dev_p,10,run/'development/initial')['initial']
        best_key=dev_key(initial[1]);print('[Initial]',json.dumps(initial[0]),'key',best_key,flush=True)
        if cli.resume and (run/'checkpoint.json').exists():
            saved=json.loads((run/'checkpoint.json').read_text());mean=np.array(saved['mean']);std=np.array(saved['std'])
            best_params=np.array(saved['best_parameters']);best_key=tuple(saved['best_key']);history=saved['history']
            first=saved['generation']+1;selected=saved['selected'];restore_rng(rng,saved['rng_state'])
            if sha(target)!=saved['policy_sha256']:atomic_copy(run/saved['snapshot'],target)
        for generation in range(first,cli.generations+1):
            coefficients=np.clip(rng.normal(mean,std,(cli.population,10)),LOW,HIGH)
            coefficients[0]=best_params;coefficients[1]=np.clip(mean,LOW,HIGH);cases=[]
            for i,values in enumerate(coefficients):
                with torch.no_grad():actor.coefficients.copy_(torch.from_numpy(values).float())
                file=run/f'population/generation{generation}/candidate{i}.ts';export_fast_clearance(actor,file);cases.append((str(i),file))
            seeds=[830000+3*generation+i for i in range(3)]
            parameters=[randomized_parameters(families[i],s,1.).tolist() for i,s in enumerate(seeds)]
            results=evaluate(pool,cases,seeds,parameters,1,run/f'search/generation{generation}')
            def rank(i):
                score=results[str(i)][0]
                return (score['completed'],score['mean_progress_laps'] if score['completed']<3 else 1.,
                        -(score['mean_lap_s'] or 1e6),score['minimum_body_clearance_40hz_m'])
            order=sorted(range(cli.population),key=rank,reverse=True);elite=coefficients[order[:6]]
            mean=.4*mean+.6*elite.mean(0);std=np.maximum(MIN_STD,.3*std+.7*elite.std(0))
            winner=order[0];record=dict(generation=generation,training_best=results[str(winner)][0],
                coefficients=coefficients[winner].tolist(),elapsed_s=time.monotonic()-start)
            if generation%4==0 or generation==cli.generations:
                score,rows=evaluate(pool,[('winner',cases[winner][1])],dev,dev_p,10,run/f'development/generation{generation}')['winner']
                key=dev_key(rows);record.update(development=score,development_key=key)
                if key>best_key:
                    best_key=key;best_params=coefficients[winner].copy();selected=generation;atomic_copy(cases[winner][1],target)
                record['selected_generation']=selected
            history.append(record);snapshot=run/f'checkpoints/generation{generation}.ts';atomic_copy(target,snapshot)
            write(run/'checkpoint.json',dict(generation=generation,mean=mean.tolist(),std=std.tolist(),
                best_parameters=best_params.tolist(),best_key=best_key,history=history,selected=selected,
                rng_state=rng_state(rng),policy_sha256=sha(target),snapshot=str(snapshot.relative_to(run))))
            write(run/'history.json',history);print('[Search]',json.dumps(record),flush=True)
    result=dict(model_number=16,selected_generation=selected,coefficients=best_params.tolist(),development_key=best_key,
        policy_sha256=sha(target),final_validation_complete=False,deployment_ready=False,physical_vehicle_validated=False,
        finished_at=datetime.now().astimezone().isoformat())
    write(run/'selection.json',result);print('[Selected]',json.dumps(result),flush=True)


if __name__=='__main__':main()
