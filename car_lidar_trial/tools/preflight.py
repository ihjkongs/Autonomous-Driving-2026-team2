"""Recorded-input CarDriver and serialization timing; no ROS, simulation or motor commands."""
import argparse
import json
import platform
import time
from pathlib import Path
import numpy as np
from model_profile import Profile, UPSTREAM, checked_cap, prediction_packet, scan_array


def boot_id():
    path = Path('/proc/sys/kernel/random/boot_id')
    return path.read_text().strip() if path.exists() else 'unknown'


def check(profile, cap, paced=True):
    p = profile.verify()
    driver = profile.make_driver(cap)
    driver.set_enabled(True)
    durations, speeds, steering = [], [], []
    gate_uses = gate_stops = 0
    with np.load(UPSTREAM/'racing/bench_scans_1207.npz', allow_pickle=False) as d:
        core, commands, scans, stamps = d['core'], d['cmd'], d['ranges'], d['scan_t']
        amin, ainc = float(d['amin']), float(d['ainc'])
        ic = ia = 0
        for i, t in enumerate(stamps):
            while ic < len(core) and core[ic, 0] <= t:
                driver.on_core(*core[ic]); ic += 1
            while ia < len(commands) and commands[ia, 0] <= t:
                driver.on_steer(*commands[ia]); ia += 1
            began = time.perf_counter()
            scan = scan_array(scans[i], amin, ainc)
            s, c = driver.on_scan(float(t), scan, amin, ainc)
            packet = prediction_packet(driver, i+1, t, s, c, cap)
            packet['compute_ms'] = 1000*(time.perf_counter()-began)
            json.dumps(packet, allow_nan=False)
            elapsed = time.perf_counter()-began
            if (not np.isfinite([s, c]).all() or abs(s) > .480001 or not 0 <= c <= cap+1e-5
                    or abs(c-driver.last['v_target']) > 1e-5 or driver.loc is not None):
                raise ValueError('Invalid LiDAR-only/calibrated command contract')
            durations.append(1000*elapsed)
            speeds.append(c); steering.append(s)
            gate_uses += packet['gate_use']; gate_stops += packet['gate_stop']
            if paced and elapsed < .025:
                time.sleep(.025-elapsed)
    driver.set_enabled(False)
    stopped = driver.on_scan(float(t)+.025, scan, amin, ainc)
    if stopped != (0., 0.):
        raise ValueError('Disabled driver produced a nonzero command')
    values = np.asarray(durations[8:])
    return dict(passed=bool(np.percentile(values, 95) <= p['control']['timing_p95_ms']
                           and values.max() <= p['control']['maximum_compute_ms']),
        profile=p['name'], solo=profile.solo, gate=profile.gate,
        machine=platform.machine(), node=platform.node(), boot_id=boot_id(), created_unix=time.time(),
        speed_cap_mps=cap, backend='numpy_cpu', observation_dim=177, localization_used=False,
        runtime_digest=profile.runtime_digest(), model=p['model'], vehicle=p['vehicle'],
        frames=len(durations), measured_calls=len(values), discard_initial=8,
        timing=dict(paced_at_hz=40 if paced else None, p50_ms=float(np.median(values)),
                    p95_ms=float(np.percentile(values, 95)), p99_ms=float(np.percentile(values, 99)),
                    max_ms=float(values.max()), first_call_ms=durations[0], budget_ms=25.),
        output=dict(min_speed=float(min(speeds)), max_speed=float(max(speeds)),
                    max_abs_steer=float(max(abs(x) for x in steering)), disabled_command=list(stopped),
                    gate_use_frames=gate_uses, gate_stop_frames=gate_stops),
        physical_vehicle_validated=False, simulation_rollout_performed=False,
        scope='Fixed recorded LiDAR/core/steering open-loop replay only; no ROS scheduling or changed trajectory')


def validate_receipt(path, profile, cap):
    r = json.loads(Path(path).read_text())
    if (not r.get('passed') or r.get('runtime_digest') != profile.runtime_digest()
            or r.get('node') != platform.node() or r.get('machine') != platform.machine()
            or platform.machine() != 'aarch64' or r.get('boot_id') != boot_id()
            or not 0 <= time.time()-r.get('created_unix', 0) < 6*3600
            or r.get('solo') != profile.solo or r.get('gate') != profile.gate
            or r.get('timing', {}).get('paced_at_hz') != 40
            or r.get('timing', {}).get('budget_ms') != 25.
            or abs(r.get('speed_cap_mps', -1)-cap) > 1e-6):
        raise ValueError('Run current40Hz check on this Jetson at the selected cap/solo/gate after build')
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cap', type=checked_cap, default=3.)
    ap.add_argument('--solo', default='it0650'); ap.add_argument('--gate', default='off')
    ap.add_argument('--output', type=Path)
    ap.add_argument('--unpaced', action='store_true')
    ap.add_argument('--receipt-only', action='store_true')
    a = ap.parse_args(); profile = Profile(a.solo, a.gate)
    output = a.output or profile.receipt(a.cap)
    if a.receipt_only:
        validate_receipt(output, profile, a.cap)
        print('Current Jetson preflight receipt verified'); return
    report = dict(passed=False, physical_vehicle_validated=False)
    try:
        report = check(profile, a.cap, paced=not a.unpaced)
    except Exception as exc:
        report['error'] = str(exc)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps(report, indent=2, allow_nan=False), flush=True)
    if not report['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
