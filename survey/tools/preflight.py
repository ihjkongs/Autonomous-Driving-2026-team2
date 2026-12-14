"""Original Model5 recorded-input timing only; no ROS or motor publishers."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.standalone_policy import StandalonePolicy
from f1tenth_stack.policy_input import scan_to_observation
from f1tenth_stack.left_turn_assist import LeftTurnAssist
from f1tenth_stack.speed_limiter import SpeedLimiter


def identities():
    ref = json.loads((ROOT/'survey/reference/original_session.json').read_text())
    hashes = {}
    for name, expected in ref['hashes'].items():
        actual = hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError('Original survey file differs: '+name)
        hashes[name] = actual
    hashes['survey/reference/scans.npz'] = hashlib.sha256(
        (ROOT/'survey/reference/scans.npz').read_bytes()).hexdigest()
    return hashes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--receipt-only', action='store_true')
    args = parser.parse_args()
    hashes = identities()
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    receipt = ROOT/'survey/local/preflight.json'
    if args.receipt_only:
        r = json.loads(receipt.read_text())
        if not (r['passed'] and r['hashes'] == hashes and r['boot_id'] == boot
                and r['host'] == platform.node() and 0 <= time.time()-r['created_unix'] < 3600):
            raise SystemExit('Run bash survey/run.sh check again on this Jetson.')
        print('Current-boot original survey timing receipt verified.')
        return
    receipt.parent.mkdir(parents=True, exist_ok=True)
    report = dict(passed=False, profile='model5_mapping_v1_reproduction', hashes=hashes,
                  host=platform.node(), boot_id=boot, created_unix=time.time(),
                  physical_vehicle_validated=False, simulation_rollout_performed=False,
                  scope='Recorded LiDAR preprocessing, policy, original assist and command limiter timing only; no motor commands')
    try:
        if not torch.cuda.is_available():
            raise ValueError('Original mapping used cuda:0; CUDA is unavailable.')
        report.update(device='cuda:0', torch=torch.__version__, gpu=torch.cuda.get_device_name(0))
        policy = ROOT/'src/f1tenth/results/imitation/5_bc_cnn_6mps_dagger_avgpool4_270pts/sim2real/driving_policy.ts'
        runtime = StandalonePolicy(policy, 'cuda:0')
        z = dict(np.load(ROOT/'survey/reference/scans.npz'))
        assist, limiter = LeftTurnAssist(), SpeedLimiter(1., 3.)
        elapsed = []
        for i in range(136):
            tick = time.monotonic()
            obs = scan_to_observation(z['ranges'][i % len(z['ranges'])],
                float(z['angle_min']), float(z['angle_increment']),
                float(z['range_min']), float(z['range_max']))
            steer, speed = runtime.predict(obs, tick)
            _, target = assist.update(obs, steer, min(speed, 1.5), time.monotonic())
            limiter.update(target, time.monotonic())
            duration = time.monotonic()-tick
            if i >= 8:
                elapsed.append(duration*1000)
            time.sleep(max(0., .025-duration))
        report['timing'] = dict(calls=128, discard_initial=8, input_period_ms=25.,
            median_ms=float(np.median(elapsed)), p95_ms=float(np.percentile(elapsed, 95)),
            max_ms=float(max(elapsed)), budget_ms=25.)
        report['passed'] = bool(report['timing']['p95_ms'] <= 25. and max(elapsed) < 200.)
        if not report['passed']:
            report['failure'] = 'inference_budget_exceeded'
    except Exception as exc:
        report['error'] = str(exc)
    receipt.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))
    print('Report:', receipt)
    if not report['passed']:
        raise SystemExit('Survey preflight failed; inspect the report before launch.')


if __name__ == '__main__':
    main()
