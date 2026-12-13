"""Maintainer-only: build an auditable LiDAR shape bank from two recorded laps.

The bank gates a bounded filter. It never emits steering, speed or a pose.
Laps three and four are excluded so they can be checked as held-out inputs.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from k9_profile import TRIAL, POLICY_SHA, add_stack
add_stack()
from f1tenth_stack.policy_input import scan_to_observation


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--analysis', type=Path, required=True)
    a = p.parse_args()
    info = json.loads((a.analysis/'inputs.json').read_text())
    metrics = json.loads((a.analysis/'extended_metrics.json').read_text())
    z = np.load(a.analysis/'inputs.npz', allow_pickle=False)
    rows = np.load(a.analysis/'localization_clean_core.npz', allow_pickle=False)['rows']
    gates = [r['time'] for r in metrics['lidar_recurrence_crossings']]
    start, end = gates[0], gates[2]
    m = info['metadata']
    features, labels, times, phases = [], [], [], []
    for row in rows:
        t = float(row[2])
        if not start <= t < end:
            continue
        # Exclude uncertain scan-map fits from the bank's weak section labels.
        if row[6] > .12 or row[7] < .65:
            continue
        phase = float((row[9]-1.4) % 57.9897)
        label = 1 if 8. <= phase < 12.8 else (5 if 39.6 <= phase < 44.4 else 0)
        if label == 0 and (7.5 <= phase < 13.3 or 39.1 <= phase < 44.9):
            continue
        obs = scan_to_observation(z['ranges'][int(row[1])], m['angle_min'],
                                  m['angle_increment'], m['range_min'], m['range_max'])
        features.append(np.log1p(np.minimum(obs.reshape(90, 12).mean(1), 10.)))
        labels.append(label); times.append(t); phases.append(phase)
    output = TRIAL/'reference/straight_end_gate.npz'
    np.savez_compressed(output, features=np.asarray(features, np.float32),
                        labels=np.asarray(labels, np.int8), source_bag_s=times,
                        estimated_phase_m=phases)
    result = dict(policy_sha256=POLICY_SHA, source_bag=info['source'],
                  source_database_sha256=info['database_sha256'],
                  training_interval_s=[start, end],
                  held_out_complete_laps_interval_s=[end, gates[-1]],
                  counts={int(k): int(v) for k,v in zip(*np.unique(labels, return_counts=True))},
                  sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                  limitations='Section labels are offline estimates from an older map. '
                  'Shape matches do not certify a current pose or collision-free corridor. '
                  'Held-out replay cannot predict the changed closed-loop trajectory.')
    (output.with_suffix('.json')).write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__': main()
