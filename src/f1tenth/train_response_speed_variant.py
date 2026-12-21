"""Model10: repeat the Model9 learning procedure with an 8m/s speed ceiling.

Vehicle response, lateral4 teacher, lookahead, command slew, LiDAR and GRU stay
fixed. Independent raw-Model8 plants are never used for labels or selection.
The existing Model9 policy and its training output are read-only references.
"""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import random
import shutil
import time

import numpy as np
import torch

from algorithm.imitation.response_policy import ResponsePolicy
from finalize_response_policy import assert_independent
from train_response_policy import REPO, ROOT, SequenceData, export, jobs_run, train
from utils.response_learning import randomized_parameters
from utils.response_rollouts import make_job

NAME = '10_bc_gru_qualifying_realresponse_8mps_avgpool4_270pts_4frames'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2)+'\n')


def compare_rows(rows, label, original_rows):
    paired = []
    for a, b in zip(original_rows, rows):
        if a['seed'] != b['seed'] or a['parameters'] != b['parameters'] or not np.allclose(a['initial_pose'], b['initial_pose']):
            raise ValueError('Comparison requires identical starts and vehicle response')
        if a['outcome'] == b['outcome'] == 'complete':
            paired.append((a, b))
    return dict(comparison=label, common_completed=len(paired),
        model9_lap_s=float(np.mean([a['elapsed_s']/a['required_laps'] for a, b in paired])) if paired else None,
        variant_lap_s=float(np.mean([b['elapsed_s']/b['required_laps'] for a, b in paired])) if paired else None)


def reference_scenarios(model9_run):
    """Use the actual stored plant draws, not today's random-number recipe."""
    files = [model9_run/'teacher_collection_source.json',
             model9_run/'recovery1.json', model9_run/'recovery2.json']
    return [json.loads(file.read_text()) for file in files], {file.name: sha(file) for file in files}


def audit_base_teacher(run, teacher, reference, model9_run, workers):
    original = next(row for row in reference if row['outcome'] == 'complete')
    seed = original['seed']; destination = run/'audit_model9_cap6/episode'
    _, rows = jobs_run([make_job(seed, original['parameters'], teacher, 2, destination,
        jitter=True, speed_cap=6., teacher_version='model9_base_archive')], workers,
        run/'audit_model9_cap6/rollout.json')
    source = next(ep for ep in (model9_run/'data/base').glob('episode*')
                  if json.loads((ep/'episode.json').read_text())['seed'] == seed)
    old, new = np.load(source/'episode.npz'), np.load(destination/'episode.npz')
    checks = {key: bool(np.array_equal(old[key], new[key])) for key in ('scans', 'actions', 'previous', 'applied')}
    checks['initial_pose'] = rows[0]['initial_pose'] == original['initial_pose']
    checks['vehicle_parameters'] = rows[0]['parameters'] == original['parameters']
    write(run/'audit_model9_cap6/result.json', checks)
    if not all(checks.values()):
        raise RuntimeError('Historical Model9 base teacher does not exactly reproduce its stored labels')


def collect_base(run, protocol, base, teacher, workers, reference):
    accepted, rows = [], []
    # Model9's chosen base contained30 completed two-lap episodes. Match that
    # episode count; preserve every attempted/failed run, take seeds in order.
    for round_index, start in enumerate((9400, 9432)):
        scenarios = reference if round_index == 0 else [
            dict(seed=9432+i, parameters=row['parameters']) for i, row in enumerate(reference)]
        jobs = [make_job(row['seed'], row['parameters'], teacher, 2,
                    run/f'data/collection/episode{row["seed"]:05d}', jitter=True, speed_cap=8.,
                    teacher_version='model9_base_archive') for row in scenarios]
        _, batch = jobs_run(jobs, workers, run/f'teacher_collection_{start}.json')
        if round_index == 0:
            for old, new in zip(reference, batch):
                if old['parameters'] != new['parameters'] or old['initial_pose'] != new['initial_pose']:
                    raise RuntimeError('Base teacher response/start conditions changed')
        rows.extend(batch)
        accepted = [r for r in rows if r['outcome'] == 'complete'][:30]
        if len(accepted) == 30:
            break
    write(run/'teacher_collection.json', rows)
    protocol['teacher_collection'] = dict(attempts=len(rows),
        completed=sum(r['outcome']=='complete' for r in rows), accepted=len(accepted),
        rejected_seeds=[r['seed'] for r in rows if r['outcome']!='complete'],
        accepted_seeds=[r['seed'] for r in accepted],
        rule='First30 complete two-lap episodes, max64 attempts. First32 use exact original Model9 response draws and starts; extra32 reuse those response draws with fresh jitter seeds. Failures never label BC.')
    write(run/'protocol.json', protocol)
    if len(accepted) < 30:
        raise RuntimeError('Fewer than30 verified expert episodes; do not train on failed demonstrations')
    for row in accepted:
        source = run/f'data/collection/episode{row["seed"]:05d}'
        shutil.copytree(source, run/f'data/base/episode{row["seed"]:05d}')
    return accepted


