"""Independent wall-position checks for an explicitly selected experiment file."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from multiprocessing import get_context
import hashlib
import json
from pathlib import Path
import sys
import torch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src/f1tenth'),str(ROOT/'tools')]
from model24_exit_experiment import NEW,metrics
from utils.map_perturbation import PerturbedMapEnvironment


def initialize():torch.set_num_threads(1)


def evaluate(job):
    import evaluate_clearance_speed_caps as e
    file,digest,seed,params,cap,laps,map_file=job
    if e.ENV is not None:e.ENV.close()
    e.ENV=PerturbedMapEnvironment(map_file)
    try:row=e.evaluate_episode((file,digest,seed,params,cap,laps))
    except ValueError as exc:
        if 'Initial pose overlaps' not in str(exc):raise
        return dict(seed=seed,outcome='invalid_initial_pose',reason=str(exc),map_file=map_file,cap=cap)
    row=metrics(row);row.update(map_file=map_file,map_yaml_sha256=hashlib.sha256(Path(map_file).read_bytes()).hexdigest(),
        map_image_sha256=hashlib.sha256((Path(map_file).parent/'map.png').read_bytes()).hexdigest())
    return row


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--policy',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--workers',type=int,default=4)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    cases=json.loads((ROOT/'reports/data/model24_map_geometry_20261205/maps_manifest.json').read_text())
    params=json.loads(NEW.read_text())['parameters'];digest=hashlib.sha256(a.policy.read_bytes()).hexdigest()
    specs=[]
    for case in cases:
        if not case['nominal_wall_displacement_m']:continue
        for cap in [6,8]:
            seed=407850;key=f"{case['id']}/cap{cap}";path=a.output/(key+'.json')
            if path.exists():continue
            specs.append((path,(str(a.policy.resolve()),digest,seed,params,float(cap),10,case['map_yaml'])))
    with ProcessPoolExecutor(a.workers,mp_context=get_context('spawn'),initializer=initialize) as pool:
        fs={pool.submit(evaluate,j):path for path,j in specs}
        for f in as_completed(fs):
            path=fs[f];r=f.result();path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(r))
            print(path.parent.name,path.stem,r['outcome'],round(r.get('progress_laps',0),2),flush=True)


if __name__=='__main__':main()
