#!/usr/bin/env python3
"""Check the exact J-turn trial, including active predictor and diagnostic cost."""
import argparse
import json
from pathlib import Path
import platform
import sys
from datetime import datetime, timezone

import numpy as np
import torch

from model26_jturn_profile import ROOT, resolve
from model24_exit_preflight import reference_sequence, timed_sequence

sys.path.insert(0, str(ROOT/'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.standalone_policy import StandalonePolicy


def check(cap, device='auto', report=None, backend='torchscript'):
    if report is None:report = {}
    report.update(passed=False, profile='model26_jturn',
                  created_at=datetime.now(timezone.utc).isoformat(),
                  requested_device=device,
                  backend=backend,
                  physical_vehicle_validated=False,
                  scope='Artifact/config/reset/parity/40Hz runtime timing only; no motor commands')
    if not np.isfinite(cap) or not 0 < cap <= 8:
        raise ValueError('Speed cap must be in (0,8] m/s')
    manifest=resolve()
    report.update(policy_sha256=manifest['policy_sha256'],
                  parent_policy_sha256=manifest['parent_policy_sha256'],
                  fixture_sha256=manifest['preflight_fixture_sha256'], speed_cap_mps=cap)
    torch.set_num_threads(1)
    if device == 'auto':device='cuda:0' if torch.cuda.is_available() else 'cpu'
    report.update(device=device,machine=platform.machine(),torch=torch.__version__,
                  cuda_device=torch.cuda.get_device_name(torch.device(device)) if device.startswith('cuda') else None)
    print('J-turn trial: CPU parity first, then40Hz timing including J-turn telemetry; p95 limit25ms.',
          file=sys.stderr,flush=True)
    file=ROOT/manifest['policy_relative']
    extra={'metadata.json':''}
    model=torch.jit.load(str(file),map_location='cpu',_extra_files=extra).eval()
    meta=json.loads(extra['metadata.json'])
    if (meta.get('experiment')!='model26_single_jturn_predictive_clearance' or
            meta.get('parent_policy_sha256')!=manifest['parent_policy_sha256'] or
            meta.get('hidden_size')!=315 or not meta.get('runtime_map') or
            meta.get('runtime_expert') or meta.get('runtime_ground_truth')):
        raise ValueError('Unexpected J-turn deployment contract')
    original=torch.jit.load(str(ROOT/manifest['parent_policy_relative']),map_location='cpu').eval()
    parent_state=original.state_dict(); inner_state=model.guard.original.state_dict()
    if parent_state.keys()!=inner_state.keys() or any(
            not torch.equal(value,inner_state[key]) for key,value in parent_state.items()):
        raise ValueError('Original Model26 neural/controller weights changed')
    report['neural_weights_bit_exact']=True
    with np.load(ROOT/manifest['preflight_fixture_relative'],allow_pickle=False) as fixture:
        scans=fixture['scans'].astype(np.float32)
    if scans.shape!=(128,1080) or not np.isfinite(scans).all():
        raise ValueError('Invalid J-turn timing fixture')
    expected=reference_sequence(model,scans,meta,cap)
    del model,original,parent_state,inner_state
    runner=StandalonePolicy(file,device=device,backend=backend)
    report['startup']=runner.startup_stats
    statuses=[]; stages=[]
    actual,timings=timed_sequence(runner,scans,cap,include_corner_telemetry=True,
                                 telemetry_records=statuses,execution_records=stages)
    elapsed=np.asarray(timings[8:]); active=np.asarray([s['correction_active']>.5 for s in statuses])
    error=float(abs(actual-expected).max()); p95=float(np.percentile(elapsed,95))
    report.update(cpu_runtime_max_error=error,actual_inference_p95_ms=p95,
                  actual_inference_median_ms=float(np.median(elapsed)),actual_inference_max_ms=max(timings),
                  timing=dict(input_period_ms=25.,budget_ms=25.,measured_calls=len(timings),
                              discarded_initial_calls=8,cpu_reference_interleaved=False,
                              selected_command_feedback_included=True,corner_telemetry_included=True,
                              over_budget_fraction=float(np.mean(elapsed>25.)),
                              active_predictor_calls=int(active.sum()),
                              active_predictor_p95_ms=float(np.percentile(np.asarray(timings)[active],95)) if active.any() else None),
                  maximum_steering_correction_rad=max(abs(s['steering_correction_rad']) for s in statuses))
    if stages:
        report['execution_stage_ms']={key:dict(median=float(np.median([r[key] for r in stages[8:]])),
                                             p95=float(np.percentile([r[key] for r in stages[8:]],95)))
                                      for key in stages[0]}
        report['controller_device']='cpu'
        report['neural_fp32_tf32_disabled']=True
    if error>.001:raise ValueError('CPU/runtime command mismatch >1e-3')
    if int(active[8:].sum())<8:raise ValueError('Timing fixture did not exercise the active J-turn predictor')
    # Stale/invalid input must clear place belief as well as the original state.
    runner.reset(); first=runner.predict(scans[0],100.)
    runner.predict(scans[1],100.025)
    if not np.allclose(runner.predict(scans[0],100.4),first,atol=1e-6,rtol=0):
        raise ValueError('Stale-scan reset failed')
    try:runner.predict(np.full(1080,np.nan,np.float32),101.)
    except ValueError:pass
    else:raise ValueError('Invalid scan accepted')
    if runner.hidden.any():raise ValueError('Invalid scan retained place/controller memory')
    if not np.allclose(runner.predict(scans[0],102.),first,atol=1e-6,rtol=0):
        raise ValueError('Invalid-input reset failed')
    # An expensive conditional branch must pass even when rare in a fixture.
    active_p95=report['timing']['active_predictor_p95_ms']
    if p95>25. or active_p95>25.:
        report['failure']='inference_budget_exceeded'
        raise ValueError('J-turn inference p95 %.1fms (active %.1fms) exceeds25ms; do not launch drive on this runtime' % (p95,active_p95))
    report['passed']=True
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--speed-cap',type=float,default=8.)
    parser.add_argument('--device',choices=['auto','cpu','cuda:0'],default='auto')
    parser.add_argument('--backend',choices=['torchscript','split'],default='torchscript')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(); report={}
    try:check(args.speed_cap,args.device,report,args.backend)
    except Exception as exc:
        report.update(passed=False,error=str(exc))
        report.setdefault('failure',type(exc).__name__)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(report,indent=2,allow_nan=False),flush=True)
    if not report.get('passed'):raise SystemExit(1)


if __name__=='__main__':main()
