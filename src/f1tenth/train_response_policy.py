"""Model9: recurrent final-command BC/DAgger on an identified response family.

The real cap3 trial supplies auxiliary actuator-command labels. Cap6 trial is
reserved for final offline action replay and never labels training or selection.
Physical safety or higher-speed performance is not established by this script.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
import hashlib
import json
from multiprocessing import get_context
from pathlib import Path
import random
import shutil
import sys
import time

import numpy as np
import torch

from algorithm.imitation.response_policy import ResponsePolicy
from utils.expert_config import ROOT
from utils.response_learning import randomized_parameters
from utils.response_rollouts import rollout, make_job

REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT.parent/'f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.standalone_policy import StandalonePolicy

NAME = '9_bc_gru_qualifying_realresponse_6mps_avgpool4_270pts_4frames'


def initialize_worker():
    torch.set_num_threads(1)


def jobs_run(jobs, workers, output):
    rows = []
    with ProcessPoolExecutor(workers, mp_context=get_context('spawn'),
                             initializer=initialize_worker) as pool:
        for row in pool.map(rollout, jobs):
            rows.append(row)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(rows, indent=2)+'\n')
    counts = dict(Counter(row['outcome'] for row in rows))
    good = [r for r in rows if r['outcome'] == 'complete']
    summary = dict(episodes=len(rows), counts=counts, completed=len(good),
        mean_lap_s=float(np.mean([r['elapsed_s']/r['required_laps'] for r in good])) if good else None,
        mean_speed_mps=float(np.mean([r['mean_speed_mps'] for r in good])) if good else None,
        max_speed_mps=float(max((r['max_speed_mps'] for r in rows), default=0)),
        mean_steering_variation_radps=float(np.mean([r['steering_variation_radps'] for r in rows])))
    print('[Rollouts]', output.name, json.dumps(summary), flush=True)
    return summary, rows


def export(actor, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    metadata = dict(format='f1tenth-recurrent-lidar-v2', lidar_frames=4, obs_dim=4320,
        rays_per_frame=1080, fov_rad=4.7, max_range_m=30., timestep_s=.025,
        max_steer=.48, min_speed=0., max_speed=actor.max_speed, hidden_size=actor.hidden_size,
        frame_order='oldest_to_newest', initial_history='repeat_first_scan',
        input='raw_lidar_metres', output=['steering_angle_rad', 'target_speed_mps'],
        internal_state='GRU memory and previous selected command; reset on stop or stale scan',
        runtime_expert=False, runtime_track_configuration=False,
        external_response_compensation=False, training_final_actuator_commands=True,
        external_speed_limiter_required=False, physical_vehicle_validated=False)
    metadata['internal_command_rates'] = (dict(steering_radps=3.5,acceleration_mps2=3.,
        deceleration_mps2=4.,nominal_step_s=.025) if actor.command_limits else None)
    metadata['steering_saturation_scale'] = actor.steering_saturation
    actor = actor.to('cpu').eval()
    with torch.no_grad():
        actor.memory.weight_ih_l0[:, -1].zero_()
    module = torch.jit.script(actor)
    torch.jit.save(module, str(output), _extra_files={'metadata.json': json.dumps(metadata)})
    return metadata


class SequenceData:
    def __init__(self, paths, real_path=None, seed=9401, max_speed=6.):
        self.episodes = []
        for path in paths:
            for file in sorted(path.glob('episode*/episode.npz')):
                ep = dict(np.load(file))
                if len(ep['scans']) >= 60:
                    self.episodes.append(ep)
        if not self.episodes:
            raise ValueError('No complete simulated teacher episodes')
        self.real = dict(np.load(real_path)) if real_path else None
        self.rng = np.random.RandomState(seed)
        if not np.isfinite(max_speed) or max_speed <= 0:
            raise ValueError('Sequence maximum speed must be finite and positive')
        self.max_speed = float(max_speed)

    def batch(self, batch=16, steps=48):
        xs, previous, ys, weights = [], [], [], []
        for _ in range(batch):
            real = self.real is not None and self.rng.rand() < .1
            ep = self.real if real else self.episodes[self.rng.randint(len(self.episodes))]
            choice = self.rng.rand()
            hard = np.flatnonzero(abs(ep['actions'][:, 0])>.2)
            if choice<.2:
                start=0
            elif choice<.55 and len(hard):
                start=int(np.clip(self.rng.choice(hard)-steps//2,0,len(ep['scans'])-steps))
            else:
                start=self.rng.randint(max(1,len(ep['scans'])-steps+1))
            current = np.arange(start, start+steps)
            indices = np.maximum(0, current[:, None]-np.arange(3, -1, -1))
            xs.append(ep['scans'][indices].reshape(steps, 4320))
            y = ep['actions'][current].copy(); pv = ep['previous'][current].copy()
            for a in [y, pv]:
                a[:, 0] /= .48
                a[:, 1] = a[:, 1]/(self.max_speed*.5)-1.
            previous.append(pv); ys.append(y)
            weight = np.tile([1., .2] if real else [1., 1.], (steps, 1))
            weight[:,0] *= 1.+2.*abs(y[:,0])
            if start > 0:
                weight[:16] = 0.
            weights.append(weight)
        return (np.asarray(a, dtype=np.float32) for a in (xs, previous, ys, weights))


def real_labels(directory, output):
    z = dict(np.load(directory/'extracted.npz'))
    obs = np.load(directory/'observations.npz')['obs']
    scan_ids = {int(h): i for i, h in enumerate(z['stamp'])}
    cmd_ids = {int(h): i for i, h in enumerate(z['_drive_headers'])}
    scans, actions, previous = [], [], []
    for h in z['_agent_prediction_headers']:
        if int(h) not in scan_ids or int(h) not in cmd_ids:
            continue
        i = cmd_ids[int(h)]
        scans.append(obs[scan_ids[int(h)]])
        actions.append(z['_drive'][i, 1:3]); previous.append(z['_drive'][max(i-1, 0), 1:3])
    np.savez_compressed(output, scans=np.asarray(scans, dtype=np.float32),
                        actions=np.asarray(actions, dtype=np.float32),
                        previous=np.asarray(previous, dtype=np.float32))
    return dict(rows=len(scans), source=directory.name,
                sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                speed_loss_weight=.2, batch_probability=.1,
                note='Successful cap3 drive only. Contains oscillatory labels; auxiliary, not an optimal teacher.')


def train(actor, data, device, updates, lr, log, stage):
    actor.to(device).train()
    optimizer = torch.optim.AdamW(actor.parameters(), lr=lr, weight_decay=1e-5)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, updates, eta_min=lr*.2)
    losses = []; start = time.monotonic()
    for step in range(1, updates+1):
        x, previous, y, weight = data.batch()
        x = torch.from_numpy(x).to(device)
        previous = torch.from_numpy(previous).to(device)
        y = torch.from_numpy(y).to(device)
        weight = torch.from_numpy(weight).to(device, dtype=torch.float32)
        # One episode-local noise process; no temporal average delays the signal.
        x = (x+.004*torch.randn_like(x)).clamp(0., 30.)
        dt = torch.full((*previous.shape[:2], 1), .025, device=device)
        hidden = torch.zeros(1, len(x), actor.hidden_size, device=device)
        candidate,_ = actor.candidate_sequence(x,previous,dt,hidden)
        predicted=actor.limit_commands(candidate,previous)
        # Burn in random subsequences; include startup frames when start==0.
        e = (predicted-y).square()
        loss = (e*weight*torch.tensor([6., 1.], device=device)).mean()
        if actor.command_limits:
            # Fit absolute targets too, so a saturated rate bound cannot hide
            # a poor candidate action behind zero clipped-action error.
            loss += .5*((candidate-y).square()*weight*torch.tensor([6.,1.],device=device)).mean()
        difference = (torch.diff(predicted, dim=1)-torch.diff(y, dim=1)).square()
        loss += .2*(difference*weight[:, 1:]*torch.tensor([6., 1.], device=device)).mean()
        optimizer.zero_grad(set_to_none=True); loss.backward()
        torch.nn.utils.clip_grad_norm_(actor.parameters(), 1.)
        optimizer.step(); schedule.step(); losses.append(float(loss.detach()))
        if step % 100 == 0 or step == updates:
            row = dict(stage=stage, step=step, updates=updates,
                       loss=float(np.mean(losses[-100:])), elapsed_s=time.monotonic()-start)
            log.write(json.dumps(row)+'\n'); log.flush(); print('[Train]', json.dumps(row), flush=True)
    actor.eval()


def offline_replay(policy, directory):
    z = dict(np.load(directory/'extracted.npz'))
    obs = np.load(directory/'observations.npz')['obs']
    scans = {int(h): i for i, h in enumerate(z['stamp'])}
    cmds = {int(h): i for i, h in enumerate(z['_drive_headers'])}
    runner = StandalonePolicy(policy)
    rows = []
    for row, h in zip(z['_agent_prediction'], z['_agent_prediction_headers']):
        h = int(h)
        if h not in scans or h not in cmds:
            continue
        actual = z['_drive'][cmds[h], 1:3]
        predicted = runner.predict(obs[scans[h]], float(row[0]))
        # Recorded previous command preserves the observed closed-loop history.
        runner.record_command(*actual)
        rows.append(np.r_[row[0], predicted, actual])
    a = np.array(rows); error = a[:, 1:3]-a[:, 3:5]
    return dict(source=directory.name, rows=len(a),
                steering_rmse_rad=float(np.sqrt(np.mean(error[:, 0]**2))),
                speed_rmse_mps=float(np.sqrt(np.mean(error[:, 1]**2))),
                note='Off-policy fixed observations/recorded previous commands; no collision or lap-time guarantee.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, default=ROOT/'results/imitation'/NAME)
    p.add_argument('--plant', type=Path, default=REPO/'reports/model9_response_identification_20261204.json')
    p.add_argument('--real-train', type=Path, default=REPO.parent/'drive_model8_response_active_limit3_20261203_165314_analysis')
    p.add_argument('--real-heldout', type=Path, default=REPO.parent/'drive_model8_response_active_limit6_20261203_171510_analysis')
    p.add_argument('--workers', type=int, default=4)
    p.add_argument('--initial-updates', type=int, default=1600)
    p.add_argument('--round-updates', type=int, default=800)
    p.add_argument('--rounds', type=int, default=2)
    p.add_argument('--collect-episodes', type=int, default=32)
    p.add_argument('--lookahead', type=float, default=.7)
    p.add_argument('--lateral-acceleration', type=float, default=4.)
    p.add_argument('--horizon-scale', type=float, default=1.)
    p.add_argument('--steering-slew', type=float, default=3.5)
    p.add_argument('--mpc-teacher', action='store_true')
    p.add_argument('--reuse-complete-base', type=Path,
                   help='Reuse only complete episodes from an audited earlier collection; record all rejected trials')
    cli = p.parse_args()
    run = cli.output.resolve(); run.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(1); torch.manual_seed(9401); np.random.seed(9401); random.seed(9401)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    plant_report = json.loads(cli.plant.read_text()); base = plant_report['parameters']
    teacher = dict(tlad=cli.lookahead, lateral_acceleration=cli.lateral_acceleration,
                   horizon_scale=cli.horizon_scale, steering_slew=cli.steering_slew,
                   mpc=cli.mpc_teacher)
    backup = run/'backup'; backup.mkdir()
    source_names = ['train_response_policy.py', 'utils/response_learning.py',
                    'utils/response_rollouts.py', 'algorithm/imitation/response_policy.py',
                    'utils/rule_based.py', 'utils/speed_profile.py']
    for name in source_names:
        dst = backup/name; dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(ROOT/name, dst)
    shutil.copy2(cli.plant, backup/'response_identification.json')
    protocol = dict(started_at=datetime.now().astimezone().isoformat(),
        device=str(device), seed=9401, command_speed_cap_mps=6., teacher=teacher,
        physical_vehicle_validated=False, map='Qualifying_20261201',
        identification_source=plant_report['training_source'],
        heldout_real_source=plant_report['heldout_source'],
        selection_seeds=list(range(9700, 9708)), final_seeds=list(range(9800, 9816)),
        source_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in source_names},
        method='Recurrent final-command BC + simulated on-policy teacher aggregation; auxiliary successful cap3 labels',
        reference='https://proceedings.mlr.press/v15/ross11a.html')
    (run/'protocol.json').write_text(json.dumps(protocol, indent=2)+'\n')
    datasets = []
    destination = run/'data/base'
    if cli.reuse_complete_base:
        old = cli.reuse_complete_base.resolve()
        collection = old.parents[1]/'teacher_collection.json'
        original = json.loads(collection.read_text())
        if sum(r['outcome']=='complete' for r in original)<.9*len(original):
            raise RuntimeError('Too many failed source episodes; revalidate the teacher')
        for ep in old.glob('episode*'):
            row=json.loads((ep/'episode.json').read_text())
            if row['outcome']=='complete':
                shutil.copytree(ep,destination/ep.name)
        protocol['reused_base']=dict(source=str(old),
            original_protocol=json.loads((old.parents[1]/'protocol.json').read_text()),
            collection_sha256=hashlib.sha256(collection.read_bytes()).hexdigest(),
            total_attempts=len(original),accepted=sum(r['outcome']=='complete' for r in original),
            rejected=[r['seed'] for r in original if r['outcome']!='complete'])
        shutil.copy2(collection,run/'teacher_collection_source.json')
    else:
        jobs = [make_job(9400+i, randomized_parameters(base, 9400+i), teacher, 2,
                         destination/f'episode{i:04d}', jitter=True) for i in range(cli.collect_episodes)]
        summary, _ = jobs_run(jobs, cli.workers, run/'teacher_collection.json')
        if summary['completed'] != summary['episodes']:
            raise RuntimeError('Expert collection failed. Tune/verify teacher before accepting a base dataset.')
    datasets.append(destination)
    real = run/'data/real_train.npz'
    protocol['real_labels'] = real_labels(cli.real_train, real)
    warm = next((ROOT/'results/imitation').glob('8_*/sim2real/driving_policy.ts'))
    protocol['warm_start_sha256'] = hashlib.sha256(warm.read_bytes()).hexdigest()
    (run/'protocol.json').write_text(json.dumps(protocol, indent=2)+'\n')
    actor = ResponsePolicy(); actor.initialize_from_model8(torch.jit.load(str(warm), map_location='cpu'))
    best_key, best_stage, stages = None, None, []
    selected = run/'sim2real/driving_policy.ts'
    with (run/'training.jsonl').open('w') as log:
        for stage in range(cli.rounds+1):
            if stage:
                actor.load_state_dict(torch.load(run/'best_weights.pt', map_location='cpu'))
                destination = run/f'data/recovery{stage}'
                jobs = [make_job(10000+stage*100+i, randomized_parameters(base, 10000+stage*100+i),
                        teacher, 2, destination/f'episode{i:04d}', selected,
                        beta=.3 if stage==1 else .15, jitter=True) for i in range(cli.collect_episodes)]
                recovery_summary, _ = jobs_run(jobs, cli.workers, run/f'recovery{stage}.json')
                if recovery_summary['completed'] == 0:
                    raise RuntimeError('No valid recovery episodes')
                datasets.append(destination)
            data = SequenceData(datasets, real, seed=9401+stage)
            train(actor, data, device, cli.initial_updates if stage==0 else cli.round_updates,
                  8e-5 if stage==0 else 4e-5, log, stage)
            path = run/f'stages/{stage}/driving_policy.ts'
            export(actor, path)
            jobs = [make_job(seed, randomized_parameters(base, seed), teacher, 3,
                             policy=path, jitter=True) for seed in protocol['selection_seeds']]
            development, _ = jobs_run(jobs, cli.workers, run/f'stages/{stage}/development.json')
            key = (development['completed'], -(development['mean_lap_s'] or 1e6))
            if best_key is None or key > best_key:
                best_key, best_stage = key, stage
                torch.save(actor.state_dict(), run/'best_weights.pt')
                export(actor, selected)
            stages.append(dict(stage=stage, development=development, best_stage=best_stage))
            (run/'stages.json').write_text(json.dumps(stages, indent=2)+'\n')
    final_jobs = [make_job(seed, randomized_parameters(base, seed, strength=1.25), teacher, 5,
                          policy=selected, jitter=True) for seed in protocol['final_seeds']]
    final, _ = jobs_run(final_jobs, cli.workers, run/'evaluation_final.json')
    # Matched-seed baselines get the same response family, starts and lap rule.
    baselines = {}
    for mode in ['raw', 'corrected']:
        jobs = [make_job(seed, randomized_parameters(base, seed, strength=1.25), teacher, 5,
                         policy=warm, jitter=True, baseline=mode) for seed in protocol['final_seeds']]
        baselines[mode], _ = jobs_run(jobs, cli.workers, run/f'evaluation_model8_{mode}.json')
    result = dict(model_number=9, selected_stage=best_stage, final=final, baselines=baselines,
        artifact=str(selected.relative_to(REPO)), sha256=hashlib.sha256(selected.read_bytes()).hexdigest(),
        heldout_real_action_replay=offline_replay(selected, cli.real_heldout),
        physical_vehicle_validated=False, closed_loop_simulation_passed=final['completed']==final['episodes'],
        external_response_compensation=False, enable_speed_limiter_for_comparison=False,
        limitations=['Known map only; effective plant fit is not independent physical truth.',
                     'Electrical current, battery limits and tire saturation are not identified.',
                     'Simulation completion does not establish real-vehicle collision avoidance.'])
    (run/'sim2real/deployment.json').write_text(json.dumps(result, indent=2)+'\n')
    (REPO/'reports/model9_response_training_20261204.json').write_text(json.dumps(result, indent=2)+'\n')
    print('[Final]', json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
