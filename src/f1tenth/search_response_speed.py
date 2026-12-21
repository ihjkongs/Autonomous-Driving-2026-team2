"""Controlled teacher speed experiments; never change the simulated plant.

Search uses the training-response family. Freeze the selected teacher before
testing other response fits or fresh starts. Results concern this map only.
"""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np

from train_response_policy import ROOT, REPO, jobs_run
from utils.response_learning import randomized_parameters
from utils.response_rollouts import make_job


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2)+'\n')


def candidates():
    base = dict(tlad=.8, lateral_acceleration=4., horizon_scale=1.,
                steering_slew=3.5, mpc=True)
    racing = 'map_datasets/qualifying_20261201/racelines/base'
    return {name: dict(base, **update) for name, update in [
        ('center_lat4', {}),
        ('center_lat5', dict(lateral_acceleration=5.)),
        ('center_lat6', dict(lateral_acceleration=6.)),
        ('center_plan_acc3', dict(planning_acceleration=3.)),
        ('center_lat6_plan3', dict(lateral_acceleration=6., planning_acceleration=3., braking_deceleration=3.)),
        ('center_lat6_rates3', dict(lateral_acceleration=6., planning_acceleration=3., braking_deceleration=3., command_acceleration=3., command_deceleration=4.)),
        ('race_lat4', dict(raceline_directory=racing)),
        ('race_lat6', dict(raceline_directory=racing, lateral_acceleration=6.)),
        ('race_lat6_rates3', dict(raceline_directory=racing, lateral_acceleration=6., planning_acceleration=3., braking_deceleration=3., command_acceleration=3., command_deceleration=4.))]}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=6)
    cli=parser.parse_args()
    run=ROOT/'results/response_speed_search_20261204'
    run.mkdir(exist_ok=False)
    plant=REPO/'reports/model9_response_identification_20261204.json'
    base=json.loads(plant.read_text())['parameters']
    names=['search_response_speed.py','utils/response_learning.py','utils/response_rollouts.py',
           'utils/rule_based.py','utils/speed_profile.py']
    sources={}
    for name in names:
        dest=run/'backup'/name;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(ROOT/name,dest)
        sources[name]=hashlib.sha256(dest.read_bytes()).hexdigest()
    protocol=dict(started_at=datetime.now().astimezone().isoformat(),
        physical_vehicle_validated=False, plant_parameters=base,
        plant_sha256=hashlib.sha256(plant.read_bytes()).hexdigest(), source_sha256=sources,
        search_seeds=list(range(24000,24006)), final_seeds=list(range(25000,25012)),
        speed_cap_mps=8., search_laps=2, final_laps=5,
        candidates=candidates(),
        selection='Require all screening starts to finish, then shortest mean lap. No final scores used for selection.',
        note='Only teacher planning/command/route options vary; physical response coefficients remain identical per seed. No learned policy trained yet.')
    write(run/'protocol.json',protocol)
    results={}
    for name,teacher in candidates().items():
        summary,rows=jobs_run([make_job(seed,randomized_parameters(base,seed),teacher,2,
            jitter=True,speed_cap=8.) for seed in protocol['search_seeds']],cli.workers,run/f'screen/{name}.json')
        results[name]=summary
        write(run/'screen_summary.json',results)
    passing=[name for name,r in results.items() if r['completed']==len(protocol['search_seeds'])]
    if not passing:
        write(run/'frozen_teacher.json',dict(selected=None,reason='No candidate completed all search starts'))
        return
    chosen=min(passing,key=lambda n:results[n]['mean_lap_s'])
    frozen=dict(selected=chosen,teacher=candidates()[chosen],summary=results[chosen],
        selected_at=datetime.now().astimezone().isoformat())
    write(run/'frozen_teacher.json',frozen)
    final={}
    for world,params in [('training',None),
        ('raw8_erpm',json.loads((REPO/'reports/data/model9_independent_raw8_erpm_response_20261204/plant.json').read_text())['parameters']),
        ('raw8_lidar',json.loads((REPO/'reports/data/model9_independent_raw8_response_20261204/plant.json').read_text())['parameters'])]:
        # Final comparison includes the unchanged conservative teacher.
        for name in dict.fromkeys(['center_lat4',chosen]):
            summary,rows=jobs_run([make_job(seed,randomized_parameters(base,seed,1.25) if params is None else params,
                candidates()[name],5,jitter=True,speed_cap=8.) for seed in protocol['final_seeds']],
                cli.workers,run/f'final/{world}/{name}.json')
            final[f'{world}/{name}']=summary
            write(run/'final_summary.json',final)
    write(REPO/'reports/response_speed_search_20261204.json',dict(protocol=protocol,screen=results,
        frozen=frozen,final=final,physical_vehicle_validated=False))


if __name__=='__main__':
    main()
