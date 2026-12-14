"""Bounded simulation-only recovery collection, recurrent BC and honest evaluation.

Run as PYTHONPATH=final_training python -m recovery.experiment --help.
Does not resume the stopped experiment or communicate with a vehicle.
"""
import argparse
from collections import deque, Counter
from concurrent.futures import ProcessPoolExecutor
import fcntl
from itertools import repeat
import json
import math
import multiprocessing
from pathlib import Path
import shutil
import time
import traceback

import numpy as np
import torch

from common import ROOT, atomic_json, patch_track_lookup, sha
from recovery.control import DT, REVERSE_CAP, SignedLimiter, SignedResponse, RecoveryTeacher, wrap, arc_increment
from recovery.location import require_lab

STUDENT_REJOIN_CRITERION = 'reverse distance then forward pose on the main route'


class Budget:
    def __init__(self, output, limit_gb):
        if not 0 < limit_gb <= 40:
            raise ValueError('Experiment storage budget must be positive and at most40GB; reserve space within project50GB')
        self.output, self.limit = Path(output), int(limit_gb*10**9)

    def __call__(self):
        # WSL virtual free space is insufficient: check its Windows backing volume
        # and the complete project/environment budget at most once per minute.
        from recovery.location import LAB_HOSTNAME
        import socket
        if socket.gethostname().split('.')[0].casefold() == LAB_HOSTNAME.casefold():
            from lab_support import guard_storage
            guard_storage()
        used = sum(p.stat().st_size for p in self.output.rglob('*') if p.is_file())
        if used+100_000_000 > self.limit:
            raise RuntimeError('Experiment storage limit reached; no files automatically deleted')
        if shutil.disk_usage(self.output).free < 2_000_000_000:
            raise RuntimeError('Filesystem has less than2GB free; checkpoint and stop')
        return used


