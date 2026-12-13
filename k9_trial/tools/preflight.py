#!/usr/bin/env python3
"""K9 recorded-input parity and paced timing. Never starts ROS/motor publishers."""
import argparse
from datetime import datetime, timezone
import json
import platform
from pathlib import Path
import sys
import time

import numpy as np
import torch
import yaml

from k9_profile import (ROOT, TRIAL, POLICY, POLICY_SHA, checked_cap, verify_files,
                     runtime_digest, check_vehicle, add_stack, PROFILE)
add_stack()
from f1tenth_stack.standalone_policy import StandalonePolicy
from f1tenth_stack.policy_input import scan_to_observation
from f1tenth_stack.straight_steering_smoother import StraightSteeringSmoother
from f1tenth_stack.speed_limiter import SpeedLimiter


def host():
    return dict(hostname=platform.node(), machine=platform.machine(), torch=torch.__version__)


def verify_receipt(path, cap, device):
    value = json.loads(Path(path).read_text())
    if (not value.get('passed') or value.get('profile') != PROFILE or value.get('runtime_digest') != runtime_digest()
            or value.get('policy_sha256') != POLICY_SHA or value.get('cap_mps') != cap
            or value.get('requested_device') != device or value.get('host') != host()
            or not 0 <= time.time()-value.get('created_unix', 0) <= 12*3600):
        raise ValueError('No matching passed K9 check from this host/runtime/cap/device in the last 12 hours')
    return value


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cap', type=checked_cap, default=3.)
    p.add_argument('--device', choices=['auto', 'cpu', 'cuda:0'], default='auto')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--receipt-only', action='store_true')
    a = p.parse_args()
    verify_files()
    check_vehicle(yaml.safe_load((TRIAL/'configs/vesc.yaml').read_text())['/**']['ros__parameters'])
    if a.receipt_only:
        verify_receipt(a.output, a.cap, a.device)
        print('Current-host K9 parity/timing receipt verified; no motor commands sent.')
        return
    torch.set_num_threads(1)
    selected = 'cuda:0' if a.device == 'auto' and torch.cuda.is_available() else ('cpu' if a.device == 'auto' else a.device)
    report = dict(passed=False, profile=PROFILE, policy_sha256=POLICY_SHA,
        cap_mps=a.cap, requested_device=a.device, selected_device=selected, host=host(),
        created_at=datetime.now(timezone.utc).isoformat(), created_unix=time.time(),
        runtime_digest=runtime_digest(), physical_vehicle_validated=False,
        scope='Recorded-input parity, runtime identity and 40Hz timing only; no motor commands or changed trajectory.')
    try:
        fixture = np.load(TRIAL/'reference/recorded_fixture.npz', allow_pickle=False)
        observations = fixture['observations']
        expected = fixture['expected_actions']
        runtime = StandalonePolicy(POLICY, selected)
        report['startup'] = runtime.startup_stats
        if runtime.recurrent or runtime.frames != 4: raise ValueError('Expected stateless four-frame K9')
        actual = np.array([runtime._infer(obs) for obs in observations])
        max_error = np.max(abs(actual-expected), axis=0)
        report['recorded_output_max_abs_error'] = dict(steer_rad=float(max_error[0]), speed_mps=float(max_error[1]))
        # GPU convolution arithmetic can differ across architectures (TF32 on
        # an RTX3050 vs FP32 on Xavier). Keep the deployment runtime unchanged;
        # use explicit, small physical-unit tolerances instead of bit parity.
        tolerance = np.array([.0005, .002]) if selected.startswith('cuda') else np.array([.0001, .0001])
        report['recorded_output_tolerance'] = dict(steer_rad=float(tolerance[0]), speed_mps=float(tolerance[1]))
        report['cudnn_allow_tf32'] = torch.backends.cudnn.allow_tf32
        if np.any(max_error > tolerance): raise ValueError('K9 output differs from the teammate recorded-input fixture')
        # Time on-device work separately from parity; no interleaved CPU model.
        elapsed = []
        smoothing = StraightSteeringSmoother(gate_file=str(TRIAL/'reference/straight_end_gate.npz'))
        limiter = SpeedLimiter(4., 7.)
        filter_active = 0
        for i in range(160):
            tick = time.perf_counter()
            j = i % len(observations)
            obs = scan_to_observation(fixture['raw_scans'][j], *fixture['scan_metadata'])
            steer, speed = runtime._infer(observations[j])
            command_speed = limiter.update(min(float(speed), a.cap), i*.025)
            filtered, status = smoothing.update(obs, float(steer), command_speed, i*.025)
            status.update(scan_stamp_ns=i*25000000, mode='active', applied=status['active'], issued_steer_rad=filtered)
            json.dumps(status, allow_nan=False)
            filter_active += int(status['active'])
            elapsed.append(1000*(time.perf_counter()-tick))
            time.sleep(max(0., .025-(time.perf_counter()-tick)))
        values = np.asarray(elapsed[8:])
        report['timing'] = dict(samples=len(values), discarded=8, period_ms=25., budget_ms=25.,
            median_ms=float(np.median(values)), p95_ms=float(np.percentile(values, 95)),
            maximum_ms=float(values.max()), over_budget_fraction=float((values > 25).mean()),
            filter_active_calls=filter_active,
            includes='Scan resampling + model + speed limiter + LiDAR-template gate + bounded steering filter + JSON telemetry; excludes ROS scheduling/actuators')
        # Stress the complete compute path with the filter definitely active.
        # Synthetic positive-gate inputs and small alternating steering are
        # used ONLY for this timing stress; they do not claim a model output
        # or any physically validated driving action.
        with np.load(TRIAL/'reference/straight_end_gate.npz', allow_pickle=False) as bank:
            positive = bank['features'][bank['labels'] != 0]
        forced = []
        forced_active = 0
        smoothing.reset()
        for i in range(48):
            obs = np.repeat(np.expm1(positive[i % len(positive)]), 12)
            tick = time.perf_counter()
            j = i % len(observations)
            scan_to_observation(fixture['raw_scans'][j], *fixture['scan_metadata'])
            runtime._infer(observations[j])
            limiter.update(min(float(expected[j,1]), a.cap), (160+i)*.025)
            _, status = smoothing.update(obs, .04 if i % 2 else -.04, 6., i*.025)
            json.dumps(status, allow_nan=False)
            forced_active += int(status['active'])
            forced.append(1000*(time.perf_counter()-tick))
            time.sleep(max(0., .025-(time.perf_counter()-tick)))
        report['active_filter_compute_stress'] = dict(
            p95_ms=float(np.percentile(forced[8:],95)),maximum_ms=float(max(forced[8:])),
            measured_calls=40, active_calls=forced_active,
            scope='Full model/preprocess/limiter plus synthetic positive filter inputs; timing only, not a policy-output or driving validation.')
        if forced_active < 5:
            raise ValueError('Active filter timing stress did not exercise its target path')
        if report['active_filter_compute_stress']['p95_ms'] > 25.:
            raise ValueError('Active filter full-compute stress p95 exceeds 25ms')
        if report['timing']['p95_ms'] > 25.:
            raise ValueError('K9 timing p95 %.2fms exceeds 25ms; check runtime before drive' % report['timing']['p95_ms'])
        report['passed'] = True
    except Exception as exc:
        report['failure'] = str(exc)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print('Report:', a.output)
    if not report['passed']: sys.exit(1)


if __name__ == '__main__': main()
