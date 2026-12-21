"""Development search for a fast teacher on the unchanged identified-response sim."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from multiprocessing import get_context
import json
from pathlib import Path

import numpy as np
import torch

from train_clearance_rl import ROOT,MAP,load_plants,summary
from search_clearance_policy import write
from utils.body_clearance import RasterBodyClearance
from utils.clearance_rl import ClearanceEnvironment
from utils.response_learning import ResponseTeacher,randomized_parameters
from utils.racing_line import geometry
from utils.speed_profile import speed_profile


def job(item):
    options,seed,p,laps=item;torch.set_num_threads(1)
    env=ClearanceEnvironment(RasterBodyClearance(MAP),max_steps=24000)
    try:
        env.reset(seed,p,laps)
        teacher=ResponseTeacher(env.native.track,p,env.args,options)
        for i in range(env.max_steps):
            command=teacher.command(env.raw,env.car.state)
            _,_,done,row=env.step(command)
            if done:return row
    finally:env.close()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--workers',type=int,default=8)
    cli=parser.parse_args();run=ROOT/'results/trajectory_teacher_20261205';run.mkdir(parents=True,exist_ok=True)
    frozen=json.loads((ROOT/'results/response_speed_routes_20261204/frozen_teacher.json').read_text())['teacher']
    points=np.load(ROOT/frozen['raceline_directory']/'Qualifying_20261201.npz')['points']
    candidates={}
    for lateral in [6.,7.,8.]:
        directory=run/f'routes/lat{lateral:g}';directory.mkdir(parents=True,exist_ok=True)
        work=dict(speed_cap=8.,vgain=1.,min_speed=1.,lateral_acceleration=lateral,
            planning_acceleration=3.,braking_deceleration=3.,curvature_window=.75)
        _,curvature=geometry(points)
        _,speed,kappa=speed_profile(points,np.minimum(8.,np.sqrt(lateral/np.maximum(abs(curvature),1e-6))),work)
        np.savez_compressed(directory/'Qualifying_20261201.npz',points=points,speed=speed,curvature=kappa)
        for lookahead in [.6,.8]:
            for mpc in [False,True]:
                name=f'lat{lateral:g}_look{lookahead:g}_mpc{int(mpc)}'
                candidates[name]=dict(frozen,lateral_acceleration=lateral,tlad=lookahead,
                    raceline_directory=str(directory.relative_to(ROOT)),mpc=mpc)
    families,_=load_plants();seeds=list(range(71000,71006))
    parameters=[randomized_parameters(families[i%3],s,.6).tolist() for i,s in enumerate(seeds)]
    write(run/'protocol.json',dict(candidates=candidates,seeds=seeds,parameters=parameters,
        screen_laps=2,development_laps=10,plant_unchanged=True,teacher_has_privileged_state=True))
    tasks=[];results={}
    with ProcessPoolExecutor(cli.workers,mp_context=get_context('spawn')) as pool:
        pending={}
        for name,options in candidates.items():
            for seed,p in zip(seeds,parameters):
                path=run/f'screen/{name}/{seed}.json'
                if not path.exists():pending[pool.submit(job,(options,seed,p,2))]=(name,path)
        for future in as_completed(pending):
            name,path=pending[future];row=future.result();write(path,row)
            print('[Screen]',name,row['seed'],row['outcome'],round(row['progress_laps'],3),flush=True)
        for name in candidates:
            rows=[json.loads((run/f'screen/{name}/{s}.json').read_text()) for s in seeds]
            results[name]=summary(rows)
        write(run/'screen_summary.json',results)
        # Keep speed and completed-trial counts explicit; never hide failing starts.
        order=sorted(candidates,key=lambda n:(results[n]['completed'],-(results[n]['mean_lap_s'] or 1e6)),reverse=True)
        for name in order:print('[Rank]',name,json.dumps(results[name]),flush=True)
        top=order[:3];pending={};dev_seeds=list(range(72000,72006))
        for name in top:
            for i,seed in enumerate(dev_seeds):
                p=randomized_parameters(families[i%3],seed,1.25).tolist()
                path=run/f'development/{name}/{seed}.json'
                if not path.exists():pending[pool.submit(job,(candidates[name],seed,p,10))]=(name,path)
        for future in as_completed(pending):
            name,path=pending[future];row=future.result();write(path,row)
            print('[Development]',name,row['seed'],row['outcome'],round(row['progress_laps'],3),flush=True)
        development={name:summary([json.loads((run/f'development/{name}/{s}.json').read_text()) for s in dev_seeds]) for name in top}
        write(run/'development_summary.json',development)
        for name,score in development.items():print('[TenLaps]',name,json.dumps(score),flush=True)


if __name__=='__main__':main()