def label_stats(path):
    actions = np.concatenate([np.load(p)['actions'] for p in path.glob('episode*/episode.npz')])
    speeds = actions[:, 1]
    return dict(rows=len(actions), mean_command_speed_mps=float(np.mean(speeds)),
                max_command_speed_mps=float(np.max(speeds)),
                command_speed_p95_mps=float(np.quantile(speeds, .95)),
                fraction_command_above6=float(np.mean(speeds > 6.)),
                fraction_command_above7=float(np.mean(speeds > 7.)))


def frozen_evaluations(run, protocol, base, teacher, workers):
    selected = run/'sim2real/driving_policy.ts'
    model9 = next(run.parent.glob('9_*/sim2real/driving_policy.ts'))
    baseline_hash, variant_hash = sha(model9), sha(selected)
    independent = REPO/'reports/data/model9_independent_raw8_erpm_response_20261204/plant.json'
    alternate = REPO/'reports/data/model9_independent_raw8_response_20261204/plant.json'
    for key, file in [('independent_plant', independent), ('alternate_plant', alternate)]:
        if sha(file) != protocol['inputs'][key]:
            raise ValueError('Independent simulator changed during training')
    results, paired, rows_by_group = {}, {}, {}
    worlds = [('independent_raw8_erpm', json.loads(independent.read_text())['parameters'], list(range(21000, 21012))),
              ('alternate_raw8_lidar', json.loads(alternate.read_text())['parameters'], list(range(21000, 21012)))]
    # Freeze model bytes before exposing any independent response result.
    frozen = dict(selected_stage=protocol['selected_stage'], artifact_sha256=variant_hash,
        model9_sha256=baseline_hash, selection_seeds=protocol['selection_seeds'],
        final_stress_seeds=protocol['final_seeds'], independent_seeds=list(range(21000, 21012)),
        cases=['model9_cap6', 'model10_cap6', 'model10_cap8'],
        no_selection_from_final_scores=True, physical_vehicle_validated=False)
    write(run/'frozen_selection.json', frozen)
    for world, parameters, seeds in worlds:
        for name, policy, cap in [('model9_cap6', model9, 6.), ('model10_cap6', selected, 6.), ('model10_cap8', selected, 8.)]:
            key = f'{world}/{name}'
            results[key], rows_by_group[key] = jobs_run([
                make_job(seed, parameters, teacher, 5, policy=policy, jitter=True, speed_cap=cap)
                for seed in seeds], workers, run/f'evaluation/{key}.json')
        reference = rows_by_group[f'{world}/model9_cap6']
        for name in ('model10_cap6', 'model10_cap8'):
            paired[f'{world}/{name}'] = compare_rows(rows_by_group[f'{world}/{name}'], name, reference)
    # A replay of the SAME old reference verifies that cap parameterization did
    # not silently change the existing simulator's six-metre-per-second test.
    old_reference = json.loads((independent.parent/'model9_cap6.json').read_text())
    repeated = rows_by_group['independent_raw8_erpm/model9_cap6']
    exact_reference = all(a['outcome']==b['outcome'] and a['elapsed_s']==b['elapsed_s'] and
                          np.allclose(a['trace'], b['trace'], atol=1e-10, rtol=0.)
                          for a, b in zip(old_reference, repeated))
    if not exact_reference:
        raise RuntimeError('Reference Model9 rollout changed; audit before claiming a matched comparison')
    for name, policy, cap in [('model9_cap6', model9, 6.), ('model10_cap8', selected, 8.)]:
        key = f'training_response_stress/{name}'
        results[key], rows_by_group[key] = jobs_run([
            make_job(seed, randomized_parameters(base, seed, 1.25), teacher, 5,
                     policy=policy, jitter=True, speed_cap=cap) for seed in protocol['final_seeds']],
            workers, run/f'evaluation/{key}.json')
    if sha(model9) != baseline_hash or sha(selected) != variant_hash:
        raise RuntimeError('Frozen model changed during final evaluation')
    result = dict(model_number=10, parent_experiment=9, command_speed_cap_mps=8.,
        artifact=str(selected.relative_to(REPO)), sha256=variant_hash,
        protocol=protocol, selection=frozen, results=results, paired_completed=paired,
        teacher_labels=dict(model10=label_stats(run/'data/base'),
                            model9=label_stats(model9.parents[1]/'data/base')),
        reference_rollout_exactly_reproduced=exact_reference,
        physical_vehicle_validated=False, external_response_compensation=False,
        external_speed_limiter=False,
        limitations=['8m/s is a command ceiling, not a constant or guaranteed achieved vehicle speed.',
                     'Lateral4, planning/command acceleration2 and deceleration settings are unchanged.',
                     'Independent plant coefficients were fitted from uncorrected Model8 cap3 records; cap6/8 are extrapolation.',
                     'Alternate ICP-speed-based plant is also reported; simulator uncertainty is not hidden.',
                     'No tire saturation, current faults or battery regeneration limits identified.',
                     'Same map and LiDAR-only learner; not a general-track or real-vehicle completion claim.',
                     'Per-group lap averages use completed trials. Paired comparisons restrict to common completions.'])
    write(run/'sim2real/deployment.json', result)
    write(REPO/'reports/model10_response_8mps_training_20261204.json', result)
    print('[FINAL]', json.dumps(results), flush=True)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, default=ROOT/'results/imitation'/NAME)
    p.add_argument('--workers', type=int, default=4)
    cli = p.parse_args(); run = cli.output.resolve()
    run.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(1); torch.manual_seed(9401); np.random.seed(9401); random.seed(9401)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model9 = next((ROOT/'results/imitation').glob('9_*/sim2real/driving_policy.ts'))
    old_protocol = json.loads((model9.parents[1]/'protocol.json').read_text())
    reference, reference_hashes = reference_scenarios(model9.parents[1])
    plant_source = model9.parents[1]/'backup/response_identification.json'
    plant = json.loads(plant_source.read_text()); base = plant['parameters']
    teacher = old_protocol['teacher'].copy()
    backup = run/'backup'; backup.mkdir()
    names = ['train_response_speed_variant.py', 'train_response_policy.py',
             'algorithm/imitation/response_policy.py', 'utils/response_learning.py',
             'utils/response_rollouts.py', 'utils/model9_reference_teacher.py', 'utils/rule_based.py', 'utils/speed_profile.py',
             'configs/experiment_qualifying_selected_6mps.yaml']
    for name in names:
        target = backup/name; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT/name, target)
    shutil.copy2(plant_source, backup/'response_identification.json')
    for file in reference_hashes:
        shutil.copy2(model9.parents[1]/file, backup/file)
    protocol = dict(started_at=datetime.now().astimezone().isoformat(), device=str(device), seed=9401,
        model_number=10, parent_model9_sha256=sha(model9), command_speed_cap_mps=8.,
        teacher=teacher, vehicle_parameters=base, selection_seeds=list(range(22000, 22012)),
        final_seeds=list(range(23000, 23024)),
        initial_updates=1600, round_updates=800, rounds=2, source_sha256={name: sha(ROOT/name) for name in names},
        inputs=dict(training_plant=sha(plant_source),
            independent_plant=sha(REPO/'reports/data/model9_independent_raw8_erpm_response_20261204/plant.json'),
            alternate_plant=sha(REPO/'reports/data/model9_independent_raw8_response_20261204/plant.json')),
        original_training_scenarios_sha256=reference_hashes,
        base_teacher_version='Historical Model9 base0.8s/50ms MPC, audited by exact cap6 replay',
        recovery_teacher_version='Current delayed-history1s/25ms MPC, matching stored Model9 recovery source',
        changes=['Expert speed ceiling6->8', 'Policy physical output0..6->0..8',
                 'Training target/previous-command normalization uses the matching speed range'],
        unchanged=['Lateral acceleration4', 'Lookahead0.8', 'MPC shooting teacher and footprint',
                   'Steering slew3.5', 'Command acceleration2/deceleration3', 'Actual stored Model9 vehicle response draws',
                   '4 chronological LiDAR frames, avgpool4, CNN+GRU96', 'Model8 physical warm start',
                   'Normalized BC loss, updates1600+800+800, real-cap3 auxiliary batches10% and speed weight0.2'],
        physical_vehicle_validated=False,
        independent_simulators_excluded_from_training=True)
    write(run/'protocol.json', protocol)
    audit_base_teacher(run, teacher, reference[0], model9.parents[1], cli.workers)
    collect_base(run, protocol, base, teacher, cli.workers, reference[0])
    real = run/'data/real_train.npz'
    source_real = model9.parents[1]/'data/real_train.npz'
    shutil.copy2(source_real, real)
    if sha(real) != old_protocol['real_labels']['sha256']:
        raise ValueError('Model9 auxiliary training data changed')
    protocol['real_labels'] = old_protocol['real_labels']
    warm = next(run.parent.glob('8_*/sim2real/driving_policy.ts'))
    if sha(warm) != old_protocol['warm_start_sha256']:
        raise ValueError('Model8 warm start changed')
    actor = ResponsePolicy(max_speed=8.)
    actor.initialize_from_model8(torch.jit.load(str(warm), map_location='cpu'))
    datasets = [run/'data/base']; stages = []; best = None; chosen = None
    selected = run/'sim2real/driving_policy.ts'
    with (run/'training.jsonl').open('w') as log:
        for stage in range(3):
            if stage:
                actor.load_state_dict(torch.load(run/'best_weights.pt', map_location='cpu'))
                destination = run/f'data/recovery{stage}'
                summary, _ = jobs_run([make_job(row['seed'], row['parameters'], teacher, 2,
                    destination/f'episode{i:04d}', selected, beta=.3 if stage==1 else .15,
                    jitter=True, speed_cap=8.) for i, row in enumerate(reference[stage])], cli.workers, run/f'recovery{stage}.json')
                if summary['completed'] == 0:
                    raise RuntimeError('No verified complete recovery demonstrations')
                datasets.append(destination)
            data = SequenceData(datasets, real, seed=9401+stage, max_speed=8.)
            train(actor, data, device, 1600 if stage==0 else 800,
                  8e-5 if stage==0 else 4e-5, log, stage)
            directory = run/f'stages/{stage}'; directory.mkdir(parents=True)
            torch.save(actor.state_dict(), directory/'weights.pt')
            export(actor, directory/'driving_policy.ts')
            development, _ = jobs_run([make_job(seed, randomized_parameters(base, seed),
                teacher, 3, policy=directory/'driving_policy.ts', jitter=True, speed_cap=8.)
                for seed in protocol['selection_seeds']], cli.workers, directory/'development.json')
            score = (development['completed'], -(development['mean_lap_s'] or 1e6))
            if best is None or score > best:
                best, chosen = score, stage
                torch.save(actor.state_dict(), run/'best_weights.pt')
                selected.parent.mkdir(exist_ok=True)
                shutil.copy2(directory/'driving_policy.ts', selected)
            stages.append(dict(stage=stage, development=development, best_stage=chosen))
            write(run/'stages.json', stages)
    training_seeds = [json.loads(file.read_text())['seed']
                      for file in (run/'data').glob('*/episode*/episode.json')]
    assert_independent(training_seeds, protocol['selection_seeds'], protocol['final_seeds'])
    if set(training_seeds+protocol['selection_seeds']+protocol['final_seeds']) & set(range(21000, 21012)):
        raise ValueError('Independent evaluation starts leaked into training/selection')
    protocol.update(selected_stage=chosen, stages=stages, training_seeds=sorted(set(training_seeds)),
                    trained_at=datetime.now().astimezone().isoformat())
    write(run/'protocol.json', protocol)
    result = frozen_evaluations(run, protocol, base, teacher, cli.workers)
    if sha(model9) != protocol['parent_model9_sha256']:
        raise RuntimeError('Original Model9 changed')
    plot_result(result)


