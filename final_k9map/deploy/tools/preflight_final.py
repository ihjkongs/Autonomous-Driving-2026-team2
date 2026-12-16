#!/usr/bin/env python3
"""Final-map model check (copied from k9_trial/tools/preflight.py): runtime identity, model metadata and output limits on the
K9 recorded inputs against the model's own metadata limits recorded at freeze (a new model has no recorded reference output, so no
parity), close-range stop self-test, 40 Hz paced timing
of LaserScan resampling + model + close-range stop. Never starts ROS or motor publishers."""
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

from final_profile import TRIAL, checked_cap, verify_files, runtime_digest, check_vehicle, add_stack, release
add_stack()
from f1tenth_stack.standalone_policy import StandalonePolicy   # noqa: E402
from f1tenth_stack.policy_input import scan_to_observation      # noqa: E402
from closestop_assist import CloseStopAssist                    # noqa: E402


def host():
    return dict(hostname=platform.node(), machine=platform.machine(), torch=torch.__version__)


def verify_receipt(path, cap, label, closestop):
    value = json.loads(Path(path).read_text())
    if (not value.get('passed') or value.get('runtime_digest') != runtime_digest(label) or value.get('model') != label
            or value.get('closestop') != closestop or value.get('cap_mps') != cap or value.get('host') != host()
            or not 0 <= time.time() - value.get('created_unix', 0) <= 12 * 3600):
        raise ValueError('No matching passed final-model check from this host/runtime/model/cap in the last 12 hours')
    return value


