"""Observation-dependent steering lead/gain search around the trained Model21.

Full CNN weights remain frozen here. Structured coefficient search is not PPO
or new full-CNN training. Selection prioritizes full-lap completion and margin.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
import itertools
import json
from multiprocessing import get_context
import shutil
import numpy as np
import torch
from train_clearance_rl import ROOT,sha,load_plants,summary
from utils.response_learning import randomized_parameters
from algorithm.imitation.fast_clearance_policy import FastClearancePolicy,export_fast_clearance
from evaluate_clearance_speed_caps import initialize_worker,evaluate_episode
from search_counterexample_policy import development
from search_clearance_policy import write,atomic_copy

NAME='24_model21_neural_steering_recovery_1080_270_8mps_4frames'


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--workers',type=int,default=10);cli=parser.parse_args()
    torch.set_num_threads(1);source_dir=next((ROOT/'results/imitation').glob('21_*'));source=source_dir/'sim2real/driving_policy.ts'
    if not (source_dir/'selection.json').exists():raise ValueError('Freeze Model21 first')
    actor=FastClearancePolicy(torch.jit.load(str(source)));families,_=load_plants();run=ROOT/'results/imitation'/NAME;run.mkdir(parents=True,exist_ok=True)
    options=list(itertools.product([-.03,0.,.06,.12],[0.,.3,.8,1.5],[0.,-.03],[0.,-.04]))
    files=['search_multiscale_recovery_grid.py','algorithm/imitation/fast_clearance_policy.py']
    protocol=dict(model_number=24,started_at=datetime.now().astimezone().isoformat(),source_model21_sha256=sha(source),
        method='Structured search of observation-dependent steering lead/gain and speed coefficients on a frozen trained CNN',
        full_cnn_retrained_here=False,physical_simulator_changed=False,external_runtime_guard=False,
        options=options,development_seeds=list(range(181000,181006)),screen_seed=181005,screen_laps=1,
        final_seeds_reserved=list(range(244000,244024)),noise_final_seeds_reserved=list(range(252000,252024)),
        source_sha256={f:sha(ROOT/f) for f in files},physical_vehicle_validated=False)
    path=run/'protocol.json'
    if path.exists():
        old=json.loads(path.read_text())
        for k in ['source_model21_sha256','source_sha256']:
            if old[k]!=protocol[k]:raise ValueError('Changed search protocol')
    else:
        write(path,protocol)
        for f in files:
            d=run/'backup'/f;d.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/f,d)
    seed=181005;p=randomized_parameters(families[2],seed,1.25).tolist();paths=[];coefficients=[];jobs=[]
    for index,(gain,lead,speed,heading) in enumerate(options):
        coeff=np.zeros(10,np.float32);coeff[[0,2,3,9]]=[gain,lead,speed,heading];coefficients.append(coeff.tolist())
        with torch.no_grad():actor.coefficients.copy_(torch.from_numpy(coeff))
        file=run/f'population/candidate{index}.ts';paths.append(file)
        if not file.exists():
            metadata=export_fast_clearance(actor,file);metadata.update(base_network='Frozen full-CNN Model21',lidar_spatial_branches=[1080,270],model_number=24,full_cnn_retrained_here=False)
            module=torch.jit.load(str(file));torch.jit.save(module,str(file),_extra_files={'metadata.json':json.dumps(metadata)})
        jobs.append((str(file),sha(file),seed,p,8.,1))
    path=run/'screen.json'
    if path.exists():rows=json.loads(path.read_text())
    else:
        with ProcessPoolExecutor(cli.workers,mp_context=get_context('spawn'),initializer=initialize_worker) as pool:rows=list(pool.map(evaluate_episode,jobs))
        write(path,rows)
    passing=[i for i,r in enumerate(rows) if r['outcome']=='complete']
    print('[Screen]',len(passing),'/',len(rows),'pass',flush=True)
    if not passing:
        write(run/'attempt_status.json',dict(status='no_candidate_passed_hard_development_start',screen_trials=len(rows),physical_vehicle_validated=False));return
    order=sorted(passing,key=lambda i:(rows[i]['minimum_body_clearance_40hz_m']>=.025,-rows[i]['elapsed_s']),reverse=True)
    history=[];best=(-1,-1,-1,-1.,-1e6);selected=None
    for i in order[:6]:
        result=development(paths[i],run/f'development/candidate{i}.json',families,cli.workers);a,b=result['primary'],result['stress']
        margin=min(a['minimum_body_clearance_40hz_m'],b['minimum_body_clearance_40hz_m'])
        key=(min(a['completed'],b['completed']),a['completed']+b['completed'],int(a['mean_lap_s'] is not None and a['mean_lap_s']<=15.5),min(.04,margin),-(a['mean_lap_s'] or 1e6))
        history.append(dict(stage=i,coefficients=coefficients[i],results=result));write(run/'history.json',history)
        if key>best:best=key;selected=i;atomic_copy(paths[i],run/'sim2real/driving_policy.ts')
        print('[Development]',i,json.dumps(result),flush=True)
        if key[0]==6 and key[2]==1 and margin>=.025:break
    write(run/'selection.json',dict(model_number=24,selected_candidate=selected,coefficients=coefficients[selected],development_key=best,
        history=history,policy_sha256=sha(run/'sim2real/driving_policy.ts'),final_validation_complete=False,deployment_ready=False,
        physical_vehicle_validated=False,finished_at=datetime.now().astimezone().isoformat()))
    print('[Selected]',selected,flush=True)

if __name__=='__main__':main()