def plot_result(result):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    cases = ['model9_cap6', 'model10_cap6', 'model10_cap8']
    labels = ['Model 9\nlimit 6', 'Model 10\nlimit 6', 'Model 10\nlimit 8']
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    for column, world in enumerate(('independent_raw8_erpm', 'alternate_raw8_lidar')):
        rows = [result['results'][f'{world}/{case}'] for case in cases]
        axes[0, column].bar(cases, [r['completed'] for r in rows], color=['#888888', '#2687b5', '#dc892d'])
        axes[0, column].set_xticks(range(3)); axes[0, column].set_xticklabels(labels)
        axes[0, column].set_ylim(0, 13); axes[0, column].set_ylabel('Completed five-lap episodes /12')
        axes[0, column].set_title(world)
        for i, r in enumerate(rows):
            axes[0, column].text(i, r['completed']+.15, str(r['completed']), ha='center')
        for i, r in enumerate(rows):
            if r['mean_lap_s'] is not None:
                axes[1, column].bar(i, r['mean_lap_s'], color=['#888888', '#2687b5', '#dc892d'][i])
                axes[1, column].text(i, r['mean_lap_s']+.25, f'{r["mean_lap_s"]:.2f}', ha='center')
        axes[1, column].set_xticks(range(3)); axes[1, column].set_xticklabels(labels)
        axes[1, column].set_ylabel('Mean lap [s], completed episodes only')
        if not any(r['mean_lap_s'] is not None for r in rows):
            axes[1, column].set_xlim(-.5, 2.5); axes[1, column].set_ylim(0, 1)
            axes[1, column].set_yticks([])
            axes[1, column].text(.5, .5, 'No completed trials\nLap time unavailable',
                                 ha='center', va='center', transform=axes[1, column].transAxes)
    fig.suptitle('Frozen Model 9 vs 8 m/s training variant (Model 10)\nSame independent response parameters and starts; high-speed extrapolation, NOT real driving')
    fig.tight_layout()
    path = REPO/'reports/figures/model10_response_8mps_training_20261204.png'
    fig.savefig(path, dpi=160); plt.close(fig)


if __name__ == '__main__':
    main()
