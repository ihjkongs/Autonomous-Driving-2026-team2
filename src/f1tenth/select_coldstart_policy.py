"""Test a reset ramp on the frozen Model19; fresh validation remains separate."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from datetime import datetime
import json
from multiprocessing import get_context
import shutil
import torch

from train_clearance_rl import ROOT,sha,load_plants,summary
from utils.response_learning import randomized_parameters
from algorithm.imitation.coldstart_policy import export_coldstart
from evaluate_clearance_speed_caps import initialize_worker,evaluate_episode
from search_counterexample_policy import development
from search_clearance_policy import write,atomic_copy

NAME='22_cem_model17_counterexample_coldstart_1080_270_8mps_4frames'


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--workers',type=int,default=8);cli=parser.parse_args()
    torch.set_num_threads(1);source_dir=next((ROOT/'results/imitation').glob('19_*'));source=source_dir/'sim2real/driving_policy.ts'
    if not (source_dir/'selection.json').exists():raise ValueError('Freeze Model19 first')
    families,_=load_plants();run=ROOT/'results/imitation'/NAME;run.mkdir(parents=True,exist_ok=True)
    options=[(0.,3.)]+[(duration,acc) for duration in [.75,1.5,2.5] for acc in [1.,1.5,2.]]
    files=['select_coldstart_policy.py','algorithm/imitation/coldstart_policy.py']
    protocol=dict(model_number=22,source_model19_sha256=sha(source),started_at=datetime.now().astimezone().isoformat(),
        source_sha256={f:sha(ROOT/f) for f in files},options=options,
        method='Development selection of an explicit reset ramp on a frozen neural/CEM policy',
        neural_weights_retrained_here=False,physical_simulator_changed=False,
        development_seeds=list(range(181000,181006)),final_seeds_reserved=list(range(224000,224024)),
        noise_final_seeds_reserved=list(range(232000,232024)),external_runtime_guard=False,physical_vehicle_validated=False)
    path=run/'protocol.json'
    if path.exists():
        old=json.loads(path.read_text())
        if old['source_model19_sha256']!=sha(source) or old['source_sha256']!=protocol['source_sha256']:raise ValueError('Changed search')
    else:
        write(path,protocol)
        for f in files:
            dest=run/'backup'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/f,dest)
    jobs=[];paths=[];seed=181005;p=randomized_parameters(families[2],seed,1.25).tolist()
    for i,(duration,acc) in enumerate(options):
        file=run/f'candidates/candidate{i}.ts';paths.append(file)
        if not file.exists():export_coldstart(source,file,duration,acc)
        jobs.append((str(file),sha(file),seed,p,8.,3))
    screen=run/'screen.json'
    if screen.exists():rows=json.loads(screen.read_text())
    else:
        with ProcessPoolExecutor(cli.workers,mp_context=get_context('spawn'),initializer=initialize_worker) as pool:rows=list(pool.map(evaluate_episode,jobs))
        write(screen,rows)
    order=sorted(range(len(rows)),key=lambda i:(rows[i]['outcome']=='complete',rows[i]['progress_laps'] if rows[i]['outcome']!='complete' else -rows[i]['elapsed_s']),reverse=True)
    history=[];best=(-1,-1,-1e6);selected=None
    for i in order[:4]:
        result=development(paths[i],run/f'development/candidate{i}.json',families,cli.workers)
        a,b=result['primary'],result['stress'];key=(min(a['completed'],b['completed']),a['completed']+b['completed'],-(a['mean_lap_s'] or 1e6))
        history.append(dict(candidate=i,duration_s=options[i][0],acceleration_mps2=options[i][1],results=result));write(run/'history.json',history)
        if key>best:best=key;selected=i;atomic_copy(paths[i],run/'sim2real/driving_policy.ts')
        print('[Development]',i,json.dumps(result),flush=True)
        if key[0]==6 and -key[2]<=15.5:break
    write(run/'selection.json',dict(model_number=22,selected_candidate=selected,selected_options=options[selected],
        development_key=best,policy_sha256=sha(run/'sim2real/driving_policy.ts'),history=history,
        final_validation_complete=False,deployment_ready=False,physical_vehicle_validated=False,
        finished_at=datetime.now().astimezone().isoformat()))
    print('[Selected]',selected,flush=True)


if __name__=='__main__':main()