def episode(job, map_root):
    require_lab()
    import simulation as sim
    from utils.racing_clearance import RasterBodyClearance
    sim.MAPS = Path(map_root)
    patch_track_lookup(Path(map_root))
    env = None
    traffic = None
    row = dict(job, outcome='error', physical_vehicle_validated=False,
        reverse_dynamics_calibrated=False, rear_space='controlled clear static simulation',
        opponents_during_recovery_validated=False, intervention_frames=0)
    t0 = time.monotonic()
    try:
        rng = np.random.default_rng(job['seed'])
        name, cap = job['map'], float(job.get('cap', 6.))
        design = json.loads((Path(map_root)/name/'design.json').read_text())
        branch = next(b for b in design['branches'] if b['id'] == job.get('branch', 'D1'))
        pl = dict(sim.PLANTS[job.get('plant', 'PF')])
        profile = job.get('stress_profile')
        stress_rng = None
        if profile:
            stress_rng = np.random.default_rng(np.random.SeedSequence([job['stress_seed'], job['seed']]))
        if profile == 'vehicle':
            from recovery.stress import vary_vehicle
            pl = vary_vehicle(pl, stress_rng)
        row['plant_parameters'] = pl
        route = sim.Route(name, cap)
        cfg = sim.config_for(job['seed'], 12000)
        sim.apply_experiment(cfg, sim.ENV)
        traffic_mode = job.get('traffic')
        cfg.update(num_agents=2 if traffic_mode else 1, min_speed=-REVERSE_CAP, max_speed=8., v_min=-1.,
            lidar_frames=4, obs_dim=4320, reset_config={'type': 'cl_grid_static'},
            max_episode_steps=12000, longitudinal_response=None)
        env = sim.F1Wrapper(cfg, [name])
        core = env.unwrapped
        mode = job.get('scenario', 'recovery')
        mouth, direction = np.asarray(branch['mouth']), np.asarray(branch['direction'])
        if job.get('offset_recovery_starts') and mode == 'recovery':
            side = -1. if rng.integers(2) == 0 else 1.
            yaw = math.atan2(direction[1], direction[0])-side*rng.uniform(.10, .24)
            depth = max(1.20, branch['length_m']+rng.uniform(-.46, -.18))
            position = mouth+direction*depth+np.array([-direction[1], direction[0]])*side*rng.uniform(.16, .25)
            initial_v = float(rng.uniform(.10, .35))
        elif job.get('augmented') and mode == 'recovery':
            yaw = math.atan2(direction[1], direction[0])+rng.uniform(-.15, .15)
            depth = max(1.20, branch['length_m']+rng.uniform(-.42, .01))
            position = mouth+direction*depth+np.array([-direction[1], direction[0]])*rng.uniform(-.15, .15)
            initial_v = float(rng.uniform(.10, .60))
        elif job.get('augmented') and mode == 'normal':
            corners = np.flatnonzero(np.abs(route.curvature) > .55)
            phase = route.s[rng.choice(corners)]-rng.uniform(.12, .6)
            position, yaw, _ = route.at(phase, rng.uniform(-.15, .15))
            yaw += rng.uniform(-.18, .18)
            initial_v = float(rng.uniform(0., .65))
        elif mode == 'recovery':
            yaw = math.atan2(direction[1], direction[0])+rng.uniform(-.05, .05)
            # A true wrong-entry state beyond the main turn, close to its closed
            # end. Shallow junction states can still take the correct turn and
            # must not receive contradictory mandatory-reverse labels.
            depth = min(float(job.get('depth', branch['length_m']+rng.uniform(-.15, .02))), branch['length_m']+.02)
            position = mouth+direction*depth+np.array([-direction[1], direction[0]])*rng.uniform(-.04, .04)
            initial_v = float(job.get('initial_speed', .35))
        elif mode == 'normal':
            position, yaw, _ = route.at(float(job.get('start_phase', 0.)))
            initial_v = 0.
        else:
            raise ValueError('Supported scenarios: recovery, normal. Unobservable rear obstacles are not certified.')
        if profile == 'pose_sensor':
            if mode == 'normal':
                position, yaw, _ = route.at(stress_rng.uniform(-.35,.35), stress_rng.uniform(-.09,.09))
                initial_v = float(stress_rng.uniform(0., .55))
            else:
                position = position-direction*stress_rng.uniform(.02,.14)
                position = position+np.array([-direction[1],direction[0]])*stress_rng.uniform(-.10,.10)
                initial_v = float(stress_rng.uniform(.15,.48))
            yaw += stress_rng.uniform(-.11,.11)
            row['lidar_extra_noise_std_m'] = .012
        poses = np.array([[*position, yaw]])
        if traffic_mode:
            from recovery.research_advanced import Traffic
            traffic = Traffic(sim, route, traffic_mode, rng)
            poses, _ = traffic.poses(position, yaw)
            position, yaw = poses[0,:2], poses[0,2]
            row.update(traffic=traffic_mode, visible_opponent_shape=sim.hj_tacar.install(),
                       collision_car_dimensions_m=[.57,.29], pass_space_checked=traffic.pass_space)
        _, info = env.reset(seed=job['seed'], options={'map': name, 'poses': poses})
        agent = core.sim.agents[0]
        agent.longitudinal_response = SignedResponse(pl)
        agent.state[3] = initial_v
        if traffic:
            opponent = core.sim.agents[1]
            opponent.longitudinal_response = SignedResponse(sim.PLANTS['nominal'])
            opponent.state[3] = traffic.speed
        guard = RasterBodyClearance(core.track.occupancy_map, core.track.spec.origin, core.track.spec.resolution)
        clear, inside = guard.measure([[*position, yaw]])
        row['initial_state'] = dict(xy=position.tolist(), yaw_rad=float(yaw),
                                    speed_mps=initial_v, body_clearance_m=float(clear[0]))
        if not inside[0] or clear[0] < .02:
            raise ValueError('Invalid initial full-body pose')
        forward = sim.Teacher(route, pl, cap)
        oracle = RecoveryTeacher(branch, route, pl, cap, forward)
        if mode == 'normal':
            oracle.stage, oracle.rejoined = 'forward', True
        limiter = SignedLimiter()
        model = None
        guided = job.get('label_student', False)
        if job.get('collect') and (design['split'] != 'train' or bool(job.get('policy')) != guided):
            raise ValueError('Only train episodes may collect, with explicit guidance for a student rollout')
        if job.get('policy'):
            metadata = {'metadata.json': ''}
            model = torch.jit.load(job['policy'], map_location='cpu', _extra_files=metadata).eval()
            if json.loads(metadata['metadata.json'])['min_speed'] != -REVERSE_CAP:
                raise ValueError('Signed-speed artifact required')
            model.reset()
        trace_reverse = job.get('trace_reverse', False)
        trace_controls = job.get('trace_controls', False)
        if trace_reverse and (model is None or not hasattr(model, 'corridor')):
            raise ValueError('Reverse tracing requires a corridor steering policy')
        geometry_rejoin = model is not None or job.get('expert_replay', False)
        if geometry_rejoin:
            row['rejoin_criterion'] = STUDENT_REJOIN_CRITERION
        raw = info['obs_dict']
        scan = np.asarray(raw['scans']).reshape(-1, 1080)[0].astype(np.float32)
        if profile == 'pose_sensor':
            scan = np.clip(scan+stress_rng.normal(0.,.012,scan.shape).astype(np.float32),0.,30.)
        scan_delay = deque([scan.copy()]*(pl['scan_delay']+1), maxlen=pl['scan_delay']+1)
        steer_queue = deque([0.]*(pl['delay']+1), maxlen=pl['delay']+1)
        lag = 0.
        selected = np.zeros(2, np.float32)
        samples, commands, labels, traces = [], [], [], []
        reverse_trace, control_trace = [], []
        progress, reverse_distance, total_distance = 0., 0., 0.
        previous_phase = route.project(position)[0]
        last_xy = position.copy()
        min_clearance = float(clear[0])
        rejoined_at = 0. if mode == 'normal' else None
        stage_counts = Counter()
        student_commands = 0
        clearance_label_frames = 0
        if job.get('clearance_labels'):
            if not job.get('collect') or design['split'] != 'train':
                raise ValueError('Privileged clearance labels are train collection only')
            from recovery.stress import clearance_speed_label
        row['seconds_limit'] = float(job.get('seconds', 65.))
        max_steps = int(row['seconds_limit']/DT)
        laps = int(job.get('laps', 0))
        if mode == 'normal':
            laps = max(1, laps)
        for step in range(max_steps):
            if time.monotonic() > job.get('monotonic_deadline', float('inf')):
                row['outcome'] = 'deadline'; break
            if job.get('stop_path') and Path(job['stop_path']).exists():
                row['outcome'] = 'stopped'; break
            state = np.asarray(agent.state)
            label = np.asarray(oracle.act(state), np.float32)
            if job.get('clearance_labels') and label[1]<0.:
                safety_speed = clearance_speed_label(state, float(label[0]), float(label[1]), guard, pl)
                clearance_label_frames += int(safety_speed>float(label[1]))
                label[1] = safety_speed
            if job.get('augmented') and label[1] > 0:
                label[1] *= .82
            action = label.copy()
            if model is not None:
                model.observe_command(torch.from_numpy(selected.copy()).reshape(1, 2))
                with torch.inference_mode():
                    observation = torch.from_numpy(scan.copy()).reshape(1, 1080)
                    action = model(observation).numpy().reshape(2)
                    if trace_reverse and action[1] < 0.:
                        features, valid = model.corridor(observation)
                        reverse_trace.append([step, bool(valid[0]), *features[0, :2].tolist()])
            if not np.isfinite(action).all() or not -REVERSE_CAP-1e-5 <= action[1] <= 8.+1e-5:
                raise ValueError('Invalid signed policy output')
            if guided:
                turning_tolerance = .075 if label[1] < 0 else .14
                different_mode = (np.sign(action[1]) != np.sign(label[1]))
                if (abs(action[0]-label[0]) > turning_tolerance or abs(action[1]-label[1]) > .85
                        or (mode == 'recovery' and different_mode)):
                    action = label.copy()
                    row['intervention_frames'] += 1
                else:
                    student_commands += 1
            elif model is not None:
                student_commands += 1
            if job.get('collect'):
                samples.append(scan.astype(np.float16)); commands.append(selected.copy()); labels.append(label)
            speed_target = float(np.clip(action[1], -REVERSE_CAP, cap))
            command = limiter.step(speed_target, float(state[3]))
            selected = np.array([np.clip(action[0], -.48, .48), command], np.float32)
            transformed = selected[0]*pl['k']+pl['b']
            steer_queue.append(transformed); transformed = steer_queue[0]
            if pl['tau'] > 0:
                lag += min(1., DT/pl['tau'])*(transformed-lag); transformed = lag
            actual_steer = math.atan(math.tan(transformed)*(1+.008*state[3]**2)/(1+pl['Ku']*state[3]**2))
            before = np.array([state[0], state[1], state[4]])
            speed_before = float(state[3])
            actions = [[actual_steer, command*pl['s']]]
            if traffic:
                actions.append(traffic.command(np.asarray(opponent.state),step*DT))
            raw, _, _, truncated, _ = core.step(np.array(actions))
            after = np.asarray(agent.state)
            after_pose = np.array([after[0], after[1], after[4]])
            middle = (before+after_pose)/2
            middle[2] = before[2]+.5*wrap(after_pose[2]-before[2])
            margins, body_inside = guard.measure([middle, after_pose])
            step_clearance = float(margins.min())
            min_clearance = min(min_clearance, step_clearance)
            if trace_controls:
                control_trace.append([step, action[0], action[1], speed_target, speed_before, actual_steer, step_clearance])
            distance = float(np.linalg.norm(after[:2]-last_xy)); last_xy = after[:2].copy()
            total_distance += distance
            if after[3] < -.03:
                reverse_distance += distance
            current_phase, _, route_yaw = route.project(after[:2], previous_phase)
            if rejoined_at is None:
                # The shadow teacher supplies diagnostic labels on student runs.
                # Its brake and reverse stages can diverge from the actual drive.
                if not geometry_rejoin:
                    rejoined = oracle.rejoined
                else:
                    downstream = arc_increment(current_phase, oracle.merge_phase, route.length)
                    rejoined = (reverse_distance > .4 and after[3] > .03 and downstream > 1.5
                                and abs(wrap(after[4]-route_yaw)) < math.pi/4
                                and np.linalg.norm(after[:2]-route.at(current_phase)[0]) < .20)
                if rejoined:
                    rejoined_at = (step+1)*DT
            else:
                # Signed arc progress: reversing/wandering never earns completed laps.
                delta = arc_increment(current_phase, previous_phase, route.length)
                if abs(delta) > .8:
                    row['outcome'] = 'progress_discontinuity'; break
                progress += delta
            previous_phase = current_phase
            stage_counts[oracle.stage] += 1
            traces.append([step*DT, after[0], after[1], after[4], after[3], *selected, *label,
                min_clearance, progress, reverse_distance])
            car_contact = False
            if traffic:
                car_contact = traffic.measure(after,np.asarray(opponent.state),progress)<=1e-7
            if not body_inside.all() or car_contact or bool(np.asarray(raw['collisions']).any()):
                row['outcome'] = 'collision'
                if traffic:
                    row['collision_kind'] = 'car_body' if car_contact else ('wall' if not body_inside.all() else 'native')
                break
            new_scan = np.nan_to_num(np.asarray(raw['scans']).reshape(-1, 1080)[0], nan=30., posinf=30., neginf=0.)
            if profile == 'pose_sensor':
                new_scan = np.clip(new_scan+stress_rng.normal(0.,.012,new_scan.shape),0.,30.)
            scan_delay.append(new_scan.astype(np.float32).copy()); scan = scan_delay[0]
            recovered = mode == 'normal' or (reverse_distance > .4 and rejoined_at is not None)
            if recovered and progress >= (laps*route.length if laps else 3.):
                row['outcome'] = 'complete' if laps else 'recovered'; break
            if truncated:
                row['outcome'] = 'timeout'; break
        else:
            row['outcome'] = 'timeout'
        stationary_tail = 0
        if row['outcome'] == 'timeout':
            for frame in reversed(traces):
                if abs(frame[4]) >= .035:
                    break
                stationary_tail += 1
        row.update(steps=step+1, seconds=(step+1)*DT, reverse_distance_m=reverse_distance,
            scenario=mode, requested_laps=laps,
            travel_distance_m=total_distance, forward_progress_after_rejoin_m=progress,
            rejoined_at_s=rejoined_at, laps_done=int(progress/route.length),
            minimum_clearance_m=min_clearance, teacher_stage_counts=dict(stage_counts),
            timeout_stationary_tail_s=stationary_tail*DT, stalled=stationary_tail*DT >= 10.,
            student_controlled=model is not None and not guided,
            student_command_frames=student_commands,
            clearance_label_frames=clearance_label_frames,
            recovery_success=(mode == 'recovery' and row['outcome'] in ('recovered', 'complete')),
            inference_scenarios='clear static rear corridor only; no rear traffic qualification')
        if traffic:
            row.update(minimum_car_clearance_m=traffic.best_margin, pass_achieved=traffic.passed)
        if job.get('collect'):
            path = Path(job['dataset_output']); path.parent.mkdir(parents=True, exist_ok=True)
            # Failed pure-teacher rollouts remain diagnostic; Sequences excludes them.
            np.savez_compressed(path, scans=np.asarray(samples, np.float16), commands=np.asarray(commands, np.float32),
                actions=np.asarray(labels, np.float32), valid=np.ones(len(labels), bool))
            row['dataset'] = str(path)
            row['dataset_sha256'] = sha(path)
        if job.get('trace_output'):
            path = Path(job['trace_output']); path.parent.mkdir(parents=True, exist_ok=True)
            arrays = dict(trace=np.asarray(traces, np.float32))
            if trace_reverse:
                arrays['reverse_steering'] = np.asarray(reverse_trace, np.float32).reshape(-1, 4)
                row['reverse_trace_columns'] = ['step', 'wall_fit_valid', 'center_offset_m', 'slope']
            if trace_controls:
                arrays['control'] = np.asarray(control_trace, np.float64).reshape(-1, 7)
                row['control_trace_columns'] = ['step', 'requested_steering_rad', 'requested_speed_mps',
                    'speed_after_cap_mps', 'actual_speed_before_mps', 'actual_steering_rad', 'step_clearance_m']
            np.savez_compressed(path, **arrays)
            row['trace'] = str(path)
        row['wall_s'] = time.monotonic()-t0
        return row
    except Exception:
        row.update(traceback=traceback.format_exc(), wall_s=time.monotonic()-t0)
        return row
    finally:
        if env is not None:
            env.close()
        if traffic:
            sim.hj_tacar.uninstall()


