"""Measure every40Hz raw speed output without changing frozen policy behavior."""
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import torch

from train_response_policy import REPO, initialize_worker
from utils.response_rollouts import make_job, rollout


def measure(job):
    from f1tenth_stack.standalone_policy import StandalonePolicy
    original = StandalonePolicy.predict
    speeds = []
    def observed(self, scan, now):
        action = original(self, scan, now)
        speeds.append(action[1])
        return action
    StandalonePolicy.predict = observed
    try:
        row = rollout(job)
    finally:
        StandalonePolicy.predict = original
    values = np.asarray(speeds)
    row['raw_output_speed_audit'] = dict(count=len(values), max_mps=float(values.max()),
        mean_mps=float(values.mean()), fraction_above6=float(np.mean(values>6.)),
        fraction_above7=float(np.mean(values>7.)))
    return row


def main():
    run = next((REPO/'src/f1tenth/results/imitation').glob('10_*'))
    frozen = json.loads((run/'frozen_selection.json').read_text())
    policy = run/'sim2real/driving_policy.ts'
    if hashlib.sha256(policy.read_bytes()).hexdigest() != frozen['artifact_sha256']:
        raise ValueError('Selected policy changed')
    plant = REPO/'reports/data/model9_independent_raw8_erpm_response_20261204/plant.json'
    parameters = json.loads(plant.read_text())['parameters']
    old = json.loads((run/'evaluation/independent_raw8_erpm/model10_cap8.json').read_text())
    teacher = json.loads((run/'protocol.json').read_text())['teacher']
    jobs = [make_job(row['seed'], parameters, teacher, 5, policy=policy, jitter=True, speed_cap=8.)
            for row in old]
    with ProcessPoolExecutor(4, mp_context=get_context('spawn'), initializer=initialize_worker) as pool:
        rows = list(pool.map(measure, jobs))
    for a, b in zip(old, rows):
        if a['seed']!=b['seed'] or a['elapsed_s']!=b['elapsed_s'] or a['outcome']!=b['outcome'] or not np.array_equal(a['trace'], b['trace']):
            raise RuntimeError('Observation changed rollout behavior')
    stats = [r['raw_output_speed_audit'] for r in rows]
    total = sum(s['count'] for s in stats)
    result = dict(policy_sha256=frozen['artifact_sha256'], command_cap_mps=8.,
        independent_plant_sha256=hashlib.sha256(plant.read_bytes()).hexdigest(),
        episodes=len(rows), all_original_trajectories_exactly_reproduced=True,
        evaluation_samples=total, max_raw_command_speed_mps=max(s['max_mps'] for s in stats),
        fraction_raw_speed_above6=sum(s['fraction_above6']*s['count'] for s in stats)/total,
        fraction_raw_speed_above7=sum(s['fraction_above7']*s['count'] for s in stats)/total,
        every_policy_step_observed=True, rows=[dict(seed=r['seed'], **r['raw_output_speed_audit']) for r in rows])
    (run/'speed_command_audit.json').write_text(json.dumps(result, indent=2)+'\n')
    (REPO/'reports/model10_response_8mps_command_audit_20261204.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    main()
