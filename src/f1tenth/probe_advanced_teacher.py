"""Development-only test of lateral-choice predictive experts, unchanged plant."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from multiprocessing import get_context
import json
import torch

from train_clearance_rl import ROOT,MAP,load_plants,summary
from utils.robust_predictive_teacher import RobustPredictiveTeacher
from utils.response_learning import randomized_parameters
from utils.clearance_rl import ClearanceEnvironment
from utils.body_clearance import RasterBodyClearance
from search_clearance_policy import write


def job(item):
    options,seed,p,laps=item;torch.set_num_threads(1)
    env=ClearanceEnvironment(RasterBodyClearance(MAP),max_steps=24000)
    try:
        env.reset(seed,p,laps);teacher=RobustPredictiveTeacher(env.native.track,p,env.args,options)
        for i in range(env.max_steps):
            _,_,done,row=env.step(teacher.command(env.raw,env.car.state))
            if done:return row
    finally:env.close()


if __name__=='__main__':
    run=ROOT/'results/advanced_teacher_20261205';run.mkdir(parents=True,exist_ok=True)
    frozen=json.loads((ROOT/'results/trajectory_teacher_20261205/model14_teacher.json').read_text())['teacher']
    candidates={}
    for route,path in [('original',ROOT/frozen['raceline_directory']),
                       ('smooth',ROOT/'results/robust_teacher_20261205/routes/k1.15_lat8_look0.8')]:
        for width,horizon in [(.15,40),(.25,40),(.2,60)]:
            name=f'{route}_offset{width:g}_steps{horizon}'
            candidates[name]=dict(frozen,offset_width=width,prediction_steps=horizon,
                                  raceline_directory=str(path.relative_to(ROOT)))
    families,_=load_plants();seeds=list(range(77000,77003))
    parameters=[randomized_parameters(families[i%3],s,1.25).tolist() for i,s in enumerate(seeds)]
    write(run/'protocol.json',dict(candidates=candidates,seeds=seeds,parameters=parameters,screen_laps=1,
        development_seeds=list(range(77500,77506)),development_laps=10,teacher_privileged=True,plant_unchanged=True))
    with ProcessPoolExecutor(6,mp_context=get_context('spawn')) as pool:
        futures={}
        for name,options in candidates.items():
            for seed,p in zip(seeds,parameters):
                path=run/f'screen/{name}/{seed}.json'
                if not path.exists():futures[pool.submit(job,(options,seed,p,1))]=(name,path)
        for future in as_completed(futures):
            name,path=futures[future];row=future.result();write(path,row)
            print('[Screen]',name,row['seed'],row['outcome'],round(row['progress_laps'],3),flush=True)
        scores={name:summary([json.loads((run/f'screen/{name}/{s}.json').read_text()) for s in seeds]) for name in candidates}
        write(run/'screen_summary.json',scores)
        order=sorted(candidates,key=lambda n:(scores[n]['completed'],-(scores[n]['mean_lap_s'] or 1e6)),reverse=True)
        for name in order:print('[Rank]',name,json.dumps(scores[name]),flush=True)
        selected=order[:2];seeds=list(range(77500,77506));futures={}
        for name in selected:
            for i,seed in enumerate(seeds):
                p=randomized_parameters(families[i%3],seed,1.25).tolist();path=run/f'development/{name}/{seed}.json'
                if not path.exists():futures[pool.submit(job,(candidates[name],seed,p,10))]=(name,path)
        for future in as_completed(futures):
            name,path=futures[future];row=future.result();write(path,row)
            print('[Development]',name,row['seed'],row['outcome'],round(row['progress_laps'],3),flush=True)
        results={name:summary([json.loads((run/f'development/{name}/{s}.json').read_text()) for s in seeds]) for name in selected}
        write(run/'development_summary.json',results)
        chosen=max(selected,key=lambda n:(results[n]['completed'],-(results[n]['mean_lap_s'] or 1e6)))
        write(run/'frozen_teacher.json',dict(teacher=candidates[chosen],selected=chosen,development=results[chosen],
            passes_all_development=results[chosen]['completed']==len(seeds),teacher_privileged=True,
            physical_vehicle_validated=False))
        for name in selected:print('[TenLaps]',name,json.dumps(results[name]),flush=True)
