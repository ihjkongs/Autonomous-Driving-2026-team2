"""Non-driving A/B audit of the exact pre/post CPU/GPU-change policy runners.

Loads both runners from Git without checkout or importing ROS. Same policy,
fixture, command feedback, device and 40Hz input pacing; ABBA order. Does not
measure the ROS executor, DDS, camera/LiDAR hardware or physical vehicle safety.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import time
import types

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
RUNNER = 'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/standalone_policy.py'
POLICY_DIR = ROOT/'src/f1tenth/results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real'


def git_source(revision, path=RUNNER):
    return subprocess.check_output(['git', 'show', revision+':'+path], cwd=ROOT).decode()


def load_runner(revision):
    source = git_source(revision)
    module = types.ModuleType('runtime_audit_'+revision)
    module.__file__ = str(ROOT/RUNNER)
    exec(compile(source, '<git:'+revision+':'+RUNNER+'>', 'exec'), module.__dict__)
    return module.StandalonePolicy, hashlib.sha256(source.encode()).hexdigest()


def run_sequence(runner, scans, cap, pace=True):
    runner.reset()
    elapsed, commands = [], []
    now = 10.
    for i, scan in enumerate(scans):
        now += [.025, .02, .03][i % 3]
        start = time.perf_counter()
        action = np.asarray(runner.predict(scan, now))
        action[1] = min(action[1], cap)
        runner.record_command(*action)
        elapsed.append(1000*(time.perf_counter()-start))
        commands.append(action.copy())
        if pace:
            remaining = .025-(time.perf_counter()-start)
            if remaining>0:
                time.sleep(remaining)
    values = np.asarray(elapsed[8:])
    return dict(measured_calls=len(elapsed), discarded_calls=8,
                median_ms=float(np.median(values)), p95_ms=float(np.quantile(values, .95)),
                maximum_ms=float(values.max()), over_25ms_fraction=float(np.mean(values>25.))), np.asarray(commands)


def operator_counts(runner, scans, cap):
    runner.reset()
    for i in range(12):
        action = runner.predict(scans[i % len(scans)], 20.+i*.025)
        runner.record_command(action[0], min(action[1], cap))
    with torch.profiler.profile(activities=[torch.profiler.ProfilerActivity.CPU]) as prof:
        action = runner.predict(scans[12 % len(scans)], 20.3)
        runner.record_command(action[0], min(action[1], cap))
    return {x.key:int(x.count) for x in prof.key_averages()
            if x.key.startswith('aten::') or x.key.startswith('cuda')}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--old', default='502b628')
    p.add_argument('--new', default='7f5ce87')
    p.add_argument('--device', choices=['cpu', 'cuda:0'], default='cuda:0')
    p.add_argument('--cap', type=float, default=6.)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--no-profile', action='store_true')
    args = p.parse_args()
    if not 0<args.cap<=8:
        raise ValueError('cap must be in (0,8]')
    torch.set_num_threads(1)
    sources = [load_runner(v) for v in [args.old, args.new]]
    policy = POLICY_DIR/'driving_policy_exit_release.ts'
    fixture = POLICY_DIR/'preflight_exit_scans.npz'
    if hashlib.sha256(policy.read_bytes()).hexdigest()!='4e389ebf9ce19b8d012f124bb5641d3e07c1a1cf7b15b885ec35486c69ddbde4':
        raise ValueError('Wrong original Model24 policy')
    scans = np.load(fixture)['scans'].astype(np.float32)
    trials = []
    first = None
    maximum_error = 0.
    for order, index in enumerate([0, 1, 1, 0]):
        version = [args.old, args.new][index]
        print('Non-driving A/B %d/4: %s device=%s'%(order+1, version, args.device), flush=True)
        runner = sources[index][0](policy, args.device)
        timing, output = run_sequence(runner, scans, args.cap)
        if first is None:
            first = output
        maximum_error = max(maximum_error, float(abs(first-output).max()))
        timing.update(revision=version, order=order+1, startup=runner.startup_stats)
        trials.append(timing)
        del runner
    operators = []
    if not args.no_profile:
        for index in [0, 1]:
            runner = sources[index][0](policy, args.device)
            operators.append(operator_counts(runner, scans, args.cap))
            del runner
    operator_differences = None
    if operators:
        operator_differences = {key:[operators[0].get(key, 0), operators[1].get(key, 0)]
            for key in sorted(set(operators[0])|set(operators[1]))
            if operators[0].get(key, 0)!=operators[1].get(key, 0)}
    report = dict(scope='Exact Git runner versions, original Model24, fixed inputs, no ROS or motor commands',
        machine=platform.machine(), torch=torch.__version__, device=args.device,
        device_name=torch.cuda.get_device_name(0) if args.device.startswith('cuda') else platform.processor(),
        neural_or_policy_weights_changed=False, input_pacing_ms=25.,
        policy_sha256=hashlib.sha256(policy.read_bytes()).hexdigest(),
        fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
        source_sha256={version:sources[i][1] for i,version in enumerate([args.old, args.new])},
        backend='torchscript for both; SplitExecution is never imported or constructed',
        source_history_is_not_installed_module_proof=True,
        trials=trials, maximum_output_difference=maximum_error,
        torch_operator_counts=operators, operator_count_differences=operator_differences,
        environment={key:os.environ.get(key) for key in ['OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'CUDA_VISIBLE_DEVICES']},
        limits=['Laptop results do not establish Xavier performance.',
                'Same operator counts do not rule out host scheduling, power/clock or near-deadline queueing effects.',
                'Full ROS input-to-output A/B remains necessary if isolated policy timings are similar.',
                'No model, runtime, calibration, Git branch, installed files or hardware power settings were modified.'])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(output=str(args.output),device=args.device,trials=trials,
        maximum_output_difference=maximum_error,operator_count_differences=operator_differences), indent=2), flush=True)


if __name__=='__main__':
    main()
