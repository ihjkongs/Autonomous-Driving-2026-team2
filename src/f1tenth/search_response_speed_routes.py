"""Follow-up: recompute baked racing-line speeds before varying the planner.

The first search deliberately kept the published route file unchanged. Its
lat4 envelope remains an upper bound even when a planner requests lat6.
This search preserves that geometry and recomputes each speed envelope.
"""
import argparse
from datetime import datetime
import hashlib
import json
import shutil

import numpy as np

from train_response_policy import ROOT,REPO,jobs_run
from utils.response_learning import randomized_parameters
from utils.response_rollouts import make_job
from utils.racing_line import geometry
from utils.speed_profile import speed_profile
from search_response_speed import write


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--workers',type=int,default=4)
    cli=parser.parse_args()
    run=ROOT/'results/response_speed_routes_20261204';run.mkdir(exist_ok=False)
    plant=REPO/'reports/model9_response_identification_20261204.json'
    base=json.loads(plant.read_text())['parameters']
    source=ROOT/'map_datasets/qualifying_20261201/racelines/base/Qualifying_20261201.npz'
    points=np.load(source)['points']
    baseline=dict(tlad=.8,lateral_acceleration=4.,horizon_scale=1.,steering_slew=3.5,mpc=True)
    candidates={}
    for name,lat,plan_acc,plan_dec,cmd_acc,cmd_dec in [
        ('race_lat6',6.,2.,2.,2.,3.),
        ('race_lat6_plan3',6.,3.,3.,2.,3.),
        ('race_lat6_rates3',6.,3.,3.,3.,4.),
        ('race_lat5p3_rates3',5.3,3.,3.,3.,4.)]:
        directory=run/'routes'/name;directory.mkdir(parents=True)
        work=dict(speed_cap=8.,vgain=1.,min_speed=1.,lateral_acceleration=lat,
            planning_acceleration=plan_acc,braking_deceleration=plan_dec,curvature_window=.75)
        _,curvature=geometry(points)
        _,speed,kappa=speed_profile(points,np.minimum(8.,np.sqrt(lat/np.maximum(abs(curvature),1e-6))),work)
        np.savez_compressed(directory/'Qualifying_20261201.npz',points=points,speed=speed,curvature=kappa)
        candidates[name]=dict(baseline,lateral_acceleration=lat,planning_acceleration=plan_acc,
            braking_deceleration=plan_dec,command_acceleration=cmd_acc,command_deceleration=cmd_dec,
            raceline_directory=str(directory.relative_to(ROOT)))
    protocol=dict(started_at=datetime.now().astimezone().isoformat(),
        source_geometry_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        plant_parameters=base,physical_vehicle_validated=False,
        search_seeds=list(range(24000,24006)),final_seeds=list(range(26000,26012)),
        candidates=candidates,speed_cap_mps=8.,search_laps=2,final_laps=5,
        selection='All six search starts must complete, then minimum mean lap. Freeze before final scores.',
        previous_search='response_speed_search_20261204; retained adverse and baked-profile results')
    for name in ['search_response_speed_routes.py','utils/response_learning.py','utils/response_rollouts.py',
                 'utils/racing_line.py','utils/rule_based.py','utils/speed_profile.py']:
        dest=run/'backup'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,dest)
    write(run/'protocol.json',protocol)
    screen={}
    for name,teacher in candidates.items():
        screen[name],_=jobs_run([make_job(seed,randomized_parameters(base,seed),teacher,2,
            jitter=True,speed_cap=8.) for seed in protocol['search_seeds']],cli.workers,run/f'screen/{name}.json')
        write(run/'screen_summary.json',screen)
    passing=[name for name,r in screen.items() if r['completed']==6]
    chosen=min(passing,key=lambda name:screen[name]['mean_lap_s']) if passing else None
    frozen=dict(selected=chosen,teacher=candidates.get(chosen),summary=screen.get(chosen),
        selected_at=datetime.now().astimezone().isoformat())
    write(run/'frozen_teacher.json',frozen)
    final={}
    if chosen:
        worlds=[('training',None),('raw8_erpm',json.loads((REPO/'reports/data/model9_independent_raw8_erpm_response_20261204/plant.json').read_text())['parameters']),
            ('raw8_lidar',json.loads((REPO/'reports/data/model9_independent_raw8_response_20261204/plant.json').read_text())['parameters'])]
        for world,parameters in worlds:
            for name,teacher in [('center_lat4',baseline),(chosen,candidates[chosen])]:
                final[f'{world}/{name}'],_=jobs_run([make_job(seed,
                    randomized_parameters(base,seed,1.25) if parameters is None else parameters,
                    teacher,5,jitter=True,speed_cap=8.) for seed in protocol['final_seeds']],
                    cli.workers,run/f'final/{world}/{name}.json')
                write(run/'final_summary.json',final)
    write(REPO/'reports/response_speed_routes_20261204.json',dict(protocol=protocol,screen=screen,
        frozen=frozen,final=final,physical_vehicle_validated=False,learned_model_trained=False))


if __name__=='__main__':
    main()
