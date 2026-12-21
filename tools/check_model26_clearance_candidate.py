"""Check the experimental clearance artifact without issuing motor commands."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys

import numpy as np
import torch

from model26_predictive_clearance import REFERENCE, REFERENCE_SHA, ROOT
from model24_exit_preflight import reference_sequence, timed_sequence

sys.path.insert(0,str(ROOT/'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.standalone_policy import StandalonePolicy


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--policy',type=Path,required=True)
    p.add_argument('--speed-cap',type=float,default=6.)
    p.add_argument('--device',default='auto')
    p.add_argument('--fixture',type=Path)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    if not np.isfinite(args.speed_cap) or not 0<args.speed_cap<=8:
        raise ValueError('cap must be in (0,8]')
    torch.set_num_threads(1)
    device=('cuda:0' if torch.cuda.is_available() else 'cpu') if args.device=='auto' else args.device
    extra={'metadata.json':''}
    model=torch.jit.load(str(args.policy),map_location='cpu',_extra_files=extra).eval()
    meta=json.loads(extra['metadata.json'])
    if meta['experiment'] not in ('model26_predictive_clearance_candidate','model26_single_jturn_predictive_clearance') or meta['parent_policy_sha256']!=REFERENCE_SHA:
        raise ValueError('Unexpected candidate identity')
    original=torch.jit.load(str(REFERENCE),map_location='cpu').eval()
    if hashlib.sha256(REFERENCE.read_bytes()).hexdigest()!=REFERENCE_SHA:
        raise ValueError('Reference changed')
    inner=model.guard.original if meta['experiment']=='model26_single_jturn_predictive_clearance' else model.original
    assert original.state_dict().keys()==inner.state_dict().keys()
    for k,v in original.state_dict().items():
        assert torch.equal(v,inner.state_dict()[k]),k
    fixture=args.fixture or REFERENCE.parent/'preflight_scans.npz'
    scans=np.load(fixture)['scans'].astype(np.float32)
    expected=reference_sequence(model,scans,meta,args.speed_cap)
    del model,original
    runner=StandalonePolicy(args.policy,device=device)
    actual,timings=timed_sequence(runner,scans,args.speed_cap)
    error=float(abs(actual-expected).max())
    median=float(np.median(timings[8:]));p95=float(np.percentile(timings[8:],95))
    report=dict(passed=error<=.001 and p95<=25., policy=str(args.policy),
        policy_sha256=hashlib.sha256(args.policy.read_bytes()).hexdigest(),
        parent_sha256=REFERENCE_SHA,neural_weights_bit_exact=True,
        device=device,machine=platform.machine(),torch=torch.__version__,
        cuda_device=torch.cuda.get_device_name(0) if device.startswith('cuda') else None,
        speed_cap_mps=args.speed_cap,cpu_runtime_max_error=error,
        fixture=str(fixture),fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
        median_ms=median,p95_ms=p95,max_ms=max(timings),budget_ms=25.,
        paced_hz=40.,measured_calls=len(timings),cpu_reference_in_timing_loop=False,
        startup=runner.startup_stats,physical_vehicle_validated=False,
        scope='Artifact/interface/parity/runtime timing only; no motor command and no physical validation')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    if not report['passed']:
        raise SystemExit('Candidate failed timing or parity; do not use this runtime for driving.')


if __name__=='__main__':main()