def closestop_selftest():
    """synthetic scans at the policy beam angles (real-car bumper 0.22 m ahead of the LiDAR)."""
    def step(X, scan, steer, v):
        X.update(scan, steer, v, 0.); return X.blocked
    A = CloseStopAssist(lambda: 1.0); ang = A.CS.ANG; out = {}
    car = np.full(1080, 8., np.float32); m = np.abs(np.arctan2(.12, .62)) >= np.abs(ang); car[m] = .62 / np.cos(ang[m])   # rear 0.40 m ahead of bumper
    seq = [step(A, car, 0., 1.0) for _ in range(4)]
    out['car_0.40m_straight_v1'] = seq
    if seq != [False, False, True, True]: raise ValueError('close-stop self-test: car ahead not stopped after 3 frames: %s' % seq)
    rel = [step(A, np.full(1080, 8., np.float32), 0., 1.0) for _ in range(9)]
    out['release_frames'] = rel
    if rel[-1] or not rel[0]: raise ValueError('close-stop self-test: release after 8 empty frames failed: %s' % rel)
    B = CloseStopAssist(lambda: 3.0)
    fast = [step(B, car, 0., 3.0) for _ in range(4)]
    out['car_0.40m_v3_gate'] = fast
    if any(fast): raise ValueError('close-stop self-test: engaged above 2 m/s')
    C = CloseStopAssist(lambda: 1.0); wall = np.full(1080, 8., np.float32); mm = np.abs(ang) < 1.0; wall[mm] = .7 / np.cos(ang[mm])
    turn = [step(C, wall, .45, 1.0) for _ in range(4)]
    out['wall_0.48m_steer_0.45'] = turn
    if any(turn): raise ValueError('close-stop self-test: wall outside the steering arc stopped the car')
    D = CloseStopAssist(lambda: 1.0); side = np.full(1080, 8., np.float32); ms = (ang > np.radians(51)) & (ang < np.radians(60)); side[ms] = .70
    hp = [step(D, side, .44, 1.0) for _ in range(6)]   # hairpin side wall 0.70 m away at 51-60 deg (R16 cap 5/8 false stops)
    out['side_wall_51_60deg_steer_0.44'] = hp
    if any(hp): raise ValueError('close-stop self-test: hairpin side wall stopped the car (fov %s)' % D.params['fov_deg'])
    out['params'] = A.params
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model', default=None)
    p.add_argument('--cap', type=checked_cap, default=3.)
    p.add_argument('--closestop', choices=['on', 'off'], default='on')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--receipt-only', action='store_true')
    a = p.parse_args()
    label, policy, sha = verify_files(a.model)
    reg = release()['models'][label]
    check_vehicle(yaml.safe_load((TRIAL / 'configs/vesc.yaml').read_text())['/**']['ros__parameters'])
    if a.receipt_only:
        verify_receipt(a.output, a.cap, label, a.closestop)
        print('Current-host final-model receipt verified; no motor commands sent.')
        return
    torch.set_num_threads(1)
    report = dict(passed=False, profile='final_out', model=label, policy_file=str(policy), policy_sha256=sha, closestop=a.closestop,
                  cap_mps=a.cap, requested_device='cpu', selected_device='cpu', host=host(),
                  created_at=datetime.now(timezone.utc).isoformat(), created_unix=time.time(), runtime_digest=runtime_digest(label),
                  physical_vehicle_validated=False,
                  scope='Runtime identity, model metadata/limits on K9 recorded inputs, close-stop self-test and 40Hz timing; no motor commands.')
    try:
        ex = {'metadata.json': ''}; torch.jit.load(str(policy), map_location='cpu', _extra_files=ex); meta = json.loads(ex['metadata.json'])
        report['metadata'] = dict(max_speed=meta.get('max_speed'), min_speed=meta.get('min_speed'), max_steer=meta.get('max_steer'))
        for k in ('max_speed', 'min_speed', 'max_steer'):
            if meta.get(k) != reg.get(k): raise ValueError('model metadata %s %r != registered %r' % (k, meta.get(k), reg.get(k)))
        fixture = np.load(TRIAL / 'reference/recorded_fixture.npz', allow_pickle=False)
        observations = fixture['observations']
        runtime = StandalonePolicy(policy, 'cpu')
        report['startup'] = runtime.startup_stats
        if runtime.recurrent or runtime.frames != 4: raise ValueError('Expected a stateless four-frame model')
        actual = np.array([runtime._infer(obs) for obs in observations])
        report['outputs'] = dict(steer_absmax=float(np.abs(actual[:, 0]).max()), speed_min=float(actual[:, 1].min()), speed_max=float(actual[:, 1].max()),
                                 n=int(len(actual)))
        if (report['outputs']['steer_absmax'] > reg['max_steer'] + 1e-6 or report['outputs']['speed_min'] < reg['min_speed'] - 1e-6
                or report['outputs']['speed_max'] > reg['max_speed'] + 1e-6):
            raise ValueError('model output outside its metadata limits (steer %.2f, speed [%.2f, %.2f])' % (reg['max_steer'], reg['min_speed'], reg['max_speed']))
        report['closestop_selftest'] = closestop_selftest() if a.closestop == 'on' else 'off'
        A = CloseStopAssist(lambda: 1.0)
        elapsed = []
        for i in range(160):
            tick = time.perf_counter()
            j = i % len(observations)
            obs1 = scan_to_observation(fixture['raw_scans'][j], *fixture['scan_metadata'])
            runtime._infer(observations[j])
            if a.closestop == 'on': A.update(obs1, 0.1, 1.0, 0.)
            elapsed.append(1000 * (time.perf_counter() - tick))
            time.sleep(max(0., .025 - (time.perf_counter() - tick)))
        values = np.asarray(elapsed[8:])
        report['timing'] = dict(samples=len(values), discarded=8, period_ms=25., budget_ms=25.,
                                median_ms=float(np.median(values)), p95_ms=float(np.percentile(values, 95)),
                                maximum_ms=float(values.max()), over_budget_fraction=float((values > 25).mean()),
                                includes='LaserScan resampling + four-frame model forward + close-range stop; excludes ROS scheduling')
        if report['timing']['p95_ms'] > 25.:
            raise ValueError('timing p95 %.2fms exceeds 25ms' % report['timing']['p95_ms'])
        report['passed'] = True
    except Exception as exc:
        report['failure'] = str(exc)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print('Report:', a.output)
    if not report['passed']: sys.exit(1)


if __name__ == '__main__': main()
