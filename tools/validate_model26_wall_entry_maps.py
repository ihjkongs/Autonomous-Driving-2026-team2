"""Paired 5cm wall perturbations; map geometry is never a controller input."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
import hashlib
import json
from multiprocessing import get_context
from pathlib import Path

from model26_predictive_clearance import REFERENCE,ROOT
from model24_exit_walls import evaluate,initialize
from model24_exit_experiment import NEW


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--policy',type=Path,required=True)
    p.add_argument('--workers',type=int,default=4)
    a=p.parse_args()
    selected={'05cm_right_corner_y_minus','05cm_right_corner_y_plus','05cm_inward_walls'}
    cases=json.loads((ROOT/'reports/data/model24_map_geometry_20261205/maps_manifest.json').read_text())
    params=json.loads(NEW.read_text())['parameters']
    output=ROOT/'reports/data/model26_wall_entry_20261208/wall_shifts'
    tasks=[];all_rows={}
    for file in [REFERENCE,a.policy.resolve()]:
        digest=hashlib.sha256(file.read_bytes()).hexdigest()
        for case in cases:
            if case['id'] not in selected:continue
            for cap in [6,8]:
                key=f'{file.stem}/{case["id"]}/cap{cap}'
                dest=output/(key+'.json')
                if dest.exists():
                    row=json.loads(dest.read_text());assert row['policy_sha256']==digest
                    all_rows[key]=row;continue
                job=(str(file),digest,408980,params,float(cap),10,case['map_yaml'])
                tasks.append((key,dest,job))
    with ProcessPoolExecutor(a.workers,mp_context=get_context('spawn'),initializer=initialize) as pool:
        pending={pool.submit(evaluate,j):(key,path) for key,path,j in tasks}
        for f in as_completed(pending):
            key,path=pending[f];r=f.result();path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(json.dumps(r));all_rows[key]=r
            print(key,r['outcome'],round(r.get('progress_laps',0.),2),flush=True)
    result=dict(purpose='Three existing deterministic5cm wall perturbations, paired by map/seed/response',
        continuous_laps=10,speed_caps_mps=[6,8],seed=408980,physical_vehicle_validated=False,
        results={name:dict(conditions=sum(k.startswith(name+'/') for k in all_rows),
            completed=sum(k.startswith(name+'/') and r['outcome']=='complete' for k,r in all_rows.items()),
            failures=[dict(case=k,outcome=r['outcome']) for k,r in all_rows.items() if k.startswith(name+'/') and r['outcome']!='complete'])
            for name in [REFERENCE.stem,a.policy.stem]})
    (output/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
