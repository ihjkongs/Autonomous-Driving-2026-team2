#!/usr/bin/env python3
"""Check the frozen Model24 artifact and runtime on this computer; never use ROS or motors."""
import argparse
import hashlib
import json
import platform
from pathlib import Path
import sys
import time

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.standalone_policy import StandalonePolicy

POLICY = ROOT / ('src/f1tenth/results/imitation/'
    '24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real/driving_policy.ts')
EXPECTED_SHA256 = 'c4bca85e80249821a9f484ec0df7693b17c1887d576d3b2f9c947ed9faaa1063'


def check(cap=6.0, variant='original'):
    if not np.isfinite(cap) or not 0 < cap <= 8:
        raise ValueError('speed cap must be in (0, 8] m/s')
    policy = POLICY
    expected_sha = EXPECTED_SHA256
    deceleration = 4.0
    if variant in ('decel6', 'straight', 'straight35'):
        suffix = {'decel6': 'decel6', 'straight': 'decel6_straight',
                  'straight35': 'decel6_straight35'}[variant]
        policy = POLICY.with_name('driving_policy_'+suffix+'.ts')
        manifest = json.loads(POLICY.with_name('deployment_'+suffix+'.json').read_text())
        if manifest['original_policy_sha256'] != EXPECTED_SHA256:
            raise ValueError('Wrong experiment parent')
        expected_sha = manifest['policy_sha256']
        deceleration = 6.0
    elif variant != 'original':
        raise ValueError('Unknown Model24 experiment')
    digest = hashlib.sha256(policy.read_bytes()).hexdigest()
    if digest != expected_sha:
        raise ValueError('Model24 SHA-256 mismatch; do not substitute another policy')
    torch.set_num_threads(1)
    devices = ['cpu'] + (['cuda:0'] if torch.cuda.is_available() else [])
    runners = [StandalonePolicy(policy, device) for device in devices]
    meta = runners[0].metadata
    if meta.get('model_number') != 24 or meta.get('lidar_spatial_branches') != [1080, 270]:
        raise ValueError('Wrong model metadata')
    if meta.get('active_clearance_distance_feature_coefficients') is not False:
        raise ValueError('Model24 refinement differs from the frozen selection')
    if variant == 'decel6' and meta.get('experiment') != 'model24_decel6':
        raise ValueError('Wrong experiment metadata')
    if variant in ('straight', 'straight35'):
        expected_attenuation = .35 if variant == 'straight35' else .2
        if (meta.get('experiment') != 'model24_decel6_straight' or
                meta.get('straight_steering', {}).get('attenuation') != expected_attenuation or
                meta['straight_steering']['time_constant_s'] != .04):
            raise ValueError('Wrong straight experiment metadata')
    expected_rates = dict(steering_radps=3.5, acceleration_mps2=3.0, deceleration_mps2=deceleration)
    if meta.get('internal_command_rates') != expected_rates:
        raise ValueError('Unexpected embedded command limits')
    axis = np.linspace(-2.35, 2.35, 1080, dtype=np.float32)
    previous = np.zeros(2)
    now = 100.0
    timings = [[] for _ in runners]
    max_error = 0.0
    for i in range(40):
        dt = [.025, .02, .03][i % 3]
        now += dt
        # Synthetic input tests loading and the interface, not driving quality.
        scan = (3.0 + .4*np.cos(axis + i*.01)).astype(np.float32)
        outputs = []
        for j, runner in enumerate(runners):
            started = time.perf_counter()
            output = np.asarray(runner.predict(scan, now))
            timings[j].append(1000*(time.perf_counter()-started))
            output[1] = min(cap, output[1])
            runner.record_command(*output)
            outputs.append(output)
        command = outputs[0]
        change = command-previous
        if (not np.isfinite(command).all() or abs(command[0]) > .48001
                or not 0 <= command[1] <= cap+1e-5):
            raise ValueError('Output range check failed')
        if abs(change[0]) > 3.5*dt+1e-5 or change[1] > 3*dt+1e-5 or -change[1] > deceleration*dt+1e-5:
            raise ValueError('Command/dt state feedback check failed')
        if len(outputs) > 1:
            max_error = max(max_error, float(abs(outputs[0]-outputs[1]).max()))
        previous = command
    if max_error > .001:
        raise ValueError('CPU/CUDA outputs differ by more than 1e-3')
    for runner in runners:
        runner.reset()
        first = np.asarray(runner.predict(scan, 500.0))
        runner.predict(scan, 500.025)
        if not np.allclose(runner.predict(scan, 500.4), first, atol=1e-6, rtol=0):
            raise ValueError('Stale scan reset failed')
        try:
            runner.predict(np.full(1080, np.nan, np.float32), 501.0)
        except ValueError:
            pass
        else:
            raise ValueError('Invalid scan accepted')
        if not np.allclose(runner.predict(scan, 502.0), first, atol=1e-6, rtol=0):
            raise ValueError('Invalid scan reset failed')
    return dict(model_number=24, variant=variant, policy_sha256=digest, torch=torch.__version__,
        machine=platform.machine(), host=platform.node(),
        cuda_device=torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        cuda_available=torch.cuda.is_available(), tested_devices=devices,
        speed_cap_mps=cap, frames=4, raw_rays_per_frame=1080,
        spatial_branches=[1080, 270], embedded_rates=expected_rates,
        cpu_cuda_max_abs_error=max_error,
        startup_checks={d: r.startup_stats for d, r in zip(devices, runners)},
        inference_p95_ms={d:float(np.percentile(t[5:],95)) for d,t in zip(devices,timings)},
        synthetic_input_only=True, physical_vehicle_validated=False,
        scope='artifact/interface/timing smoke test; not a collision-avoidance test', passed=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--speed-cap', type=float, default=6.0)
    parser.add_argument('--variant', choices=['original', 'decel6', 'straight', 'straight35'], default='original')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    report = check(args.speed_cap, args.variant)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text+'\n')
    print(text)
    print('Model24 로딩·명령 상태·초기화 검사 통과. 실차 주행 성공을 뜻하지는 않습니다.')


if __name__ == '__main__':
    main()
