"""Resume the frozen protocols; persist each completed episode immediately."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor,as_completed
from multiprocessing import get_context
from pathlib import Path

import json
import numpy as np

from train_response_policy import ROOT,REPO,initialize_worker
from utils.response_learning import randomized_parameters
from utils.response_rollouts import make_job,rollout
from search_response_speed import write


def summarize(rows):
    good=[row for row in rows if row['outcome']=='complete']
    return dict(episodes=len(rows),counts=dict(Counter(row['outcome'] for row in rows)),
        completed=len(good),mean_lap_s=float(np.mean([r['elapsed_s']/r['required_laps'] for r in good])) if good else None,
        mean_speed_mps=float(np.mean([r['mean_speed_mps'] for r in good])) if good else None,
        max_speed_mps=float(max(r['max_speed_mps'] for r in rows)),
        mean_steering_variation_radps=float(np.mean([r['steering_variation_radps'] for r in rows])))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--workers',type=int,default=12);cli=parser.parse_args()
    first=ROOT/'results/response_speed_search_20261204'
    audit=json.loads((first/'projection_audit.json').read_text())
    if not audit['exact_commands']:raise RuntimeError('Controller equivalence audit required')
    protocol=json.loads((first/'protocol.json').read_text())
    original=json.loads((first/'screen/center_lat4.json').read_text())[0]
    repeated=rollout(make_job(original['seed'],original['parameters'],protocol['candidates']['center_lat4'],
        2,jitter=True,speed_cap=8.))
    exact=(original['outcome']==repeated['outcome'] and original['elapsed_s']==repeated['elapsed_s']
           and np.array_equal(original['trace'],repeated['trace']))
    write(first/'projection_full_rollout_audit.json',dict(seed=original['seed'],exact_full_trace=exact,
        original_elapsed_s=original['elapsed_s'],repeated_elapsed_s=repeated['elapsed_s']))
    if not exact:raise RuntimeError('Optimized controller changed the complete reference rollout')
    print('[Audit] Complete two-lap trajectory exactly reproduced',flush=True)
    contexts=[];pending={};groups={}
    base=json.loads((REPO/'reports/model9_response_identification_20261204.json').read_text())['parameters']
    worlds=[('training',None),('raw8_erpm',json.loads((REPO/'reports/data/model9_independent_raw8_erpm_response_20261204/plant.json').read_text())['parameters']),
            ('raw8_lidar',json.loads((REPO/'reports/data/model9_independent_raw8_response_20261204/plant.json').read_text())['parameters'])]
    baseline=protocol['candidates']['center_lat4']
    with ProcessPoolExecutor(cli.workers,mp_context=get_context('spawn'),initializer=initialize_worker) as pool:
        for folder in ['response_speed_search_20261204','response_speed_routes_20261204']:
            run=ROOT/'results'/folder;p=json.loads((run/'protocol.json').read_text());frozen=json.loads((run/'frozen_teacher.json').read_text())
            summary=json.loads((run/'final_summary.json').read_text()) if (run/'final_summary.json').exists() else {}
            contexts.append((run,p,frozen,summary))
            for world,parameters in worlds:
                for name,teacher in [('center_lat4',baseline),(frozen['selected'],frozen['teacher'])]:
                    key=f'{world}/{name}';output=run/f'final/{key}.json'
                    if output.exists():
                        summary[key]=summarize(json.loads(output.read_text()));continue
                    group=(folder,key);groups[group]=[None]*len(p['final_seeds'])
                    for index,seed in enumerate(p['final_seeds']):
                        record=run/f'resume_episodes/{key}/{seed}.json'
                        if record.exists():
                            groups[group][index]=json.loads(record.read_text());continue
                        job=make_job(seed,randomized_parameters(base,seed,1.25) if parameters is None else parameters,
                            teacher,5,jitter=True,speed_cap=8.)
                        pending[pool.submit(rollout,job)]=(group,index,record)
        for i,future in enumerate(as_completed(pending)):
            group,index,record=pending[future];row=future.result();write(record,row);groups[group][index]=row
            print(f'[Final {i+1}/{len(pending)}] {group[0]} {group[1]} seed={row["seed"]} {row["outcome"]}',flush=True)
            if all(row is not None for row in groups[group]):
                run=ROOT/'results'/group[0];write(run/f'final/{group[1]}.json',groups[group])
    # An interruption can occur after the last episode is saved but before
    # its group file is written. Rebuild that file even with no pending task.
    for (folder,key),rows in groups.items():
        if any(row is None for row in rows):raise RuntimeError('An episode is missing')
        write(ROOT/'results'/folder/f'final/{key}.json',rows)
    for run,p,frozen,summary in contexts:
        for path in (run/'final').glob('*/*.json'):
            summary[f'{path.parent.name}/{path.stem}']=summarize(json.loads(path.read_text()))
        if len(summary)!=6:raise RuntimeError('Frozen final groups are missing')
        write(run/'final_summary.json',summary)
        report_name='response_speed_search_20261204' if run.name=='response_speed_search_20261204' else 'response_speed_routes_20261204'
        write(REPO/f'reports/{report_name}.json',dict(protocol=p,screen=json.loads((run/'screen_summary.json').read_text()),
            frozen=frozen,final=summary,physical_vehicle_validated=False,learned_model_trained=False,
            computation_audit=audit,full_rollout_equivalence_audit=str((first/'projection_full_rollout_audit.json').relative_to(REPO))))


if __name__=='__main__':main()
