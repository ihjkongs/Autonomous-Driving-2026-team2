#!/usr/bin/env python3
"""Model24 exit variant: reset, cap feedback, CPU/CUDA parity and timing checks."""
import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import numpy as np
import torch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.standalone_policy import StandalonePolicy
DIRECTORY=ROOT/'src/f1tenth/results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real'


class InferenceBudgetError(RuntimeError):
    def __init__(self, report):
        self.report=report
        super().__init__('Inference p95 %.1fms exceeds40Hz scan period; do not launch drive on this runtime' %
                         report['actual_inference_p95_ms'])


def reference_sequence(reference, scans, meta, cap):
    """Finish CPU parity calculations BEFORE timing the selected runtime."""
    hidden=torch.zeros(1,1,meta['hidden_size']); previous=torch.tensor([[0.,-1.]])
    history=deque(maxlen=meta['lidar_frames']); expected=[]
    with torch.inference_mode(),torch.jit.optimized_execution(False):
        for i,scan in enumerate(scans):
            if not history:history.extend([scan.copy() for _ in range(meta['lidar_frames'])])
            else:history.append(scan.copy())
            y,hidden=reference(torch.from_numpy(np.concatenate(history))[None],hidden,previous,
                               torch.tensor([[ [.025,.02,.03][i%3] ]]))
            selected=y.numpy()[0].copy(); selected[1]=min(selected[1],cap)
            previous=torch.tensor([[selected[0]/.48,selected[1]/4.-1.]],dtype=torch.float32)
            expected.append(selected)
    return np.asarray(expected)


def timed_sequence(runner, scans, cap, include_corner_telemetry=False, telemetry_records=None,
                   execution_records=None):
    """Measure the live runner plus selected-command feedback, paced at40Hz.

    There is no CPU reference forward pass in this loop. The runner copies
    outputs back to the CPU, so elapsed time includes CUDA completion.
    """
    runner.reset(); now=10.; last=np.zeros(2); commands=[]; timings=[]
    for i,scan in enumerate(scans):
        dt=[.025,.02,.03][i%3]; now+=dt
        started=time.perf_counter()
        actual=np.asarray(runner.predict(scan,now))
        actual[1]=min(actual[1],cap); runner.record_command(*actual)
        if include_corner_telemetry:
            # Match the optional live readback/serialization, with no CPU
            # reference inference inside the timed loop.
            status=runner.corner_status()
            json.dumps(status, allow_nan=False)
            if telemetry_records is not None:telemetry_records.append(status)
        elapsed=time.perf_counter()-started
        timings.append(1000*elapsed)
        if execution_records is not None and runner.split_runtime is not None:
            execution_records.append(dict(runner.split_runtime.last_stage_ms))
        if not np.isfinite(actual).all() or abs(actual[0])>.48001 or not 0<=actual[1]<=cap+1e-5:
            raise ValueError('Invalid output')
        change=actual-last
        if abs(change[0])>3.5*dt+1e-5 or abs(change[1])>6.*dt+1e-5:
            raise ValueError('Executed-command feedback or rate contract failed')
        commands.append(actual); last=actual
        remaining=.025-(time.perf_counter()-started)
        if remaining>0:time.sleep(remaining)
    return np.asarray(commands),timings


def enforce_budget(report):
    if report['actual_inference_p95_ms']>25.:
        report['passed']=False
        report['failure']='inference_budget_exceeded'
        raise InferenceBudgetError(report)


