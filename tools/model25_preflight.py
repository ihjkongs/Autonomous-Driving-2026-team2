#!/usr/bin/env python3
"""Model25 artifact, causal replay and CPU/CUDA checks. Sends no ROS commands."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time

for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[variable] = '1'

import numpy as np
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.mapped_route import MappedPolicy, sha
from f1tenth_stack.standalone_policy import StandalonePolicy
DIRECTORY = ROOT/'src/f1tenth/results/imitation/25_map_segment_hybrid_model24_1080_270_8mps_4frames'


def verify():
    manifest = json.loads((DIRECTORY/'deployment.json').read_text())
    for name, digest in manifest['files_sha256'].items():
        if sha(ROOT/name) != digest:
            raise ValueError('Model25 release file changed: '+name)
    if sha(ROOT/manifest['base_policy']) != manifest['base_policy_sha256']:
        raise ValueError('Model24 parent policy hash mismatch')
    if sha(DIRECTORY/'profile.yaml') != manifest['profile_sha256']:
        raise ValueError('Model25 profile hash mismatch')
    cfg = yaml.safe_load((ROOT/'src/f1tenth_ros/f1tenth_stack/config/vesc.yaml').read_text())['/**']['ros__parameters']
    for key, expected in manifest['expected_vehicle_calibration'].items():
        if type(cfg[key]) is not float or abs(cfg[key]-expected) > 1e-6:
            raise ValueError('%s=%r; this experiment requires %.6f (YAML double)' % (key, cfg[key], expected))
    return manifest


def check(cap):
    if not np.isfinite(cap) or not 0 < cap <= 8:
        raise ValueError('Command cap must be in (0,8]')
    manifest = verify()
    fixture = np.load(DIRECTORY/'preflight_scans.npz')
    torch.set_num_threads(1)
    devices = ['cpu']+(['cuda:0'] if torch.cuda.is_available() else [])
    outputs = []; timings = {}; quality = {}
    for device in devices:
        base = StandalonePolicy(ROOT/manifest['base_policy'], device)
        runner = MappedPolicy(base, DIRECTORY/'profile.yaml', ROOT, cap, 'shadow')
        runner.initialize(fixture['initial_pose'], 100.)
        selected = []; elapsed = []; valid = []
        for k, (raw, t) in enumerate(zip(fixture['ranges'], fixture['times'])):
            now = 100.+float(t)
            runner.ingest_raw(raw.astype(float), float(fixture['angle_min']),
                              float(fixture['angle_increment']), float(fixture['time_increment']))
            if 'wheel_speed' in fixture:
                runner.localizer.motion.wheel = (now, float(fixture['wheel_speed'][k]))
            from f1tenth_stack.policy_input import scan_to_observation
            scan = scan_to_observation(raw.astype(float), float(fixture['angle_min']),
                                      float(fixture['angle_increment']), .019, 30.)
            started = time.perf_counter(); action = runner.predict(scan, now)
            elapsed.append(1000*(time.perf_counter()-started))
            if not np.isfinite(action).all() or abs(action[0]) > .48001 or not 0 <= action[1] <= cap:
                raise ValueError('Invalid shadow output')
            selected.append(action)
            # A recorded command is feedback, not a future pose/scan.
            actual = fixture['commands'][k] if 'commands' in fixture else action
            runner.record_command(*actual)
            valid.append(runner.status['localization']['valid'])
        runner.reset()
        if runner.status['selected'] != [0., 0.]:
            raise ValueError('Stop did not clear the selected-command display')
        outputs.append(np.asarray(selected)); quality[device] = float(np.mean(valid))
        timings[device] = dict(p95_ms=float(np.percentile(elapsed, 95)), max_ms=float(max(elapsed)))
        if max(elapsed) >= 200.:
            raise ValueError('Combined policy/localization exceeds the 200 ms scan timeout')
    error = float(np.max(abs(outputs[0]-outputs[-1])))
    if error > .001:
        raise ValueError('CPU/CUDA action mismatch exceeds 1e-3')
    return dict(model_number=25, passed=True, scope='artifact/interface and recorded-scan timing; not a driving qualification',
        torch=torch.__version__, host=platform.node(), devices=devices, cap=cap,
        timing=timings, cpu_cuda_max_abs_error=error, short_fixture_tracking_valid_fraction=quality,
        active_drive_qualified=manifest['active_drive_qualified'], physical_vehicle_validated=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--speed-cap', type=float, default=6.)
    p.add_argument('--files-only', action='store_true')
    p.add_argument('--output', type=Path)
    args = p.parse_args()
    result = dict(files_verified=True, active_drive_qualified=verify()['active_drive_qualified']) if args.files_only else check(args.speed_cap)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True); args.output.write_text(text+'\n')
    print(text)


if __name__ == '__main__':
    main()
