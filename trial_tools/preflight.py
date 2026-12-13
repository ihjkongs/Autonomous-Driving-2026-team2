#!/usr/bin/env python3
"""Run the unmodified external pipeline on recorded inputs; never sends commands."""
import argparse
import json
import platform
import time
from pathlib import Path
import numpy as np
from trial_profile import ROOT, checked_cap, digest, localization_backend, make_driver, runtime_digest, verify_bundle


def validate_native_fixture(cap):
    """Compare every accelerated primitive against NumPy before timing starts."""
    from native_wallmap import validate_build
    build = validate_build()
    meta = json.loads((ROOT/'fixtures/qualifying_real_900.json').read_text())
    fixture = ROOT/'fixtures/qualifying_real_900.npz'
    if digest(fixture) != meta['fixture_sha256']:
        raise ValueError('Real-input validation fixture changed')
    driver = make_driver(cap, start_pose=meta['initial_rough_pose'], verify_native=True)
    driver.set_enabled(True)
    print('Native localization: validating every score/lookup/grid/refinement against NumPy on900 recorded frames (no motor commands).', flush=True)
    with np.load(fixture, allow_pickle=False) as data:
        scans, amin, ainc = data['scans'], float(data['amin']), float(data['ainc'])
        for i, scan in enumerate(scans):
            stamp = 10.+float(data['t'][i])
            driver.on_core(stamp, float(data['erpm'][i]))
            driver.on_steer(stamp, float(data['steering'][i]))
            driver.on_scan(stamp, scan, amin, ainc)
            if (i+1) % 300 == 0:
                print('Native/NumPy primitive parity: %d/900 frames' % (i+1), flush=True)
    counts = dict(driver._native_verified_calls)
    if any(counts[k] <= 0 for k in ('score', 'lookup', 'grids', 'refine')):
        raise ValueError('Native primitive validation did not cover all paths')
    return dict(frames=len(scans), all_checked_values_bit_exact=True, checked_calls=counts,
                library_sha256=build['library_sha256'], validation_interleaved_with_timing=False)


def check(cap, paced=True):
    p = verify_bundle()
    meta = json.loads((ROOT/'fixtures/qualifying_real_900.json').read_text())
    fixture = ROOT/'fixtures/qualifying_real_900.npz'
    if digest(fixture) != meta['fixture_sha256']:
        raise ValueError('Real-input timing fixture changed')
    native_validation = validate_native_fixture(cap) if localization_backend() == 'native_wallmap' else None
    print('Timing a fresh driver separately at40Hz; p95 limit25ms.', flush=True)
    driver = make_driver(cap, start_pose=meta['initial_rough_pose'])
    driver.set_enabled(True)
    durations, outputs, qualities = [], [], []
    with np.load(fixture, allow_pickle=False) as d:
        for i, scan in enumerate(d['scans']):
            t = 10.+float(d['t'][i])
            driver.on_core(t, float(d['erpm'][i]))
            driver.on_steer(t, float(d['steering'][i]))
            began = time.perf_counter()
            steer, command = driver.on_scan(t, scan, float(d['amin']), float(d['ainc']))
            packet = dict(driver.last)
            json.dumps(packet, allow_nan=False)
            elapsed = time.perf_counter()-began
            durations.append(1000*elapsed)
            if (not np.isfinite([steer, command]).all() or abs(steer) > .48001 or command < 0 or
                    command > cap*p['vehicle']['erpm_per_mps']/p['vehicle']['speed_to_erpm_gain']+1e-5):
                raise ValueError('Pipeline violated its command contract')
            outputs.append([steer, command]); qualities.append(packet['quality'])
            if paced and elapsed < .025:
                time.sleep(.025-elapsed)
    elapsed = np.asarray(durations[8:])
    p95 = float(np.percentile(elapsed, 95))
    return dict(passed=p95 <= p['control']['timing_p95_ms'] and max(durations[8:]) <= p['control']['maximum_compute_ms'],
                profile=p['name'], machine=platform.machine(), node=platform.node(), speed_cap_mps=cap,
                backend='numpy_cpu', localization_backend=localization_backend(),
                native_validation=native_validation,
                runtime_digest=runtime_digest(), policy_sha256=p['model']['policy_sha256'],
                frames=len(durations), measured_calls=len(elapsed), discard_initial=8,
                timing=dict(paced_at_hz=40 if paced else None, p50_ms=float(np.median(elapsed)),
                            p95_ms=p95, max_ms=float(max(elapsed)), first_call_ms=durations[0], budget_ms=25.),
                quality=dict(median=float(np.median(qualities)), minimum=float(min(qualities))),
                vehicle=p['vehicle'], physical_vehicle_validated=False,
                scope='Fixed recorded LiDAR/core/steering inputs through the real CarDriver; no changed trajectory, no ROS scheduling or motor commands')


def validate_receipt(path, cap):
    report = json.loads(Path(path).read_text())
    if (not report.get('passed') or report.get('runtime_digest') != runtime_digest() or
            report.get('machine') != platform.machine() or report.get('node') != platform.node() or
            report.get('timing', {}).get('paced_at_hz') != 40 or
            report.get('timing', {}).get('budget_ms') != 25. or
            abs(report.get('speed_cap_mps', -1)-cap) > 1e-6):
        raise ValueError('Run check at this speed on this Jetson after the latest update; receipt is absent or stale')
    if localization_backend() == 'native_wallmap':
        from native_wallmap import validate_build
        proof = report.get('native_validation') or {}
        if (report.get('localization_backend') != 'native_wallmap'
                or proof.get('frames') != 900 or not proof.get('all_checked_values_bit_exact')
                or proof.get('validation_interleaved_with_timing') is not False
                or proof.get('library_sha256') != validate_build()['library_sha256']
                or any(proof.get('checked_calls', {}).get(k, 0) <= 0 for k in ('score', 'lookup', 'grids', 'refine'))):
            raise ValueError('Native localization requires current-device exact-value validation before driving')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cap', type=checked_cap, default=3.)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--unpaced', action='store_true')
    parser.add_argument('--receipt-only', action='store_true')
    a = parser.parse_args()
    if a.receipt_only:
        validate_receipt(a.output, a.cap)
        print('Current-machine preflight receipt verified')
        return
    report = dict(passed=False, physical_vehicle_validated=False)
    try:
        report = check(a.cap, paced=not a.unpaced)
    except Exception as exc:
        report['error'] = str(exc)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps(report, indent=2, allow_nan=False), flush=True)
    if not report['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
