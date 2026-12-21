"""Check a computation optimization against the exact archived controller."""
import hashlib
import importlib.util
import json
import sys
import time

import numpy as np

from train_small_map_policy import configuration
from train_response_policy import ROOT,REPO
from utils.env import F1Wrapper
from utils.response_learning import predictive_teacher
from search_response_speed import write


def main():
    run=ROOT/'results/response_speed_search_20261204'
    archive=run/'backup/utils/response_learning.py'
    spec=importlib.util.spec_from_file_location('response_projection_reference',archive)
    old=importlib.util.module_from_spec(spec);sys.modules[spec.name]=old;spec.loader.exec_module(old)
    args=configuration(ROOT/'configs/experiment_qualifying_selected_6mps.yaml')
    env=F1Wrapper(args,['Qualifying_20261201'])
    try:
        env.reset(options={'map':'Qualifying_20261201'})
        p=np.array(json.loads((REPO/'reports/model9_response_identification_20261204.json').read_text())['parameters'])
        teacher=__import__('utils.response_learning',fromlist=['ResponseTeacher']).ResponseTeacher(env.unwrapped.track,p,args,dict(mpc=True,steering_slew=3.5))
        line=teacher.line;arc=teacher.arc
        scenarios=[]
        for index in np.linspace(0,len(line)-2,16,dtype=int):
            xy=line[index];heading=np.arctan2(*(line[index+1]-xy)[::-1])
            state=np.array([*xy,.1,2.5,heading,0.,0.])
            history=np.tile([.1,2.5],(16,1))
            scenarios.append((state,p,np.array([.1,2.5]),history,.2,4.,line,arc,
                teacher.distance_map,teacher.map_origin,teacher.resolution,3.,4.,3.5))
        old.predictive_teacher(*scenarios[0]);predictive_teacher(*scenarios[0])
        before=[];after=[];old_time=[];new_time=[]
        for case in scenarios:
            start=time.perf_counter();before.append(old.predictive_teacher(*case));old_time.append(time.perf_counter()-start)
            start=time.perf_counter();after.append(predictive_teacher(*case));new_time.append(time.perf_counter()-start)
        result=dict(scenarios=len(scenarios),exact_commands=bool(np.array_equal(before,after)),
            max_command_error=float(np.max(abs(np.array(before)-after))),
            median_original_ms=float(np.median(old_time)*1000),median_optimized_ms=float(np.median(new_time)*1000),
            archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
            optimized_sha256=hashlib.sha256((ROOT/'utils/response_learning.py').read_bytes()).hexdigest())
        write(run/'projection_audit.json',result)
        write(ROOT/'results/response_speed_routes_20261204/projection_audit.json',result)
        print(json.dumps(result),flush=True)
        if not result['exact_commands']:raise RuntimeError('Projection optimization changed expert commands')
    finally:env.close()


if __name__=='__main__':main()
