"""Frozen Model24 validation on bounded 5/10cm wall-position changes."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
import json
from multiprocessing import get_context
from pathlib import Path
import time

import numpy as np
import torch

from train_clearance_rl import MAP, REPO, ROOT, load_plants, sha, summary
from search_clearance_policy import write
from utils.map_perturbation import build_suite, PerturbedMapEnvironment
from utils.response_learning import randomized_parameters

CURRENT = None


def initialize():
    torch.set_num_threads(1)


def episode(job):
    import evaluate_clearance_speed_caps as evaluator
    global CURRENT
    signature = (job['map_yaml'], job['noise_sigma_m'])
    if CURRENT != signature:
        if evaluator.ENV is not None:
            evaluator.ENV.close()
        evaluator.ENV = PerturbedMapEnvironment(job['map_yaml'], noise=job['noise_sigma_m'])
        CURRENT = signature
    if sha(Path(job['map_yaml'])) != job['map_yaml_sha256']:
        raise RuntimeError('Changed test map YAML')
    if sha(Path(job['map_yaml']).parent/'map.png') != job['map_image_sha256']:
        raise RuntimeError('Changed test map raster')
    row = evaluator.evaluate_episode((job['policy'], job['policy_sha256'], job['seed'],
                                     job['parameters'], job['cap'], job['laps']))
    row.update(case=job['case'], world=job['world'],
               nominal_wall_displacement_m=job['nominal_wall_displacement_m'],
               map_yaml=job['map_yaml'], map_yaml_sha256=job['map_yaml_sha256'],
               map_image_sha256=job['map_image_sha256'], noise_sigma_m=job['noise_sigma_m'],
               protocol_sha256=job['protocol_sha256'])
    return row


def aggregate(rows):
    result = summary(rows)
    good = [r for r in rows if r['outcome'] == 'complete']
    flying = [t for r in good for t in r['flying_lap_times_s']]
    result.update(outcomes=dict(Counter(r['outcome'] for r in rows)),
        all_trials_complete=len(good) == len(rows),
        total_whole_laps=sum(r['whole_laps_completed'] for r in rows),
        flying_lap_mean_s=float(np.mean(flying)) if flying else None,
        minimum_successful_body_clearance_m=min((r['minimum_body_clearance_40hz_m'] for r in good), default=None))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, default=8)
    parser.add_argument('--prepare-only', action='store_true')
    cli = parser.parse_args()
    torch.set_num_threads(1)
    data = REPO/'reports/data/model24_map_geometry_20261205'
    manifest = data/'maps_manifest.json'
    if manifest.exists():
        cases = json.loads(manifest.read_text())
    else:
        cases = build_suite(MAP, data/'maps')
        write(manifest, cases)
    for case in cases:
        file = Path(case['map_yaml'])
        case.update(map_yaml_sha256=sha(file), map_image_sha256=sha(file.parent/'map.png'))
    policy = next((ROOT/'results/imitation').glob('24_*/sim2real/driving_policy.ts'))
    run = ROOT/'results/model24_map_geometry_20261205'
    run.mkdir(parents=True, exist_ok=True)
    sources = ['validate_map_geometry.py', 'utils/map_perturbation.py',
        'evaluate_clearance_speed_caps.py', 'utils/clearance_rl.py', 'utils/body_clearance.py',
        'utils/response_learning.py', 'utils/env.py', 'train_small_map_policy.py',
        'configs/experiment_qualifying_selected_6mps.yaml',
        'installation/f1tenth_gym/envs/base_classes.py',
        'installation/f1tenth_gym/envs/laser_models.py',
        '../f1tenth_ros/f1tenth_stack/f1tenth_stack/standalone_policy.py']
    source_hashes = {name: sha(ROOT/name) for name in sources}
    families, names = load_plants()
    seeds = list(range(266000, 266006))
    original_image = MAP.parent/'Qualifying_20261201_map.png'
    vesc = REPO/'src/f1tenth_ros/f1tenth_stack/config/vesc.yaml'
    protocol = dict(started_at=datetime.now().astimezone().isoformat(),
        model_number=24, policy=str(policy.relative_to(REPO)), policy_sha256=sha(policy),
        purpose='Independent wall geometry validation; no training, selection or weight edits',
        simulator='ResponseSim with unchanged fitted response installation',
        required_continuous_laps=10, speed_caps_mps=[6., 8.], seeds=seeds,
        cases=cases, original_map_yaml_sha256=sha(MAP), original_map_image_sha256=sha(original_image),
        vesc_config_sha256=sha(vesc), source_sha256=source_hashes,
        response_families=names, response_parameters=families,
        primary=dict(parameters=families[0], noise_sigma_m=0.),
        stress=dict(randomization_strength=1.25, family_cycle=[0, 1, 2, 0, 1, 2], noise_sigma_m=.008),
        paired_conditions='Identical six seeded starts, parameter sets and noise RNG across all maps/caps',
        map_rule='Changed raster used by both LiDAR/native collision and full-body clearance at40Hz',
        body_dimensions_m=[.57, .29], map_resolution_m=.05,
        scoring_centerline='Original centerline kept only for starts and lap counting; no teacher or route in policy input',
        expected_trials=len(cases)*2*2*len(seeds),
        per_trial_timeout_s=600., reset_between_laps=False,
        physical_vehicle_validated=False)
    pfile = data/'protocol.json'
    if pfile.exists():
        old = json.loads(pfile.read_text())
        for key in protocol:
            if key != 'started_at' and old[key] != protocol[key]:
                raise ValueError(f'Changed frozen geometry protocol: {key}')
        protocol = old
    else:
        write(pfile, protocol)
    protocol_hash = sha(pfile)
    if cli.prepare_only:
        print('[Prepared]', len(cases), 'maps;', protocol['expected_trials'], 'trials', flush=True)
        return
    pending, rows = [], {}
    for case in cases:
        for world in ['primary', 'stress']:
            for cap in [6., 8.]:
                for i, seed in enumerate(seeds):
                    params = families[0] if world == 'primary' else randomized_parameters(families[i%3], seed, 1.25).tolist()
                    job = dict(case=case['id'], world=world, map_yaml=case['map_yaml'],
                        map_yaml_sha256=case['map_yaml_sha256'], map_image_sha256=case['map_image_sha256'],
                        nominal_wall_displacement_m=case['nominal_wall_displacement_m'],
                        policy=str(policy), policy_sha256=protocol['policy_sha256'],
                        cap=cap, laps=10, seed=seed, parameters=params,
                        noise_sigma_m=0. if world == 'primary' else .008, protocol_sha256=protocol_hash)
                    key = f"{case['id']}/{world}/cap{int(cap)}/{seed}"
                    path = run/'episodes'/(key+'.json')
                    if path.exists():
                        row = json.loads(path.read_text())
                        if row['protocol_sha256'] != protocol_hash:
                            raise ValueError('Changed cached episode protocol')
                        rows[key] = row
                    else:
                        pending.append((key, path, job))
    start = time.monotonic()
    print('[Start]', len(pending), 'pending /', protocol['expected_trials'], flush=True)
    with ProcessPoolExecutor(cli.workers, mp_context=get_context('spawn'), initializer=initialize) as pool:
        futures = {pool.submit(episode, job): (key, path) for key, path, job in pending}
        for future in as_completed(futures):
            key, path = futures[future]
            row = future.result()
            write(path, row)
            rows[key] = row
            print('[Trial]', len(rows), '/', protocol['expected_trials'], key,
                  row['outcome'], round(row['progress_laps'], 3),
                  'elapsed', round(time.monotonic()-start, 1), flush=True)
    groups = defaultdict(list)
    amplitudes = defaultdict(list)
    for key in sorted(rows):
        row = rows[key]
        groups[f"{row['case']}/{row['world']}/cap{int(row['command_speed_cap_mps'])}"].append(row)
        amplitudes[f"{int(round(row['nominal_wall_displacement_m']*100)):02d}cm/cap{int(row['command_speed_cap_mps'])}"].append(row)
    results = {key: aggregate(group) for key, group in groups.items()}
    # Verify pairing explicitly, including deformed maps that failed.
    baseline = {(r['world'], r['command_speed_cap_mps'], r['seed']): r
                for r in rows.values() if r['case'] == '00cm_unchanged'}
    for row in rows.values():
        ref = baseline[(row['world'], row['command_speed_cap_mps'], row['seed'])]
        if row['initial_pose'] != ref['initial_pose'] or row['parameters'] != ref['parameters']:
            raise RuntimeError('Unpaired initial states')
    unchanged = dict(policy=sha(policy) == protocol['policy_sha256'],
        original_map=sha(original_image) == protocol['original_map_image_sha256'] and sha(MAP) == protocol['original_map_yaml_sha256'],
        vesc=sha(vesc) == protocol['vesc_config_sha256'],
        source=all(sha(ROOT/name) == digest for name, digest in source_hashes.items()),
        test_maps=all(sha(Path(c['map_yaml'])) == c['map_yaml_sha256'] and
                      sha(Path(c['map_yaml']).parent/'map.png') == c['map_image_sha256'] for c in cases))
    if not all(unchanged.values()):
        raise RuntimeError(f'Changed experiment inputs: {unchanged}')
    failures = [dict({k: v for k, v in row.items() if k != 'trace'},
                final_trace_sample=row['trace'][-1], episode_file=str((run/'episodes'/(key+'.json')).relative_to(REPO)))
                for key, row in sorted(rows.items()) if row['outcome'] != 'complete']
    report = dict(protocol=protocol, protocol_sha256=protocol_hash,
        results=results, amplitude_results={key: aggregate(group) for key, group in amplitudes.items()},
        overall=aggregate(list(rows.values())), failures=failures,
        all_conditions_passed=all(row['outcome'] == 'complete' for row in rows.values()),
        immutable_inputs_verified=unchanged, episodes_directory=str((run/'episodes').relative_to(REPO)),
        finished_at=datetime.now().astimezone().isoformat(),
        limitations=['Finite deterministic geometry suite, not a probability of real-world success.',
            'Known response families and hypothesized variations, no tyre/current/thermal model.',
            'Map deformation is rasterized at5cm; displacement audit uses densified raster boundaries.',
            'Four-corner inward construction can narrow a passage from both sides, up to twice the wall offset.',
            'Physical car not tested; failure cases are not silently replaced or used for training.'])
    output = REPO/'reports/model24_map_geometry_20261205.json'
    write(output, report)
    print('[Done]', output, json.dumps(report['overall']), flush=True)


if __name__ == '__main__':
    main()
