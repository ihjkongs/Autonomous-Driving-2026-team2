"""Development diagnosis: is the frozen neural steering recoverable at low speed?"""
from concurrent.futures import ProcessPoolExecutor,as_completed
from multiprocessing import get_context
import json
from train_clearance_rl import ROOT,load_plants,sha
from utils.response_learning import randomized_parameters
from algorithm.imitation.initial_speed_policy import export_initial_speed
from evaluate_clearance_speed_caps import initialize_worker,evaluate_episode
from search_clearance_policy import write

if __name__=='__main__':
    run=ROOT/'results/initial_speed_probe_20261205';run.mkdir(parents=True,exist_ok=True)
    source=next((ROOT/'results/imitation').glob('21_*/sim2real/driving_policy.ts'));families,_=load_plants();seed=181005;p=randomized_parameters(families[2],seed,1.25).tolist();todo=[]
    for duration in [2.,3.,4.]:
        for speed in [.7,1.,1.3]:
            name=f'duration{duration:g}_speed{speed:g}';file=run/f'candidates/{name}.ts'
            if not file.exists():export_initial_speed(source,file,duration,speed)
            todo.append((name,(str(file),sha(file),seed,p,8.,1)))
    write(run/'protocol.json',dict(source_sha256=sha(source),seed=seed,parameters=p,development_only=True,options=[name for name,j in todo]))
    with ProcessPoolExecutor(8,mp_context=get_context('spawn'),initializer=initialize_worker) as pool:
        fs={pool.submit(evaluate_episode,j):name for name,j in todo}
        for f in as_completed(fs):
            r=f.result();write(run/(fs[f]+'.json'),r);print('[Probe]',fs[f],r['outcome'],r['elapsed_s'],r['progress_laps'],flush=True)
