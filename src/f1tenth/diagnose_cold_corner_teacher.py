"""Check whether the privileged expert can recover the hard development start."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from multiprocessing import get_context
import json
from train_clearance_rl import ROOT,load_plants
from utils.response_learning import randomized_parameters
from probe_advanced_teacher import job
from search_clearance_policy import write

if __name__=='__main__':
    run=ROOT/'results/cold_corner_teacher_20261205';run.mkdir(parents=True,exist_ok=True)
    source=ROOT/'results/advanced_teacher_20261205/frozen_teacher.json';base=json.loads(source.read_text())['teacher']
    families,_=load_plants();seed=181005;p=randomized_parameters(families[2],seed,1.25).tolist();jobs=[]
    for margin in [0.,.03,.06]:
        for width,horizon in [(.15,40),(.25,60)]:
            name=f'margin{margin:g}_width{width:g}_h{horizon}'
            jobs.append((name,dict(base,planning_extra_margin=margin,offset_width=width,prediction_steps=horizon)))
    write(run/'protocol.json',dict(seed=seed,parameters=p,candidates=jobs,training_development_only=True))
    with ProcessPoolExecutor(6,mp_context=get_context('spawn')) as pool:
        fs={pool.submit(job,(opt,seed,p,1)):name for name,opt in jobs}
        for future in as_completed(fs):
            row=future.result();write(run/(fs[future]+'.json'),row)
            print('[Teacher]',fs[future],row['outcome'],row['elapsed_s'],row['progress_laps'],row['minimum_body_clearance_40hz_m'],flush=True)