def dispatch_episodes(jobs, map_root, budget, deadline, stop_file, workers):
    if workers == 1:
        for job in jobs:
            if time.monotonic() > deadline or stop_file.exists():
                break
            budget()
            yield episode(job, map_root)
        return
    # Each simulator owns mutable scan and track state, so use isolated processes.
    with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context('spawn')) as pool:
        for index in range(0, len(jobs), workers):
            if time.monotonic() > deadline or stop_file.exists():
                break
            budget()
            yield from pool.map(episode, jobs[index:index+workers], repeat(map_root))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['maps', 'collect', 'train', 'evaluate', 'diagnose', 'pace'])
    p.add_argument('--root', type=Path, default=ROOT/'recovery_work')
    p.add_argument('--name', default='pilot')
    p.add_argument('--maps-per-split', type=int, default=2, help='collect/evaluate map count; full geometry is20/5/5')
    p.add_argument('--branches-per-map', type=int, default=2)
    p.add_argument('--updates', type=int, default=1200)
    p.add_argument('--seed', type=int, default=1, help='GPU training RNG seed')
    p.add_argument('--collection-seed', type=int, help='Alternative first seed for train collection')
    p.add_argument('--clearance-labels', action='store_true', help='Use privileged raster clearance for train brake labels')
    p.add_argument('--reverse-focus', action='store_true', help='Weight learned steering at invalid wall fits')
    p.add_argument('--adaptation-policy', type=Path, help='Export a learned recovery adaptation for the pace anchor')
    p.add_argument('--adaptation-mode', choices=['steering', 'clearance', 'transition'], default='steering')
    p.add_argument('--reverse-crawl', type=float, default=.19)
    p.add_argument('--clearance-stop', type=float, default=.025)
    p.add_argument('--device', default='cuda:0')
    p.add_argument('--split', choices=['train', 'dev', 'test'], default='train')
    p.add_argument('--laps', type=int, default=0)
    p.add_argument('--seconds', type=float, default=65.)
    p.add_argument('--max-wall-seconds', type=float, default=600.)
    p.add_argument('--budget-gb', type=float, default=5.)
    p.add_argument('--policy', type=Path)
    p.add_argument('--forward-scale', type=float, help='Scale positive speed output in a separate policy artifact')
    p.add_argument('--replace-forward-scale', action='store_true', help='Replace only the inner forward pace of a reverse steering policy')
    p.add_argument('--reference', type=Path, help='Dev student evaluation summary for expert failure replay')
    p.add_argument('--augmented', action='store_true', help='Collect varied train starts at conservative forward pace')
    p.add_argument('--offset-recovery-starts', action='store_true',
                   help='Collect train recovery from an offset and yaw toward a side wall while reversing')
    p.add_argument('--collection', action='append', default=[], help='Additional train collection name for fitting')
    p.add_argument('--focus-transitions', action='store_true', help='Weight reverse braking and large forward steering errors')
    p.add_argument('--stabilize-feedback', action='store_true',
                   help='Supervise reset frames, perturb steering feedback and weight reverse steering')
    p.add_argument('--fit-reverse-steering', action='store_true',
                   help='Fit a reverse-only LiDAR steering head for --policy from train collections')
    p.add_argument('--robust-walls', action='store_true', help='Use robust side-sector fits for reverse steering')
    p.add_argument('--initialization', type=Path)
    p.add_argument('--candidate-name', default='candidate')
    p.add_argument('--include-normal', action='store_true')
    p.add_argument('--trace-reverse', action='store_true', help='Record corridor fit validity in evaluation traces')
    p.add_argument('--trace-controls', action='store_true', help='Record requested and applied control measurements in evaluation traces')
    p.add_argument('--scenario', choices=['normal', 'recovery'], help='Filter evaluation after assigning the original seeds')
    p.add_argument('--stress-profile', choices=['pose_sensor','vehicle','walls'], help='Separate dev robustness evaluation')
    p.add_argument('--stress-seed', type=int, default=88000)
    p.add_argument('--alternate-layout', action='store_true', help='Separate alternate loop dev geometry')
    p.add_argument('--traffic', choices=['follow','brake','stop','pass'], help='Separate normal dev traffic diagnostic')
    p.add_argument('--evaluate-cap', type=float, choices=[6., 8.], action='append',
                   help='Evaluate each selected start at each specified cap without reseeding')
    a = p.parse_args()
    if a.action != 'maps':
        require_lab()
    if a.robust_walls and (a.action != 'train' or not a.fit_reverse_steering):
        p.error('Robust wall fitting requires train --fit-reverse-steering')
    a.root = a.root.resolve()
    if a.policy is not None:
        a.policy = a.policy.resolve()
    if a.reference is not None:
        a.reference = a.reference.resolve()
    if any(a.root == old or old in a.root.parents for old in (ROOT/'runs', ROOT/'maps', ROOT/'upstream')):
        p.error('Use a separate output root; frozen inputs must remain unchanged')
    if a.max_wall_seconds <= 0 or a.max_wall_seconds > 1800:
        p.error('This preparation CLI permits bounded jobs of at most30minutes')
    a.root.mkdir(parents=True, exist_ok=True)
    budget = Budget(a.root, a.budget_gb); budget()
    from recovery.maps import generate, freeze_assets
    manifest = generate(a.root/'maps')
    map_digest = freeze_assets(a.root/'maps')
    if a.action == 'maps':
        print(json.dumps(dict(counts=manifest['counts'], maps=str(a.root/'maps')), indent=2)); return
    dest = a.root/a.name
    if not a.name or Path(a.name).name != a.name or a.name in ('.', '..'):
        p.error('Trial name must be a single new directory name')
    dest.mkdir(parents=True, exist_ok=True)
    if (dest/'STOP').exists():
        raise RuntimeError('STOP present; use a new trial name')
    if a.action == 'pace':
        if a.policy is None or a.forward_scale is None:
            p.error('Exporting a pace variant requires --policy and --forward-scale')
        from recovery.policy import export_forward_pace
        if a.adaptation_policy:
            from recovery.adaptation import export_adaptation
            result = export_adaptation(a.policy, a.adaptation_policy.resolve(), dest/'candidate',
                a.forward_scale, a.adaptation_mode, a.reverse_crawl, a.clearance_stop)
        else:
            result = export_forward_pace(a.policy, dest/'candidate', a.forward_scale, a.replace_forward_scale)
        print(json.dumps({k:v for k,v in result.items() if k != 'source_datasets'}, indent=2))
        return
    if a.action == 'train':
        if a.split != 'train':
            p.error('Only training-split demonstrations may train a model')
        from recovery.policy import train
        collections = [dest/'collection']
        for name in dict.fromkeys(a.collection):
            if not name or Path(name).name != name or name in ('.', '..', a.name):
                p.error('Additional collection names must be distinct existing trial names')
            folder = a.root/name/'collection'
            if not (folder/'summary.json').is_file():
                p.error(f'No finished collection in {folder}')
            collections.append(folder)
        rows = [json.loads(f.read_text()) for folder in collections for f in sorted(folder.glob('*.json'))
                if f.name != 'summary.json']
        # Independent wall bound is checked alongside storage every50updates.
        deadline = time.monotonic()+a.max_wall_seconds
        def check():
            budget()
            if time.monotonic() > deadline:
                raise RuntimeError('Training wall limit reached; last periodic checkpoint retained')
        if Path(a.candidate_name).name != a.candidate_name or a.candidate_name in ('.', '..'):
            p.error('Candidate name must be a single directory name')
        gpu_lock = (ROOT/'recovery_work'/'.cuda-train.lock').open('a')
        while True:
            try:
                fcntl.flock(gpu_lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                check()
                if (dest/'STOP').exists():
                    raise RuntimeError('STOP while waiting for exclusive GPU training slot')
                time.sleep(2.)
        if a.fit_reverse_steering:
            if a.policy is None:
                p.error('A reverse steering fit requires a base --policy')
            from recovery.reverse_steering import fit_reverse_steering
            result = fit_reverse_steering(rows, a.policy, dest/a.candidate_name, a.device, a.robust_walls)
        else:
            result = train(rows, dest/a.candidate_name, a.updates, a.device, stop_path=dest/'STOP',
                           check_storage=check, initialization=a.initialization, focus_transitions=a.focus_transitions,
                           stabilize_feedback=a.stabilize_feedback, reverse_focus=a.reverse_focus, seed=a.seed)
        print(json.dumps({k:v for k,v in result.items() if not k.endswith('source_datasets')}, indent=2)); return
    if a.action == 'collect' and a.split != 'train':
        p.error('Only training maps may generate datasets')
    if a.augmented and a.action != 'collect':
        p.error('Augmented starting states are reserved for train collection')
    if a.offset_recovery_starts and (a.action != 'collect' or not a.augmented or a.include_normal):
        p.error('Offset recovery starts require augmented train recovery collection')
    if a.clearance_labels and a.action != 'collect':
        p.error('Clearance-informed labels are reserved for train collection')
    if a.action == 'collect' and a.policy is not None and not a.augmented:
        p.error('Student label collection requires --augmented')
    if a.action == 'evaluate' and a.policy is None:
        p.error('Evaluate requires a student policy; expert collection is not student qualification')
    if (a.trace_reverse or a.trace_controls or a.scenario or a.evaluate_cap) and a.action != 'evaluate':
        p.error('Scenario filters, paired caps and diagnostic traces are for student evaluation only')
    if a.action == 'diagnose' and (a.split != 'dev' or a.reference is None or a.policy is not None):
        p.error('Expert diagnosis requires --split dev and --reference, without a policy')
    if (a.stress_profile or a.alternate_layout) and (a.action != 'evaluate' or a.split != 'dev'):
        p.error('Stress fixtures and alternate layouts are reserved for dev evaluation')
    if a.traffic and (a.action != 'evaluate' or a.split != 'dev' or a.scenario != 'normal'):
        p.error('Traffic probes use normal starts on dev only')
    output = dest/({'collect': 'collection', 'diagnose': 'expert_diagnosis'}.get(a.action, 'evaluation_'+a.split))
    output.mkdir(exist_ok=True)
    if any(output.glob('*.json')):
        p.error('Use a new trial name; existing scored results are immutable')
    deadline = time.monotonic()+a.max_wall_seconds
    rows = []
    subset = [r for r in manifest['maps'] if r['split'] == a.split][:a.maps_per_split]
    map_root = a.root/'maps'
    base_map_digest = map_digest
    if a.stress_profile == 'walls':
        from recovery.stress import shifted_walls
        variant_root = dest/'wall_maps'
        subset, map_digest = shifted_walls(map_root, variant_root, subset, a.stress_seed)
        map_root = variant_root
    if a.alternate_layout:
        from recovery.research_advanced import alternate_maps
        map_root = dest/'alternate_maps'
        subset, map_digest = alternate_maps(a.root/'maps', map_root, a.maps_per_split, a.stress_seed)
    jobs = []
    for m in subset:
        for branch in m['branches'][:a.branches_per_map]:
            jobs.append((m, branch['id'], 'recovery', ''))
        if a.include_normal or a.scenario == 'normal':
            jobs.append((m, 'D1', 'normal', ''))
            if a.augmented and a.policy is None:
                jobs.append((m, 'D1', 'normal', '_second'))
    if a.action == 'diagnose':
        # Reuse the original row's seed and reset parameters, not the replay order.
        reference = json.loads(a.reference.read_text())
        dev_branches = {m['name']: {b['id'] for b in m['branches']}
                        for m in manifest['maps'] if m['split'] == 'dev'}
        jobs = []
        for path in reference['results']:
            row = json.loads(Path(path).read_text())
            if (row['branch'] not in dev_branches.get(row['map'], set())
                    or row['scenario'] not in ('normal', 'recovery')
                    or row['id'] != f"{row['map']}_{row['branch']}_{row['scenario']}"
                    or row['map_assets_sha256'] != map_digest
                    or not row.get('student_controlled') or row.get('intervention_frames', 0)):
                p.error('Reference rows must be unassisted student drives on the frozen dev maps')
            if row['outcome'] not in ('complete', 'recovered'):
                keys = ('id', 'map', 'branch', 'scenario', 'seed', 'cap', 'laps', 'plant',
                        'depth', 'initial_speed', 'start_phase')
                job = {key: row[key] for key in keys if key in row}
                # The row's seconds is elapsed time, while the source job budget was --seconds.
                job.update(seconds=row.get('seconds_limit', a.seconds), expert_replay=True,
                           reference_result=str(Path(path).resolve()))
                jobs.append(job)
    else:
        seed_base = (44000 if a.offset_recovery_starts
                     else 14000 if not a.augmented else 34000 if a.policy else 24000)
        if a.action == 'collect' and a.collection_seed is not None:
            seed_base = a.collection_seed
        jobs = [dict(id=f"{m['name']}_{branch}_{scenario}{suffix}" , map=m['name'], branch=branch,
                     scenario=scenario, seed=seed_base+idx, cap=6. if idx % 2 == 0 else 8.,
                     laps=a.laps, seconds=a.seconds, augmented=a.augmented,
                     offset_recovery_starts=a.offset_recovery_starts)
                for idx, (m, branch, scenario, suffix) in enumerate(jobs)]
        if a.scenario:
            jobs = [job for job in jobs if job['scenario'] == a.scenario]
        if a.evaluate_cap:
            jobs = [dict(job, id=f"{job['id']}_cap{cap:g}", cap=cap, paired_scenario=job['id'])
                    for job in jobs for cap in dict.fromkeys(a.evaluate_cap)]
    source_policy_sha256 = sha(a.policy) if a.policy else None
    for job in jobs:
        ident = job['id']
        job.update(map_assets_sha256=map_digest, base_map_assets_sha256=base_map_digest,
            stress_profile=a.stress_profile, stress_seed=a.stress_seed if a.stress_profile else None,
            alternate_layout=a.alternate_layout, traffic=a.traffic,
            policy=str(a.policy.resolve()) if a.policy else None, collect=a.action == 'collect',
            trace_reverse=a.trace_reverse, trace_controls=a.trace_controls,
            clearance_labels=a.clearance_labels,
            label_student=a.action == 'collect' and a.policy is not None, policy_sha256=source_policy_sha256,
            dataset_output=str(dest/'datasets'/(ident+'.npz')), trace_output=str(dest/'traces'/(ident+'.npz')),
            stop_path=str(dest/'STOP'), monotonic_deadline=deadline)
    workers = 2 if a.action == 'evaluate' and a.laps >= 5 and len(set(a.evaluate_cap or [])) == 2 else 1
    for row in dispatch_episodes(jobs, map_root, budget, deadline, dest/'STOP', workers):
        ident = row['id']
        atomic_json(output/(ident+'.json'), row)
        rows.append(row)
        print(ident, row['outcome'], 'reverse_m=', round(row.get('reverse_distance_m', 0.), 2), flush=True)
        if row['outcome'] == 'error':
            print(row.get('traceback'), flush=True)
    summary = dict(planned=len(jobs), measured=len(rows), outcomes=dict(Counter(r['outcome'] for r in rows)),
        results=[str(output/(r['id']+'.json')) for r in rows],
        policy=str(a.policy.resolve()) if a.policy else None, physical_vehicle_validated=False,
        rear_traffic_validated=False, full_final_task_qualified=False,
        storage_scope='This experiment output, decimalGB; excludes separately budgeted environment',
        output_bytes=budget(), policy_sha256=source_policy_sha256, simulation_workers=workers)
    if a.stress_profile or a.alternate_layout:
        summary.update(stress_profile=a.stress_profile, stress_seed=a.stress_seed,
                       alternate_layout=a.alternate_layout, map_assets_sha256=map_digest,
                       base_map_assets_sha256=base_map_digest)
    if a.traffic:
        summary.update(traffic=a.traffic, traffic_passes=sum(bool(r.get('pass_achieved')) for r in rows),
                       traffic_minimum_car_clearance_m=min((r['minimum_car_clearance_m'] for r in rows
                                                          if 'minimum_car_clearance_m' in r),default=None))
    if a.action == 'collect':
        summary.update(label_source='guided student' if a.policy else 'expert',
                       student_command_frames=sum(r.get('student_command_frames', 0) for r in rows),
                       intervention_frames=sum(r['intervention_frames'] for r in rows),
                       clearance_label_frames=sum(r.get('clearance_label_frames',0) for r in rows))
    if a.action in ('evaluate', 'diagnose'):
        summary['rejoin_criterion'] = STUDENT_REJOIN_CRITERION
    if a.action == 'diagnose':
        summary.update(reference=str(a.reference.resolve()), role='expert diagnostic replay', datasets_written=False)
    atomic_json(output/'summary.json', summary)
    print(json.dumps({k:v for k,v in summary.items() if k != 'results'}, indent=2))


if __name__ == '__main__':
    main()