def check(cap, policy_file=None, device='auto', backend='torchscript'):
    requested_device=device
    if not np.isfinite(cap) or not 0<cap<=8:raise ValueError('cap must be in (0,8]')
    manifest=json.loads((DIRECTORY/'deployment_exit_release.json').read_text())
    file=DIRECTORY/'driving_policy_exit_release.ts'
    fixture=DIRECTORY/'preflight_exit_scans.npz'
    expected_number=24
    segment = policy_file is not None and Path(policy_file).resolve()!=file.resolve()
    if segment:
        file=Path(policy_file).resolve()
        canonical=file.parent.parent/'deployment.json'
        if canonical.is_file():
            from driving_model_registry import resolve
            identity=json.loads(canonical.read_text())['model_number']
            manifest=resolve(identity)
            if file != ROOT/manifest['policy_relative']:raise ValueError('Registered policy path mismatch')
            expected_number=identity; segment=identity==27
            fixture=ROOT/manifest['preflight_fixture_relative']
        else:
            artifact=json.loads(file.with_suffix('.json').read_text())
            manifest=dict(policy_sha256=artifact['sha256'],
                          preflight_fixture_sha256=manifest['preflight_fixture_sha256'])
    digest=hashlib.sha256(file.read_bytes()).hexdigest()
    if digest!=manifest['policy_sha256']:raise ValueError('Model24 exit policy hash mismatch')
    torch.set_num_threads(1)
    if device=='auto':device='cuda:0' if torch.cuda.is_available() else 'cpu'
    print('Preflight device=%s; CPU parity first, then separate40Hz runtime timing; limit=25ms.' % device,
          file=sys.stderr,flush=True)
    runner=(StandalonePolicy(file,device) if backend=='torchscript' else
            StandalonePolicy(file,device,backend=backend))
    meta=runner.metadata
    expected_experiment=('qualifying_track_binary_segment_acceleration' if segment else 'model24_corridor_exit_release')
    if (meta['model_number']!=expected_number or meta.get('experiment')!=expected_experiment or
            (not segment and meta['runtime_map']) or meta['runtime_expert']):
        raise ValueError('Unexpected deployment metadata')
    if hashlib.sha256(fixture.read_bytes()).hexdigest()!=manifest['preflight_fixture_sha256']:
        raise ValueError('Preflight fixture hash mismatch')
    scans=np.load(fixture)['scans'].astype(np.float32)
    reference=torch.jit.load(str(file),map_location='cpu').eval()
    expected=reference_sequence(reference,scans,meta,cap)
    del reference
    actual,timings=timed_sequence(runner,scans,cap)
    errors=abs(expected-actual).max(axis=1)
    if max(errors)>.001:raise ValueError('CPU/CUDA output mismatch >1e-3')
    with torch.inference_mode(),torch.jit.optimized_execution(False):
        runner.reset();first=runner.predict(scans[0],100.)
        runner.predict(scans[1],100.025)
        if not np.allclose(runner.predict(scans[0],100.4),first,atol=1e-6,rtol=0):raise ValueError('Stale reset failed')
        try:runner.predict(np.full(1080,np.nan,np.float32),101.)
        except ValueError:pass
        else:raise ValueError('Invalid scan accepted')
        if not np.allclose(runner.predict(scans[0],102.),first,atol=1e-6,rtol=0):raise ValueError('Invalid-input reset failed')
    p95=float(np.percentile(timings[8:],95))
    report=dict(passed=True,model_number=expected_number,policy_sha256=digest,device=device,requested_device=requested_device,backend=backend,machine=platform.machine(),torch=torch.__version__,
        cuda_device=torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,speed_cap_mps=cap,
        actual_inference_p95_ms=p95,actual_inference_max_ms=max(timings),cpu_cuda_max_error=float(max(errors)),
        actual_inference_median_ms=float(np.median(timings[8:])),
        timing=dict(cpu_reference_interleaved=False,input_period_ms=25.,selected_command_feedback_included=True,
                    measured_calls=len(timings),discarded_initial_calls=8,budget_ms=25.,
                    over_budget_fraction=float(np.mean(np.asarray(timings[8:])>25.))),
        startup=runner.startup_stats,scope='Loading, state, output and timing checks only; not a physical driving validation',
        physical_vehicle_validated=False)
    enforce_budget(report)
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--speed-cap',type=float,default=6.)
    p.add_argument('--output',type=Path);p.add_argument('--policy',type=Path)
    p.add_argument('--device',choices=['auto','cpu','cuda:0'],default='auto')
    p.add_argument('--backend',choices=['torchscript','split'],default='torchscript')
    a=p.parse_args()
    try:result=check(a.speed_cap,a.policy,a.device,a.backend)
    except InferenceBudgetError as exc:
        if a.output:a.output.write_text(json.dumps(exc.report,indent=2)+'\n')
        print(json.dumps(exc.report,indent=2),flush=True)
        print(str(exc),file=sys.stderr)
        raise SystemExit(1)
    if a.output:a.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2),flush=True)
