"""Audit the failing paired condition, including a disabled-branch control."""
import json,sys,hashlib
from pathlib import Path
import numpy as np
import torch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src/f1tenth'),str(ROOT/'tools')]
import evaluate_clearance_speed_caps as e

def main():
    torch.set_num_threads(1);e.initialize_worker()
    data=ROOT/'reports/data/model24_path_acceleration_20261208'
    spec=json.loads((data/'development/path_isolated/current_stress/cap8/408801.json').read_text())
    baseline=ROOT/'src/f1tenth/results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real/driving_policy_exit_release.ts'
    files=[baseline,data/'candidates/path_disabled.ts',data/'candidates/path_isolated.ts']
    original_cap=e.capped_command;results={}
    for file in files:
        telemetry=[]
        def cap(runner,scan,now,speed_cap):
            prior=runner.hidden.clone();previous=runner.previous_command.clone()
            action=original_cap(runner,scan,now,speed_cap)
            if runner.hidden_size==62:
                xx=torch.from_numpy(np.concatenate(list(runner.history)))[None]
                dt=torch.tensor([[runner.inference_dt]])
                with torch.inference_mode(),torch.jit.optimized_execution(False):
                    ref,_=runner.module.original(xx,prior[:,:,:59],previous,dt)
                delta=float(action[1])-float(ref[0,1]);active=float(runner.hidden[0,0,60])
            else:delta=0.;active=0.
            telemetry.append([now,*e.ENV.car.state[:2],float(action[1]),delta,active])
            return action
        e.capped_command=cap
        job=(str(file),hashlib.sha256(file.read_bytes()).hexdigest(),spec['seed'],spec['parameters'],8.,10)
        row=e.evaluate_episode(job);tt=np.array(telemetry)
        row['additional_speed_cases']=int(np.count_nonzero(tt[:,4]));row['max_additional_speed_mps']=float(tt[:,4].max())
        np.savez_compressed(data/(file.stem+'_diagnostic.npz'),telemetry=tt,trace=np.array(row.pop('trace')))
        results[file.stem]=row
        print(file.stem,row['outcome'],row['progress_laps'],'speed changed',row['additional_speed_cases'],'max',row['max_additional_speed_mps'],flush=True)
    e.capped_command=original_cap
    (data/'disabled_branch_diagnostic.json').write_text(json.dumps(results,indent=2)+'\n')

if __name__=='__main__':main()
