"""Development counterexample diagnosis; planner margins do not change physics."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from multiprocessing import get_context
import json
import torch
from train_clearance_rl import ROOT,MAP
from utils.robust_predictive_teacher import RobustPredictiveTeacher
from utils.clearance_rl import ClearanceEnvironment
from utils.body_clearance import RasterBodyClearance
from search_clearance_policy import write


def job(item):
    options,margin,reference=item;torch.set_num_threads(1)
    env=ClearanceEnvironment(RasterBodyClearance(MAP),max_steps=24000)
    try:
        env.reset(reference['seed'],reference['parameters'],10)
        teacher=RobustPredictiveTeacher(env.native.track,reference['parameters'],env.args,options)
        # Only the teacher's planning safety cost is inflated; the simulator map,
        # plant and physical collision checks are unchanged.
        teacher.distance_map=(teacher.distance_map-margin).clip(0.)
        for i in range(env.max_steps):
            _,_,done,row=env.step(teacher.command(env.raw,env.car.state))
            if done:return row
    finally:env.close()


if __name__=='__main__':
    source=next((ROOT/'results/imitation').glob('16_*'))
    rows=json.loads((source/'development/generation20/winner.json').read_text())['episodes']
    reference=next(r for r in rows if r['outcome']!='complete')
    teacher=json.loads((ROOT/'results/advanced_teacher_20261205/frozen_teacher.json').read_text())['teacher']
    run=ROOT/'results/fast_teacher_critical_20261205';run.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(3,mp_context=get_context('spawn')) as pool:
        futures={}
        for lateral in [8.,7.,6.]:
            for margin in [0.,.03]:
                name=f'lat{lateral:g}_extra_margin{margin:g}';path=run/(name+'.json')
                if not path.exists():futures[pool.submit(job,(dict(teacher,lateral_acceleration=lateral),margin,reference))]=(name,path)
        for future in as_completed(futures):
            name,path=futures[future];row=future.result();write(path,row)
            print('[Critical]',name,row['outcome'],row['progress_laps'],row['elapsed_s']/10,row['minimum_body_clearance_40hz_m'],flush=True)
