"""Causal one-pass localization on recorded scans; no changed driving claimed."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import sys
import time

for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[variable] = '1'

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.mapped_route import Grid, Route, CausalLocalizer, SegmentController, wrap
from f1tenth_stack.policy_input import scan_to_observation

DIRECTORY = ROOT/'src/f1tenth/results/imitation/25_map_segment_hybrid_model24_1080_270_8mps_4frames'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--analysis', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--duration', type=float, default=10000.)
    parser.add_argument('--export-fixture', action='store_true', help='Explicitly replace the development fixture')
    args = parser.parse_args(); args.output.mkdir(parents=True, exist_ok=True)
    profile = yaml.safe_load((DIRECTORY/'profile.yaml').read_text())
    grid = Grid(ROOT/profile['map_yaml']); route = Route(ROOT/profile['route_csv'])
    localization = dict(profile['localization'])
    if profile.get('map_landmarks'):
        localization['landmarks_path'] = ROOT/profile['map_landmarks']
    loc = CausalLocalizer(grid, localization)
    ctrl = SegmentController(route, profile['controller'], 8.)
    z = np.load(args.analysis/'extracted.npz')
    info = json.loads((args.analysis/'extraction.json').read_text())
    reference = list(csv.DictReader((args.analysis/'localized_trajectory.csv').open()))
    first = reference[0]
    # This is an EXTERNAL, once-provided initial pose, not global localization.
    # Later offline reference poses are used only in the comparison below.
    initial = [round(float(first[k]), 1) for k in ['base_x_m', 'base_y_m', 'yaw_rad']]
    start = float(first['bag_time_s'])
    loc.initialize(initial, start)
    ids = np.flatnonzero((z['t'] >= start)&(z['t'] <= start+args.duration))
    scans = z['ranges']; commands = z['_drive']; core = z['core']
    speed_column = info['core_columns'].index('ERPM')
    meta = info['scan_metadata']; rows = []; latencies = []; last = start
    started = time.monotonic()
    source_hash = hashlib.sha256((ROOT/'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/mapped_route.py').read_bytes()).hexdigest()
    for i in ids:
        now = float(z['t'][i]); raw = scans[i]
        # Every command/measurement lookup is left-looking, never interpolated
        # using a future sample. Commands remain the ACTUAL recorded selections.
        j = int(np.searchsorted(commands[:, 0], now, side='right')-1)
        if j >= 0:
            command = commands[j, 1:3]
            loc.motion.record(*command, float(commands[j, 0]))
            ctrl.record(command, last)
        else:
            command = np.zeros(2)
        k = int(np.searchsorted(core[:, 0], now, side='right')-1)
        if k >= 0 and 0 <= now-core[k, 0] < .15:
            loc.motion.wheel = (float(core[k, 0]), max(0., float(core[k, speed_column]/3350.)))
        before = time.perf_counter()
        status = loc.update(raw, now, meta['angle_min'], meta['angle_increment'], meta['time_increment'])
        latencies.append(1000*(time.perf_counter()-before))
        obs = scan_to_observation(raw, meta['angle_min'], meta['angle_increment'], .019, 30., 0.)
        candidate, control = ctrl.select(command, status, obs, now)
        if (i-ids[0]) % 4 == 0:
            rows.append(dict(scan_index=int(i), t=now, localization=status,
                             actual_command=command.tolist(), candidate=candidate.tolist(), control=control))
        last = now
    # Offline comparison is an audit only. It never feeds loc or ctrl above.
    ref_by_index = {int(r['scan_index']):r for r in reference}
    discrepancies = []
    for row in rows:
        ref = ref_by_index.get(row['scan_index']); p = row['localization'].get('pose')
        if ref is not None and p is not None:
            discrepancies.append([np.hypot(p[0]-float(ref['base_x_m']), p[1]-float(ref['base_y_m'])),
                                  abs(float(wrap(p[2]-float(ref['yaw_rad']))))])
    comparison = np.asarray(discrepancies).reshape(-1, 2)
    if not len(comparison):
        raise ValueError('No common scan indices for the offline audit')
    result = dict(source_bag=info['bag'], initial_pose=initial,
        initial_pose_source='One external initial pose rounded from the first historical offline estimate; not an autonomous global-position solution',
        causal_after_initialization=True, future_reference_used_for_tracking=False,
        recorded_commands_and_measurements_only=True, changed_driving_evaluated=False,
        scan_count=len(ids), valid_fraction=float(np.mean([r['localization']['valid'] for r in rows])),
        comparison_to_offline_estimate_not_ground_truth=dict(
            position_p50_m=float(np.median(comparison[:, 0])), position_p95_m=float(np.quantile(comparison[:, 0], .95)),
            heading_p95_rad=float(np.quantile(comparison[:, 1], .95))),
        runtime_p95_ms=float(np.percentile(latencies, 95)), runtime_max_ms=float(max(latencies)),
        wall_s=time.monotonic()-started, profile_sha256=hashlib.sha256((DIRECTORY/'profile.yaml').read_bytes()).hexdigest(),
        physical_vehicle_validated=False, limits=[
            'The offline comparison trajectory is another estimate and uses future information; it is not ground truth.',
            'Candidate actions do not alter recorded scans or vehicle trajectory.',
            'No live Jetson/ROS timing measurement has been performed.'])
    result['implementation_sha256'] = source_hash
    if source_hash != hashlib.sha256((ROOT/'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/mapped_route.py').read_bytes()).hexdigest():
        raise RuntimeError('Implementation changed during replay')
    (args.output/'summary.json').write_text(json.dumps(result, indent=2)+'\n')
    (args.output/'trajectory.json').write_text(json.dumps(rows))
    if args.export_fixture:
        export_fixture(ids, z, scans, commands, core, speed_column, start, initial, meta)
    print(json.dumps(result, indent=2), flush=True)


def export_fixture(ids, z, scans, commands, core, speed_column, start, initial, meta):
    first_ids = ids[:128]
    command_ids = np.maximum(0, np.searchsorted(commands[:, 0], z['t'][first_ids], side='right')-1)
    speed_ids = np.maximum(0, np.searchsorted(core[:, 0], z['t'][first_ids], side='right')-1)
    np.savez_compressed(DIRECTORY/'preflight_scans.npz', ranges=scans[first_ids].astype(np.float16),
        times=z['t'][first_ids]-start, initial_pose=np.asarray(initial),
        angle_min=meta['angle_min'], angle_increment=meta['angle_increment'],
        time_increment=meta['time_increment'], commands=commands[command_ids, 1:3],
        wheel_speed=np.maximum(0., core[speed_ids, speed_column]/3350.))


if __name__ == '__main__':
    main()
