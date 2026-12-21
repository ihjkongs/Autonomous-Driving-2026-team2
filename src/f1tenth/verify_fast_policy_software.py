"""Artifact software checks: CPU/CUDA parity, real dt bounds, reset and cap feedback."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import time
import numpy as np
import torch
from train_clearance_rl import ROOT,StandalonePolicy,sha
from search_clearance_policy import write


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--model',type=int,required=True);cli=parser.parse_args()
    torch.set_num_threads(1);run=next((ROOT/'results/imitation').glob(f'{cli.model}_*'));file=run/'sim2real/driving_policy.ts';digest=sha(file)
    data=next((ROOT/'results/imitation').glob('21_*/data/stage1/episodeprimary_181000/episode.npz'))
    with np.load(data) as z:scans=z['scans'][:160].astype(np.float32)
    cpu=StandalonePolicy(file);cuda=StandalonePolicy(file,'cuda') if torch.cuda.is_available() else None
    previous=np.array([0.,0.]);now=0.;errors=[];milliseconds=[];commands=[]
    for i,scan in enumerate(scans):
        dt=[.02,.025,.03][i%3] if i else .025;now+=dt
        start=time.perf_counter();a=np.asarray(cpu.predict(scan,now));milliseconds.append(1000*(time.perf_counter()-start))
        if cuda:
            b=np.asarray(cuda.predict(scan,now));errors.append(abs(a-b));b[1]=min(6.,b[1]);cuda.record_command(*b)
        a[1]=min(6.,a[1]);cpu.record_command(*a)
        if not np.isfinite(a).all() or abs(a[0])>.48001 or not 0<=a[1]<=6.00001:raise RuntimeError('Invalid command')
        change=a-previous
        if abs(change[0])>3.5*dt+1e-5 or change[1]>3.*dt+1e-5 or -change[1]>4.*dt+1e-5:raise RuntimeError('Actual-dt command bound failed')
        previous=a.copy();commands.append(a)
    errors=np.asarray(errors) if errors else None
    if errors is not None and errors.max()>.001:raise RuntimeError('CPU/CUDA discrepancy exceeds1e-3')
    cpu.reset();first=np.asarray(cpu.predict(scans[0],500.));fresh=StandalonePolicy(file)
    if not np.array_equal(first,fresh.predict(scans[0],500.)):raise RuntimeError('Reset did not restore initial output')
    cpu.predict(scans[1],500.025)
    if not np.array_equal(cpu.predict(scans[0],500.4),first):raise RuntimeError('Timeout did not reset history')
    try:cpu.predict(np.full(1080,np.nan,np.float32),501.)
    except ValueError:pass
    else:raise RuntimeError('Non-finite input was accepted')
    if not np.array_equal(cpu.predict(scans[0],502.),first):raise RuntimeError('Invalid input did not reset state')
    if sha(file)!=digest:raise RuntimeError('Artifact changed during checks')
    report=dict(model_number=cli.model,checked_at=datetime.now().astimezone().isoformat(),policy_sha256=digest,
        source_sha256=sha(Path(__file__)),scan_file_sha256=sha(data),passed=True,samples=len(scans),
        dt_s=[.02,.025,.03],command_cap_mps=6.,cpu_cuda_tested=cuda is not None,
        cpu_cuda_max_abs_difference=errors.max(0).tolist() if cuda else None,
        cpu_median_ms=float(np.median(milliseconds[5:])),cpu_p95_ms=float(np.quantile(milliseconds[5:],.95)),
        cpu_device_description='Development laptop, not Jetson; may include concurrent training load',
        actual_dt_bounds_passed=True,reset_passed=True,timeout_reset_passed=True,invalid_scan_reset_passed=True,
        cap_selected_command_feedback_passed=True,physical_vehicle_validated=False,metadata=cpu.metadata)
    write(run/'software_checks.json',report);print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__':main()
