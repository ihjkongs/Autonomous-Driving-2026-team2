"""Re-optimize geometry for the lower steering authority in measured hypotheses."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from multiprocessing import get_context
import json
import numpy as np

from train_clearance_rl import ROOT,MAP
from search_clearance_policy import write
from utils.racing_line import optimize


def job(item):
    steer,margin=item
    work=dict(speed_cap=8.,min_speed=1.,vgain=1.,lateral_acceleration=8.,
        planning_acceleration=3.,braking_deceleration=3.,curvature_window=.75)
    vehicle=dict(width=.29,length=.57,length_f=.17,length_r=.18,max_steer=steer)
    try:
        data,report=optimize(MAP.parent,'Qualifying_20261201',work,vehicle,
                            margin=margin,sample_step=.25,iterations=120)
        return steer,margin,data,report
    except ValueError as error:return steer,margin,None,dict(error=str(error))


if __name__=='__main__':
    run=ROOT/'results/robust_racelines_20261205';run.mkdir(parents=True,exist_ok=True)
    candidates=[(s,m) for s in [.32,.35,.38] for m in [.12,.18]]
    pending=[x for x in candidates if not (run/f'steer{x[0]:g}_margin{x[1]:g}/optimization.json').exists()]
    with ProcessPoolExecutor(3,mp_context=get_context('spawn')) as pool:
        futures=[pool.submit(job,item) for item in pending]
        for future in as_completed(futures):
            steer,margin,data,report=future.result()
            directory=run/f'steer{steer:g}_margin{margin:g}';directory.mkdir(parents=True,exist_ok=True)
            if data is not None:np.savez_compressed(directory/'Qualifying_20261201.npz',**data)
            write(directory/'optimization.json',dict(assumed_physical_steer_rad=steer,
                requested_margin_m=margin,plant_unchanged=True,**report))
            print('[Route]',steer,margin,json.dumps(report),flush=True)
