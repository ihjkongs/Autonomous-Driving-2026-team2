"""Evaluate new route geometry on the unchanged measured response hypotheses."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from multiprocessing import get_context
import json

from probe_trajectory_teacher import job
from train_clearance_rl import ROOT,load_plants,summary
from utils.response_learning import randomized_parameters
from search_clearance_policy import write


if __name__=='__main__':
    run=ROOT/'results/robust_teacher_20261205';run.mkdir(parents=True,exist_ok=True)
    frozen=json.loads((ROOT/'results/response_speed_routes_20261204/frozen_teacher.json').read_text())['teacher']
    candidates={}
    for path in sorted((ROOT/'results/differentiable_racelines_v2_20261205').glob('*/Qualifying_20261201.npz')):
        for look in [.6,.8]:
            for lateral in [7.,8.]:
                name=f'{path.parent.name}_lat{lateral:g}_look{look:g}'
                # Recompute speed envelope to avoid a hidden baked-in ceiling.
                import numpy as np
                from utils.racing_line import geometry
                from utils.speed_profile import speed_profile
                points=np.load(path)['points'];directory=run/f'routes/{name}';directory.mkdir(parents=True,exist_ok=True)
                work=dict(speed_cap=8.,min_speed=1.,vgain=1.,lateral_acceleration=lateral,
                    planning_acceleration=3.,braking_deceleration=3.,curvature_window=.75)
                _,k=geometry(points);_,speed,kappa=speed_profile(points,np.minimum(8.,np.sqrt(lateral/np.maximum(abs(k),1e-6))),work)
                np.savez_compressed(directory/'Qualifying_20261201.npz',points=points,speed=speed,curvature=kappa)
                candidates[name]=dict(frozen,tlad=look,lateral_acceleration=lateral,
                    raceline_directory=str(directory.relative_to(ROOT)))
    families,_=load_plants();seeds=list(range(73000,73006))
    parameters=[randomized_parameters(families[i%3],seed,1.25).tolist() for i,seed in enumerate(seeds)]
    write(run/'protocol.json',dict(candidates=candidates,seeds=seeds,parameters=parameters,
        plant_unchanged=True,screen_laps=2,development_laps=10,development_seeds=list(range(73500,73512))))
    with ProcessPoolExecutor(6,mp_context=get_context('spawn')) as pool:
        futures={}
        for name,teacher in candidates.items():
            for seed,p in zip(seeds,parameters):
                path=run/f'screen/{name}/{seed}.json'
                if not path.exists():futures[pool.submit(job,(teacher,seed,p,2))]=(name,path)
        for future in as_completed(futures):
            name,path=futures[future];row=future.result();write(path,row)
            print('[Screen]',name,row['seed'],row['outcome'],round(row['progress_laps'],3),flush=True)
        scores={name:summary([json.loads((run/f'screen/{name}/{s}.json').read_text()) for s in seeds]) for name in candidates}
        write(run/'screen_summary.json',scores)
        order=sorted(candidates,key=lambda name:(scores[name]['completed'],-(scores[name]['mean_lap_s'] or 1e6)),reverse=True)
        for name in order:print('[Rank]',name,json.dumps(scores[name]),flush=True)
        selected=order[:3];dev_seeds=list(range(73500,73512));futures={}
        for name in selected:
            for i,seed in enumerate(dev_seeds):
                p=randomized_parameters(families[i%3],seed,1.25).tolist()
                path=run/f'development/{name}/{seed}.json'
                if not path.exists():futures[pool.submit(job,(candidates[name],seed,p,10))]=(name,path)
        for future in as_completed(futures):
            name,path=futures[future];row=future.result();write(path,row)
            print('[Development]',name,row['seed'],row['outcome'],round(row['progress_laps'],3),flush=True)
        scores={name:summary([json.loads((run/f'development/{name}/{s}.json').read_text()) for s in dev_seeds]) for name in selected}
        write(run/'development_summary.json',scores)
        chosen=max(selected,key=lambda name:(scores[name]['completed'],-(scores[name]['mean_lap_s'] or 1e6)))
        write(run/'frozen_teacher.json',dict(teacher=candidates[chosen],selected=chosen,
            development=scores[chosen],passes_all_development=scores[chosen]['completed']==len(dev_seeds),
            final_blind_validation_complete=False,physical_vehicle_validated=False))
        for name in selected:print('[TenLaps]',name,json.dumps(scores[name]),flush=True)
