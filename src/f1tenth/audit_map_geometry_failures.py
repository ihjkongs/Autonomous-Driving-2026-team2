"""Observe pre-TTC poses without changing the frozen collision rule or policy.

Native TTC sets velocity AND yaw to zero on termination. Body clearance measured
after that mutation is not the physical pre-contact orientation. Replay records
the pre-check state, while leaving the original check and its outcome intact.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
import json
from multiprocessing import get_context
from pathlib import Path
import types

import numpy as np
import torch

from train_clearance_rl import REPO, ROOT, StandalonePolicy, sha
from evaluate_clearance_speed_caps import capped_command, evaluate_episode
from utils.map_perturbation import PerturbedMapEnvironment
from search_clearance_policy import write


def observe(file):
    import evaluate_clearance_speed_caps as evaluator
    torch.set_num_threads(1)
    expected = json.loads(Path(file).read_text())
    env = PerturbedMapEnvironment(expected['map_yaml'], noise=expected['noise_sigma_m'])
    original_reset = env.reset
    events = []

    def reset(*args, **kwargs):
        result = original_reset(*args, **kwargs)
        old_check = env.car.check_ttc

        def check(car, scan):
            before = car.state.copy()
            flag = old_check(scan)
            if flag:
                gap = float(env.geometry.distance([before[:2]], [before[4]])[0])
                events.append(dict(step=env.steps+1, pre_ttc_state=before.tolist(),
                    body_gap_before_native_state_reset_m=gap,
                    actual_body_contact=gap <= 1e-9,
                    native_ttc_threshold_s=car.ttc_thresh,
                    min_lidar_range_m=float(np.min(scan))))
            return flag

        env.car.check_ttc = types.MethodType(check, env.car)
        return result

    env.reset = reset
    evaluator.ENV = env
    try:
        actual = evaluate_episode((expected['policy'], expected['policy_sha256'], expected['seed'],
            expected['parameters'], expected['command_speed_cap_mps'], expected['required_laps']))
        exact = actual['outcome'] == expected['outcome'] and actual['steps'] == expected['steps'] and np.array_equal(actual['trace'], expected['trace'])
        if not exact:
            raise RuntimeError(f'Observer changed replay: {file}')
        contact = any(e['actual_body_contact'] for e in events)
        # If native TTC did not stop it first, the environment's post-step body
        # check is valid because it still has the original yaw orientation.
        if not events:
            contact = actual['minimum_body_clearance_40hz_m'] <= 1e-9
        return dict(episode_file=str(Path(file).relative_to(REPO)), case=expected['case'],
            world=expected['world'], cap=expected['command_speed_cap_mps'], seed=expected['seed'],
            exact_original_trajectory_and_outcome_reproduced=exact, outcome=actual['outcome'],
            progress_laps=actual['progress_laps'], native_ttc_events=events,
            confirmed_body_contact_at_termination=contact,
            native_ttc_only_at_termination=bool(events) and not contact,
            reported_post_ttc_body_gap_m=actual['trace'][-1][-1],
            policy_sha256=expected['policy_sha256'])
    finally:
        env.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, default=2)
    cli = parser.parse_args()
    directory = ROOT/'results/model24_map_geometry_20261205/episodes'
    cache = ROOT/'results/model24_map_geometry_20261205/failure_audit'
    cases = []
    for file in sorted(directory.rglob('*.json')):
        row = json.loads(file.read_text())
        if row['outcome'] != 'complete':
            cases.append(file)
    digest = sha(Path(__file__))
    results, pending = [], []
    for file in cases:
        key = '_'.join(file.relative_to(directory).parts)
        target = cache/key
        if target.exists():
            record = json.loads(target.read_text())
            if record['observer_source_sha256'] != digest or record['episode_sha256'] != sha(file):
                raise RuntimeError('Changed replay audit inputs')
            results.append(record)
        else:
            pending.append((file, target))
    with ProcessPoolExecutor(cli.workers, mp_context=get_context('spawn')) as pool:
        futures = {pool.submit(observe, str(file)): (file, target) for file, target in pending}
        for future in as_completed(futures):
            file, target = futures[future]
            record = future.result()
            record.update(observer_source_sha256=digest, episode_sha256=sha(file))
            write(target, record)
            results.append(record)
            print('[Replay]', record['case'], record['world'], record['cap'], record['seed'],
                  'body_contact', record['confirmed_body_contact_at_termination'], flush=True)
    results.sort(key=lambda r: r['episode_file'])
    report = dict(observer_source_sha256=digest, failures_audited=len(results),
        all_replays_exact=all(r['exact_original_trajectory_and_outcome_reproduced'] for r in results),
        confirmed_body_contact_at_termination=sum(r['confirmed_body_contact_at_termination'] for r in results),
        native_ttc_only_at_termination=sum(r['native_ttc_only_at_termination'] for r in results),
        original_collision_rule_preserved=True, policy_or_map_changed=False,
        caveat='Native TTC is a predicted imminent-contact event, not proof of overlap. Continued driving after a TTC-only stop was not evaluated.',
        results=results, finished_at=datetime.now().astimezone().isoformat())
    write(REPO/'reports/model24_map_geometry_failure_audit_20261205.json', report)
    print('[Done]', report['failures_audited'], report['confirmed_body_contact_at_termination'], report['native_ttc_only_at_termination'], flush=True)


if __name__ == '__main__':
    main()
