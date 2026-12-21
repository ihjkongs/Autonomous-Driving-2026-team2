"""Episode-local labels and closed-loop response-policy evaluation."""
from collections import deque
import json
from pathlib import Path
import random
import sys

import numpy as np

from train_small_map_policy import configuration
from utils.env import F1Wrapper
from utils.expert_config import ROOT
from utils.response_learning import install_response, randomized_parameters, ResponseTeacher
from utils.rule_based import nearest_point_on_trajectory

sys.path.insert(0, str(ROOT.parent/'f1tenth_ros/f1tenth_stack'))


def rollout(job, on_step=None):
    options = {}
    if isinstance(job, dict):
        options = job['options']
        job = job['job']
    speed_cap = float(options.get('speed_cap', 6.))
    if not np.isfinite(speed_cap) or not 0 < speed_cap <= 8.:
        raise ValueError('Evaluation speed cap must be finite and in (0, 8]')
    seed, parameters, lookahead, laps, destination, policy, beta, jitter, nominal, baseline = job
    random.seed(seed); np.random.seed(seed)
    rng = np.random.RandomState(seed+71)
    args = configuration(ROOT/'configs/experiment_qualifying_selected_6mps.yaml')
    if speed_cap > 6.:
        args.max_speed = speed_cap
        args.expert_parameters['speed_cap'] = speed_cap
    args.seed = seed
    args.reset_config = {'type': 'cl_random_static' if seed % 2 else 'cl_grid_static'}
    args.longitudinal_response.pop('ranges', None)
    env = F1Wrapper(args, ['Qualifying_20261201'])
    runner = None
    if policy:
        import sys
        sys.path.insert(0, str(ROOT.parent/'f1tenth_ros/f1tenth_stack'))
        from f1tenth_stack.standalone_policy import StandalonePolicy
        runner = StandalonePolicy(policy)
    try:
        _, info = env.reset(options={'map': 'Qualifying_20261201'})
        native = env.unwrapped
        car = native.sim.agents[0]
        if jitter:
            poses = native.sim.agent_poses.copy()
            poses[0, :2] += rng.uniform(-.08, .08)*np.array([-np.sin(poses[0, 2]), np.cos(poses[0, 2])])
            poses[0, 2] += rng.uniform(-.05, .05)
            _, info = env.reset(options={'map': 'Qualifying_20261201', 'poses': poses})
        initial_pose = car.state[:5].tolist()
        if not nominal:
            install_response(car, parameters)
        teacher_class = ResponseTeacher
        if options.get('teacher_version') == 'model9_base_archive':
            from utils.model9_reference_teacher import Model9BaseTeacher
            teacher_class = Model9BaseTeacher
        teacher = teacher_class(native.track, parameters, args, lookahead)
        line = np.vstack([np.c_[native.track.centerline.xs, native.track.centerline.ys],
                          [native.track.centerline.xs[0], native.track.centerline.ys[0]]])
        arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        length = arc[-1]
        def position():
            _, distance, fraction, i = nearest_point_on_trajectory(car.state[:2], line)
            return arc[i]+fraction*(arc[i+1]-arc[i]), distance
        previous_s, _ = position()
        progress, previous_action, outcome = 0., np.zeros(2), 'timeout'
        scans, labels, previous, applied_actions, trace = [], [], [], [], []
        max_v, sum_v, steering_tv, recovery_count = 0., 0., 0., 0
        last_steer = 0.
        from f1tenth_stack.speed_limiter import SpeedLimiter
        limiter = SpeedLimiter(2., 3.)
        compensator = None
        if baseline == 'corrected':
            from f1tenth_stack.response_compensation import ResponseCompensator
            profile = ROOT.parent/'f1tenth_ros/f1tenth_stack/config/response_compensation_model8_20261203.json'
            compensator = ResponseCompensator.from_file(profile, speed_cap, 2., 3., experimental_max_speed=6.)
        for step in range(1, 12001):
            now = (step-1)*args.timestep
            scan = np.clip(np.asarray(info['obs_dict']['scans'][0], dtype=np.float32), 0., 30.)
            if destination:
                scan = np.clip(scan+rng.normal(0., .008, scan.shape), 0., 30.).astype(np.float32)
            # Pure-policy evaluation never consults the teacher for an action.
            target = (teacher.command(info['obs_dict'], car.state)
                      if destination or runner is None else np.zeros(2, dtype=np.float32))
            _, distance = position()
            command = target.copy()
            if runner:
                learner = np.asarray(runner.predict(scan, now), dtype=np.float32)
                learner[1] = np.clip(learner[1], 0., speed_cap)
                if baseline:
                    learner[1] = limiter.update(learner[1], now)
                    if compensator:
                        learner[:] = compensator.update(*learner, now)
                if not destination:
                    command = learner
                else:
                    recovery_distance = distance
                    if teacher.work.get('raceline_directory'):
                        # Recovery follows the selected expert route. A valid
                        # racing line can intentionally be far from centerline.
                        _, recovery_distance, _, _ = nearest_point_on_trajectory(car.state[:2], teacher.line)
                    use_teacher = step <= 40 or recovery_distance > .20 or rng.rand() < beta
                    command = target if use_teacher else learner
                    recovery_count += int(use_teacher)
                if hasattr(runner, 'record_command'):
                    runner.record_command(*command)
            if destination:
                scans.append(scan.copy()); labels.append(target.copy())
                previous.append(previous_action.copy()); applied_actions.append(command.copy())
            teacher.steer, teacher.speed = map(float, command)
            raw, _, _, truncated, info = native.step(command)
            info['obs_dict'] = raw
            current, distance = position()
            change = (current-previous_s+length/2) % length-length/2
            if abs(change) > 1.:
                outcome = 'progress_jump'; break
            progress += change; previous_s = current
            previous_action = command.copy()
            max_v = max(max_v, float(car.state[3])); sum_v += float(car.state[3])
            steering_tv += abs(float(command[0])-last_steer); last_steer = float(command[0])
            if step % 4 == 0:
                trace.append(list(map(float, [step*args.timestep, *car.state[:2], car.state[4], car.state[3], *command, distance])))
            if on_step is not None:
                # A visualizer gets copies and cannot mutate the simulation.
                on_step(dict(time_s=step*args.timestep, state=np.array(car.state,copy=True),
                    command=command.copy(), scan=np.array(raw['scans'][0],copy=True),
                    lidar_position=np.array(car.lidar_pos,copy=True),
                    lidar_fov_rad=float(car.scan_simulator.fov),
                    progress_laps=float(progress/length), collision=bool(native.collisions[0])))
            if native.collisions[0]: outcome = 'collision'; break
            if progress >= laps*length: outcome = 'complete'; break
            if truncated: break
        row = dict(seed=seed, nominal=nominal, parameters=list(map(float, parameters)),
            lookahead=lookahead, required_laps=laps, outcome=outcome, steps=step,
            elapsed_s=step*args.timestep, progress_laps=float(progress/length),
            mean_speed_mps=sum_v/step, max_speed_mps=max_v,
            steering_variation_radps=steering_tv/(step*args.timestep),
            initial_pose=initial_pose, teacher_steps=recovery_count,
            policy=policy, baseline=baseline, speed_cap=speed_cap,
            teacher_version=options.get('teacher_version', 'current'))
        if destination and runner:
            row['recovery_reference'] = ('expert_raceline' if teacher.work.get('raceline_directory') else 'centerline')
        if destination:
            path = Path(destination); path.mkdir(parents=True, exist_ok=False)
            # A failed demonstration never silently becomes verified expert data.
            row['labels_accepted'] = outcome == 'complete'
            if outcome == 'complete':
                np.savez_compressed(path/'episode.npz', scans=np.asarray(scans),
                    actions=np.asarray(labels), previous=np.asarray(previous),
                    applied=np.asarray(applied_actions))
            (path/'episode.json').write_text(json.dumps(row, indent=2)+'\n')
        row['trace'] = trace
        return row
    finally:
        env.close()


def make_job(seed, parameters, lookahead=1., laps=2, destination=None,
             policy=None, beta=.2, jitter=False, nominal=False, baseline=None,
             speed_cap=None, teacher_version=None):
    job = (seed, np.array(parameters).tolist(), lookahead, laps,
            str(destination) if destination else None, str(policy) if policy else None,
            beta, jitter, nominal, baseline)
    options = {}
    if speed_cap is not None:
        options['speed_cap'] = speed_cap
    if teacher_version is not None:
        if teacher_version not in ('current', 'model9_base_archive'):
            raise ValueError('Unknown response teacher version')
        options['teacher_version'] = teacher_version
    return {'job': job, 'options': options} if options else job
