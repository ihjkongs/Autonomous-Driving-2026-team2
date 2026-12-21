"""Counterfactual inference on fixed real scans/previous commands, not driving."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np
import torch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.standalone_policy import StandalonePolicy

WINDOWS=[[79.0377,80.6477],[97.5676,99.3776],[117.5979,119.1077],[136.3277,138.1278],
    [156.1578,158.0579],[174.7878,176.7877],[194.6478,196.2478],[213.4778,214.9778]]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--policy',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();torch.set_num_threads(1)
    directory=ROOT.parent/'drive_model24_decel6_straight35_limit8_20261207_135705_analysis'
    z=np.load(directory/'policy_reconstruction.npz');obs=np.load(directory/'observations.npz')['obs']
    runner=StandalonePolicy(a.policy);rows=[];times=[]
    for now,index,old in zip(z['t'],z['scan_indices'],z['old']):
        runner.record_command(*old);start=time.perf_counter();command=runner.predict(obs[index],float(now))
        times.append(time.perf_counter()-start);rows.append(command)
    commands=np.asarray(rows);entries=[]
    for lo,hi in WINDOWS:
        ids=np.flatnonzero((z['t']>=lo)&(z['t']<=hi));old=z['reconstructed'][ids,0];new=commands[ids,0]
        def measure(x):
            significant=np.sign(x[abs(x)>.04])
            return dict(reversals=int(np.count_nonzero(np.diff(significant))),variation_rad=float(abs(np.diff(x)).sum()))
        entries.append(dict(start_s=lo,end_s=hi,baseline=measure(old),candidate=measure(new)))
    report=dict(policy=str(a.policy),sha256=hashlib.sha256(a.policy.read_bytes()).hexdigest(),
        input_recording=directory.name,samples=len(rows),straight_entries=entries,
        scope='Fixed recorded scans AND actual selected previous commands. Changed actions do not change observations or trajectory; NOT a closed-loop or physical validation.',
        latency_ms=dict(zip(['median','p95','p99','max'],np.quantile(times,[.5,.95,.99,1.])*1000)),
        physical_vehicle_validated=False)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(a.output.with_suffix('.npz'),t=z['t'],commands=commands)
    a.output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__':main()
