#!/usr/bin/env python3
"""Read-only external-v10b CPU pipeline timing; no ROS or motor commands.

Runs the same recorded 900-frame fixture and sensor/command inputs as preflight.
Only the neural parts() call is wrapped in a timer. Localization time comes
from the unmodified upstream driver's existing t_loc measurement. This script
does not create or modify preflight receipts or change admission thresholds.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'trial_tools'))
from trial_profile import checked_cap, digest, make_driver, runtime_digest, verify_bundle


def statistics(values):
    a = np.asarray(values, dtype=float)
    if not len(a):
        return None
    return dict(samples=len(a), median_ms=float(np.median(a)),
                p95_ms=float(np.percentile(a, 95)), maximum_ms=float(a.max()),
                mean_ms=float(a.mean()))


def record(cap=3., paced=True, frames=None, backend=None):
    profile = verify_bundle()
    meta = json.loads((ROOT/'fixtures/qualifying_real_900.json').read_text())
    fixture = ROOT/'fixtures/qualifying_real_900.npz'
    if digest(fixture) != meta['fixture_sha256']:
        raise ValueError('Timing input fixture hash changed')
    driver = make_driver(cap, start_pose=meta['initial_rough_pose'], backend=backend)
    driver.set_enabled(True)
    original = driver.policy.parts
    last_neural_ms = [None]

    def measured_parts(*args, **kwargs):
        began = time.perf_counter()
        try:
            return original(*args, **kwargs)
        finally:
            last_neural_ms[0] = 1000.*(time.perf_counter()-began)

    driver.policy.parts = measured_parts
    rows, selected, first_ms = [], [], None
    with np.load(fixture, allow_pickle=False) as data:
        # npz indexing decompresses the entire array. Load fixture fields before
        # the per-frame timer, exactly as preflight's for-scan iteration does.
        scans = data['scans']
        amin, ainc = float(data['amin']), float(data['ainc'])
        count = len(scans) if frames is None else min(frames, len(scans))
        for i in range(count):
            stamp = 10.+float(data['t'][i])
            driver.on_core(stamp, float(data['erpm'][i]))
            driver.on_steer(stamp, float(data['steering'][i]))
            last_neural_ms[0] = None
            began = time.perf_counter()
            command = driver.on_scan(stamp, scans[i], amin, ainc)
            packet = dict(driver.last)
            json.dumps(packet, allow_nan=False)
            seconds = time.perf_counter()-began
            total_ms = seconds*1000.
            loc_ms = float(packet['t_loc'])*1000.
            neural_ms = last_neural_ms[0]
            if neural_ms is None:
                raise RuntimeError('The expected neural parts() path was not executed')
            other_ms = total_ms-loc_ms-neural_ms
            if other_ms < -.001:
                raise RuntimeError('Inconsistent component timing')
            values = np.asarray([*command, packet['x'], packet['y'], packet['yaw'], packet['quality'], packet['s']])
            if not np.isfinite(values).all():
                raise ValueError('Nonfinite driver result')
            if not (abs(command[0]) <= .48001 and 0 <= command[1] <= cap*
                    profile['vehicle']['erpm_per_mps']/profile['vehicle']['speed_to_erpm_gain']+1e-5):
                raise ValueError('Driver command contract violated')
            selected.append(values.tolist())
            first_ms = total_ms if first_ms is None else first_ms
            rows.append(dict(frame=i, fixture_s=float(data['t'][i]), total_ms=total_ms,
                             localization_ms=loc_ms, neural_ms=neural_ms, other_ms=other_ms,
                             quality=float(packet['quality']), mode=str(packet['mode'])))
            if paced and seconds < .025:
                time.sleep(.025-seconds)
    steady = rows[8:]
    if not steady:
        raise ValueError('Need more than8 frames for steady timing')
    timing = {name:statistics([r[name] for r in steady])
              for name in ('total_ms', 'localization_ms', 'neural_ms', 'other_ms')}
    modes = {}
    for mode in sorted(set(r['mode'] for r in steady)):
        rr = [r for r in steady if r['mode'] == mode]
        modes[mode] = {name:statistics([r[name] for r in rr])
                       for name in ('total_ms', 'localization_ms', 'neural_ms')}
    means = {name:timing[name]['mean_ms'] for name in ('localization_ms', 'neural_ms', 'other_ms')}
    report = dict(
        diagnostic_only=True, creates_preflight_receipt=False, motor_commands_sent=False,
        runtime_digest=runtime_digest(), profile=profile['name'], policy_sha256=profile['model']['policy_sha256'],
        machine=platform.machine(), node=platform.node(), speed_cap_mps=cap,
        backend='numpy_cpu', localization_backend=driver._localization_backend,
        fixture_sha256=meta['fixture_sha256'],
        paced_at_hz=40 if paced else None, frames=len(rows), measured_frames=len(steady), discard_initial=8,
        first_call_ms=first_ms, components=timing, dominant_component_by_mean=max(means, key=means.get),
        component_mean_fractions={k:v/timing['total_ms']['mean_ms'] for k,v in means.items()},
        modes=modes, mode_counts=dict(Counter(r['mode'] for r in steady)),
        over_25ms_frames=sum(r['total_ms'] > 25. for r in steady),
        slowest_frames=sorted(steady, key=lambda r:r['total_ms'], reverse=True)[:12],
        preflight_thresholds_unchanged=dict(p95_ms=profile['control']['timing_p95_ms'],
                                         single_call_ms=profile['control']['maximum_compute_ms']),
        scope='Identical recorded inputs to CarDriver; stage clocks only, not ROS scheduling or changed vehicle trajectories.',
        limitations=[
            'Profiling adds a small timer-wrapper overhead to the neural call.',
            'Localization includes scan conversion, command interpolation and first-use construction inside t_loc.',
            'Other time includes observation building, output conversion and status JSON serialization.',
            'Component percentiles are marginal statistics; their p95 values must not be added.',
            'No inference is made about the Jetson from a laptop result.',
            'This is diagnostic output, never a substitute for a passing live-machine preflight receipt.'])
    return report, selected


def check_parity(cap, profiled):
    """Separate uninstrumented sequence, never interleaved with timing samples."""
    meta = json.loads((ROOT/'fixtures/qualifying_real_900.json').read_text())
    driver = make_driver(cap, start_pose=meta['initial_rough_pose'], backend='numpy')
    driver.set_enabled(True)
    baseline = []
    with np.load(ROOT/'fixtures/qualifying_real_900.npz', allow_pickle=False) as data:
        scans = data['scans']
        amin, ainc = float(data['amin']), float(data['ainc'])
        for i in range(len(profiled)):
            stamp = 10.+float(data['t'][i])
            driver.on_core(stamp, float(data['erpm'][i]))
            driver.on_steer(stamp, float(data['steering'][i]))
            command = driver.on_scan(stamp, scans[i], amin, ainc)
            p = driver.last
            baseline.append([*command, p['x'], p['y'], p['yaw'], p['quality'], p['s']])
    x, y = np.asarray(profiled), np.asarray(baseline)
    difference = float(np.max(abs(x-y)))
    if not np.array_equal(x, y):
        raise RuntimeError('Timing wrapper changed recorded outputs or poses; max error=%g' % difference)
    return dict(frames=len(x), commands_pose_quality_phase_bit_exact=True, maximum_absolute_error=difference)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cap', type=checked_cap, default=3.)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--unpaced', action='store_true')
    parser.add_argument('--parity', action='store_true')
    parser.add_argument('--backend', choices=['numpy', 'native_wallmap'],
                        help='Diagnostic-only localization override; no live profile changes')
    args = parser.parse_args()
    report, outputs = record(args.cap, paced=not args.unpaced, backend=args.backend)
    if args.parity:
        report['separate_recorded_input_parity'] = check_parity(args.cap, outputs)
    args.output.expanduser().parent.mkdir(parents=True, exist_ok=True)
    args.output.expanduser().write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    console = {k:report[k] for k in ('diagnostic_only', 'backend', 'localization_backend', 'paced_at_hz', 'frames',
               'measured_frames', 'components', 'dominant_component_by_mean', 'mode_counts')}
    if 'separate_recorded_input_parity' in report:
        console['separate_recorded_input_parity'] = report['separate_recorded_input_parity']
    print(json.dumps(console, indent=2, allow_nan=False), flush=True)
    print('Report:', args.output.expanduser(), flush=True)


if __name__ == '__main__':
    main()
