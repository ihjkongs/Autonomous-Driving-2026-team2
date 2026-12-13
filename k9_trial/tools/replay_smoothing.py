"""Fixed-input command-filter replay, not a new closed-loop vehicle rollout."""
import argparse
from collections import Counter
import json
from pathlib import Path
import time

import numpy as np

from k9_profile import TRIAL, add_stack
add_stack()
from f1tenth_stack.policy_input import scan_to_observation
from f1tenth_stack.straight_steering_smoother import StraightSteeringSmoother


def replay(analysis, output):
    info = json.loads((analysis/'inputs.json').read_text())
    z = np.load(analysis/'inputs.npz', allow_pickle=False)
    locations = np.load(analysis/'localization_clean_core.npz', allow_pickle=False)['rows']
    provenance = json.loads((TRIAL/'reference/straight_end_gate.json').read_text())
    held_a, held_b = provenance['held_out_complete_laps_interval_s']
    same_source = info['database_sha256'] == provenance['source_database_sha256']
    source = {int(h): row for h,row in zip(z['drive_headers'], z['drive'])}
    smoother = StraightSteeringSmoother(gate_file=str(TRIAL/'reference/straight_end_gate.npz'))
    m = info['metadata']; rows = []; reasons = Counter(); section_active = Counter(); held_active = Counter()
    for t,h,ranges in zip(z['t'],z['header'],z['ranges']):
        if int(h) not in source: continue
        command = source[int(h)]
        if command[2] <= .05:
            smoother.reset()
            continue
        obs = scan_to_observation(ranges, m['angle_min'],m['angle_increment'],m['range_min'],m['range_max'])
        tick = time.perf_counter()
        candidate,status = smoother.update(obs, command[1],command[2],float(t))
        json.dumps(status, allow_nan=False)
        elapsed = (time.perf_counter()-tick)*1000
        j = int(np.argmin(abs(locations[:,2]-t)))
        phase = float((locations[j,9]-1.4)%57.9897)
        section = int(np.searchsorted([0.,12.9,19.2,24.5,30.8,44.6,49.7,53.3],phase,side='right'))
        held = same_source and held_a <= t < held_b
        reasons[status['reason']] += 1
        if status['active']:
            section_active[section] += 1
            if held: held_active[section] += 1
        rows.append([t,command[1],candidate,command[2],int(status['active']),section,phase,elapsed,int(held)])
    rows = np.asarray(rows)
    correction = rows[:,2]-rows[:,1]
    assert np.max(abs(correction)) <= .010000001
    assert np.array_equal(rows[rows[:,4]==0,1],rows[rows[:,4]==0,2])
    active = rows[:,4]>0
    report = dict(source=info['source'], source_database_sha256=info['database_sha256'],
        scope='Fixed recorded inputs and original speed commands; no changed vehicle trajectory or lap-time prediction.',
        physical_vehicle_validated=False, samples=len(rows), active_samples=int(active.sum()),
        reasons=dict(reasons), active_by_estimated_section=dict(section_active),
        held_out_active_by_estimated_section=dict(held_active) if same_source else 'Independent recording; entire source held out',
        max_abs_correction_rad=float(abs(correction).max()),
        maximum_correction_degrees=float(np.rad2deg(abs(correction).max())),
        issued_speed_modified=False,
        unchanged_when_inactive=bool(np.array_equal(rows[~active,1],rows[~active,2])),
        raw_second_difference_rms_rad=float(np.sqrt(np.mean(np.diff(rows[:,1],n=2)**2))),
        filtered_second_difference_rms_rad=float(np.sqrt(np.mean(np.diff(rows[:,2],n=2)**2))),
        filter_and_status_timing_ms=dict(median=float(np.median(rows[8:,7])),p95=float(np.quantile(rows[8:,7],.95)),maximum=float(rows[8:,7].max())),
        section_label_note='Old-map offline localization estimate, not actual live pose ground truth.')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    np.savez_compressed(output.with_suffix('.npz'), rows=rows,
                        columns=['bag_s','raw_steer','candidate_steer','unchanged_command_speed',
                                 'active','estimated_section','estimated_phase','filter_status_ms','held_out'])
    print(json.dumps(report,indent=2))
    return report


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--analysis',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();replay(a.analysis,a.output)
