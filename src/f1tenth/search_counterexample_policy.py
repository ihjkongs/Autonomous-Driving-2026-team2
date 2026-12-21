"""Model19: CEM on exact failure continuations, followed by full fresh-start tests.

Old Model17 final failures are now explicitly TRAINING data. The new final
benchmark must use different seeds and never starts from these local snapshots.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
import json
from multiprocessing import get_context
from pathlib import Path
import pickle
import shutil
import time

import numpy as np
import torch

from train_clearance_rl import ROOT,REPO,MAP,sha,summary,StandalonePolicy,load_plants
from utils.body_clearance import RasterBodyClearance
from utils.clearance_rl import ClearanceEnvironment
from utils.response_counterexamples import continue_episode,restore_runner
from utils.response_learning import randomized_parameters
from algorithm.imitation.fast_clearance_policy import FastClearancePolicy,export_fast_clearance
from search_clearance_policy import write,rng_state,restore_rng,atomic_copy
from evaluate_clearance_speed_caps import initialize_worker,evaluate_episode

NAME='19_cem_counterexample_model17_multiscale_1080_270_8mps_4frames'
LOW=np.array([-.08,-.02,-.2,-.05,-.10,-.12,-.06,-.10,-.3,-.2])
HIGH=np.array([.08,.02,.6,.02,.03,0.,.06,.10,.3,.2])
SCALE=np.array([.025,.005,.12,.015,.03,.03,.02,.03,.08,.05])
ENV=None
SNAPSHOTS=[]


def initialize_local():
    global ENV,SNAPSHOTS
    torch.set_num_threads(1);ENV=ClearanceEnvironment(RasterBodyClearance(MAP),max_steps=24000)
    directory=ROOT/'results/response_counterexamples_model17_20261205'
    manifest=json.loads((directory/'manifest.json').read_text())
    for row in manifest['cases']:
        file=REPO/row['path']
        if sha(file)!=row['snapshot_sha256']:raise ValueError('Changed continuation snapshot')
        with file.open('rb') as stream:SNAPSHOTS.append(pickle.load(stream))


def local_job(file):
    runner=StandalonePolicy(file);rows=[]
    for data in SNAPSHOTS:
        restore_runner(file,data,refinement=True,runner=runner)
        row=continue_episode(ENV,runner,data,160,data['cap'])
        row['survived']=bool(row['survived'] and row['progress_m']>=2.)
        row['case']=data['name'];row.pop('states');row.pop('commands');rows.append(row)
    return dict(local_cases=len(rows),survived=sum(r['survived'] for r in rows),
        mean_progress_m=float(np.mean([r['progress_m'] for r in rows])),
        mean_capped_clearance_m=float(np.mean([min(.06,r['minimum_body_clearance_m']) for r in rows])),
        minimum_body_clearance_m=min(r['minimum_body_clearance_m'] for r in rows),cases=rows)


def export(actor,path):
    metadata=export_fast_clearance(actor,path)
    metadata.update(base_network='Model17, frozen, multiscale1080/270',
        lidar_spatial_branches=[1080,270],
        optimization='CEM on parity-checked local counterexamples; full fresh-start development and final tests separate')
    module=torch.jit.load(str(path));torch.jit.save(module,str(path),_extra_files={'metadata.json':json.dumps(metadata)})


def development(file,path,families,workers):
    if path.exists():
        saved=json.loads(path.read_text())
        if saved['policy_sha256']!=sha(file):raise ValueError('Changed development candidate')
        return saved['results']
    seeds=list(range(181000,181006));jobs=[]
    for world in ['primary','stress']:
        for i,seed in enumerate(seeds):
            p=families[0] if world=='primary' else randomized_parameters(families[i%3],seed,1.25).tolist()
            jobs.append((str(file),sha(file),seed,list(p),8.,10))
    with ProcessPoolExecutor(workers,mp_context=get_context('spawn'),initializer=initialize_worker) as pool:
        rows=list(pool.map(evaluate_episode,jobs))
    results=dict(primary=summary(rows[:6]),stress=summary(rows[6:]))
    write(path,dict(policy_sha256=sha(file),results=results,episodes=rows));return results


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--workers',type=int,default=8)
    parser.add_argument('--generations',type=int,default=20);parser.add_argument('--population',type=int,default=32)
    parser.add_argument('--resume',action='store_true');cli=parser.parse_args()
    capture=ROOT/'results/response_counterexamples_model17_20261205/manifest.json'
    while not capture.exists() or len(json.loads(capture.read_text())['cases'])<12:time.sleep(2)
    run=ROOT/'results/imitation'/NAME;run.mkdir(parents=True,exist_ok=cli.resume)
    source=next((ROOT/'results/imitation').glob('17_*/sim2real/driving_policy.ts'))
    torch.set_num_threads(1);torch.manual_seed(19005);rng=np.random.RandomState(19005)
    actor=FastClearancePolicy(torch.jit.load(str(source)));families,_=load_plants()
    files=['search_counterexample_policy.py','utils/response_counterexamples.py','algorithm/imitation/fast_clearance_policy.py']
    protocol=dict(model_number=19,started_at=datetime.now().astimezone().isoformat(),source_model17_sha256=sha(source),
        method='CEM refinement of10 observation-dependent coefficients on exact local continuations',
        base_cnn_retrained=False,local_training_horizon_s=4.,local_training_snapshots_sha256=sha(capture),
        old_model17_final_seeds_now_training_exposed=True,development_seeds=list(range(181000,181006)),
        development_laps=10,new_final_seeds_reserved=list(range(184000,184024)),
        generations=cli.generations,population=cli.population,
        source_sha256={f:sha(ROOT/f) for f in files},physical_vehicle_validated=False,
        local_snapshot_success_is_not_full_lap_success=True)
    pfile=run/'protocol.json'
    if cli.resume:
        saved=json.loads(pfile.read_text())
        for k in ['source_model17_sha256','source_sha256','local_training_snapshots_sha256','generations','population']:
            if saved[k]!=protocol[k]:raise ValueError('Changed resume protocol')
        protocol=saved
    else:
        write(pfile,protocol)
        for f in files:
            dest=run/'backup'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/f,dest)
    target=run/'sim2real/driving_policy.ts'
    if not cli.resume:export(actor,target);atomic_copy(target,run/'initial_policy.ts')
    mean=np.zeros(10);mean[3]=-.01;mean[5]=-.02;std=SCALE.copy();history=[];first=1
    best_key=(-1,-1,-1,-1e6);best_parameters=np.zeros(10);selected=0
    if cli.resume and (run/'checkpoint.json').exists():
        s=json.loads((run/'checkpoint.json').read_text());mean=np.array(s['mean']);std=np.array(s['std'])
        best_key=tuple(s['best_key']);best_parameters=np.array(s['best_parameters']);selected=s['selected'];history=s['history']
        first=s['generation']+1;restore_rng(rng,s['rng_state']);atomic_copy(run/s['snapshot'],target)
    start=time.monotonic()
    for generation in range(first,cli.generations+1):
        coefficients=np.clip(rng.normal(mean,std,(cli.population,10)),LOW,HIGH)
        coefficients[0]=best_parameters;coefficients[1]=np.clip(mean,LOW,HIGH);paths=[]
        for index,p in enumerate(coefficients):
            with torch.no_grad():actor.coefficients.copy_(torch.from_numpy(p).float())
            file=run/f'population/generation{generation}/candidate{index}.ts';export(actor,file);paths.append(file)
        cached=run/f'search/generation{generation}.json'
        if cached.exists():scores=json.loads(cached.read_text())
        else:
            with ProcessPoolExecutor(cli.workers,mp_context=get_context('spawn'),initializer=initialize_local) as pool:
                scores=list(pool.map(local_job,map(str,paths)))
            write(cached,scores)
        def rank(i):
            s=scores[i];penalty=.0005*np.square(coefficients[i]/SCALE).sum()
            return (s['survived'],s['mean_progress_m'] if s['survived']<s['local_cases'] else 0.,
                    s['mean_capped_clearance_m']-penalty,s['mean_progress_m'])
        order=sorted(range(cli.population),key=rank,reverse=True);elite=coefficients[order[:8]]
        mean=.4*mean+.6*elite.mean(0);std=np.maximum(SCALE*.18,.3*std+.7*elite.std(0))
        winner=order[0];score=scores[winner]
        record=dict(generation=generation,local_training={k:v for k,v in score.items() if k!='cases'},
            coefficients=coefficients[winner].tolist(),elapsed_s=time.monotonic()-start)
        if generation%4==0 or generation==cli.generations:
            results=development(paths[winner],run/f'development/generation{generation}.json',families,cli.workers)
            a,b=results['primary'],results['stress']
            key=(int(score['survived']==score['local_cases']),min(a['completed'],b['completed']),
                 a['completed']+b['completed'],-(a['mean_lap_s'] or 1e6))
            record['development']=results;record['selection_key']=key
            if key>best_key:
                best_key=key;best_parameters=coefficients[winner].copy();selected=generation;atomic_copy(paths[winner],target)
        history.append(record);snapshot=run/f'checkpoints/generation{generation}.ts';atomic_copy(target,snapshot)
        write(run/'checkpoint.json',dict(generation=generation,mean=mean.tolist(),std=std.tolist(),best_key=best_key,
            best_parameters=best_parameters.tolist(),selected=selected,history=history,rng_state=rng_state(rng),
            snapshot=str(snapshot.relative_to(run)),policy_sha256=sha(target)))
        write(run/'history.json',history);print('[Search]',json.dumps(record),flush=True)
        if generation%4==0 and best_key[0]==1 and best_key[1]==6 and -best_key[3]<=15.5:break
    result=dict(model_number=19,selected_generation=selected,coefficients=best_parameters.tolist(),development_key=best_key,
        policy_sha256=sha(target),final_validation_complete=False,deployment_ready=False,physical_vehicle_validated=False,
        finished_at=datetime.now().astimezone().isoformat())
    write(run/'selection.json',result);print('[Selected]',json.dumps(result),flush=True)


if __name__=='__main__':main()
