"""Evaluate causal Model25; simulation pose is used only at initialization/scoring."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
import os
from multiprocessing import get_context
from pathlib import Path
import sys
import time

for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[variable] = '1'

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src/f1tenth'), str(ROOT/'src/f1tenth_ros/f1tenth_stack')]
from f1tenth_stack.mapped_route import MappedPolicy
from f1tenth_stack.standalone_policy import StandalonePolicy
from utils.body_clearance import RasterBodyClearance
from utils.clearance_rl import ClearanceEnvironment
from utils.response_learning import randomized_parameters

DIRECTORY = ROOT/'src/f1tenth/results/imitation/25_map_segment_hybrid_model24_1080_270_8mps_4frames'
MAP = ROOT/'src/f1tenth/installation/maps/Qualifying_20261201/Qualifying_20261201_map.yaml'


def evaluate(job):
    seed, cap, world, laps, mode = job
    torch.set_num_threads(1)
    manifest = json.loads((DIRECTORY/'deployment.json').read_text())
    base = StandalonePolicy(ROOT/manifest['base_policy'])
    runner = MappedPolicy(base, DIRECTORY/'profile.yaml', ROOT, cap, mode)
    env = ClearanceEnvironment(RasterBodyClearance(MAP), max_steps=16000)
    families = json.loads((DIRECTORY/'simulation_inputs.json').read_text())['families']
    old, current = (families[key]['parameters'] for key in ['old', 'current'])
    params = old if world.startswith('old') else current
    if 'stress' in world:
        params = randomized_parameters(params, seed, 1.25).tolist()
    obs, _ = env.reset(seed, params, laps)
    # A supplied start estimate, with error, corresponds to operator initialpose.
    # No subsequent ground-truth vehicle state enters runner.predict().
    initial = np.asarray(env.initial_pose)[[0, 1, 4]]
    rng = np.random.RandomState(seed+500)
    error = np.r_[rng.uniform(-.06, .06, 2), rng.uniform(-.04, .04)]
    runner.initialize(initial+error, 0.)
    errors = []; modes = {}; runtime = []; diagnostics = []
    started = time.monotonic()
    source_hash = hashlib.sha256((ROOT/'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/mapped_route.py').read_bytes()).hexdigest()
    row = None; stopped = 0
    try:
        for i in range(env.max_steps):
            now = i*.025
            # Virtual ERPM sensor: the ROS runtime receives the same calibrated
            # speed proxy from /sensors/core. This supplies speed, never x/y/yaw.
            # Keep a past sample, noise and calibration uncertainty explicit.
            if i % 2 == 0:
                runner.localizer.motion.wheel = (now, max(0., float(env.car.state[3])
                    *1.015+float(rng.normal(0., .025))))
            before = time.perf_counter()
            action = runner.predict(obs[-1080:], now)
            runtime.append(1000*(time.perf_counter()-before))
            runner.record_command(*action)
            loc = runner.status['localization']
            # These true states are strictly evaluation outputs, not feedback.
            if loc.get('pose') is not None:
                truth = env.car.state
                p = loc['pose']
                err = np.r_[np.linalg.norm(np.asarray(p[:2])-truth[:2]),
                            abs((p[2]-truth[4]+np.pi) % (2*np.pi)-np.pi)]
                errors.append(err.tolist())
            label = runner.status['mode']; modes[label] = modes.get(label, 0)+1
            if i % 4 == 0:
                diagnostics.append(dict(t=now, **runner.status))
            (obs, _), _, done, row = env.step(action)
            stopped = stopped+1 if mode == 'active' and action[1] < .05 else 0
            if stopped > 80 and i > 100 and not done:
                row = dict(seed=seed, parameters=list(params), initial_pose=env.initial_pose,
                    required_laps=laps, outcome='controller_stop', steps=env.steps,
                    elapsed_s=env.steps*.025, progress_laps=env.progress/env.length,
                    mean_speed_mps=env.sum_v/env.steps, max_speed_mps=env.max_v,
                    minimum_body_clearance_40hz_m=env.minimum, trace=env.trace)
                break
            if done:
                break
    finally:
        env.close()
    if row is None:
        raise RuntimeError('Environment did not terminate')
    e = np.asarray(errors)
    row.update(model_number=25, execution_mode=mode, world=world, cap=cap,
               initialization_error=error.tolist(), pose_truth_feedback=False,
               simulated_erpm_sensor=dict(rate_hz=20, scale=1.015, noise_std_mps=.025,
                   pose_information=False),
               localization_errors=dict(position_p95_m=float(np.quantile(e[:, 0], .95)),
                   position_max_m=float(e[:, 0].max()), heading_p95_rad=float(np.quantile(e[:, 1], .95))),
               modes=modes, inference_p95_ms=float(np.percentile(runtime, 95)),
               inference_max_ms=float(max(runtime)), wall_s=time.monotonic()-started,
               diagnostics=diagnostics,
               profile_sha256=hashlib.sha256((DIRECTORY/'profile.yaml').read_bytes()).hexdigest())
    row['implementation_sha256'] = source_hash
    if source_hash != hashlib.sha256((ROOT/'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/mapped_route.py').read_bytes()).hexdigest():
        raise RuntimeError('Implementation changed during validation')
    return row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--seeds', type=int, default=2)
    p.add_argument('--seed-start', type=int, default=250100)
    p.add_argument('--caps', nargs='+', type=float, default=[6., 8.])
    p.add_argument('--worlds', nargs='+', choices=['current', 'old', 'current_stress', 'old_stress'], default=['current'])
    p.add_argument('--laps', type=int, default=10)
    p.add_argument('--workers', type=int, default=4)
    p.add_argument('--mode', choices=['active', 'shadow'], default='active')
    args = p.parse_args(); args.output.mkdir(parents=True, exist_ok=True)
    jobs = [(args.seed_start+i, cap, world, args.laps, args.mode)
            for i in range(args.seeds) for cap in args.caps for world in args.worlds]
    with ProcessPoolExecutor(args.workers, mp_context=get_context('spawn')) as pool:
        futures = {pool.submit(evaluate, j):j for j in jobs}
        for f in as_completed(futures):
            j = futures[f]; row = f.result()
            name = '%s_cap%d_%d' % (j[2], j[1], j[0])
            (args.output/(name+'.json')).write_text(json.dumps(row))
            print(name, row['outcome'], round(row['progress_laps'], 2), row['modes'],
                  row['localization_errors'], flush=True)


if __name__ == '__main__':
    main()
