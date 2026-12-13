#!/usr/bin/env python3
"""Replay *recorded inputs* through K9. This is not a closed-loop test."""
import argparse
from collections import Counter, deque
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import torch

from bagio import messages
from k9_profile import POLICY, POLICY_SHA, TRIAL, add_stack
add_stack()
from f1tenth_stack.policy_input import scan_to_observation
from f1tenth_stack.standalone_policy import StandalonePolicy


def stats(a):
    a = np.asarray(a, dtype=float)
    a = a[np.isfinite(a)]
    if not a.size: return None
    return dict(n=int(a.size), minimum=float(a.min()), median=float(np.median(a)),
                mean=float(a.mean()), p95=float(np.percentile(a, 95)), maximum=float(a.max()))


def audit(bag, device='cpu', fixture_count=256):
    torch.set_num_threads(1)
    runtime = StandalonePolicy(POLICY, device)
    names = {'/scan', '/agent/prediction', '/drive', '/agent/nominal_command', '/agent/command_preview',
             '/commands/motor/speed', '/commands/servo/position', '/sensors/core', '/agent/control',
             '/rosout', '/parameter_events'}
    rows = list(messages(bag, names))
    start = min(r[0] for r in rows)
    topics = Counter(name for _, name, _ in rows)
    scan_rows = [(t, p) for t, n, p in rows if n == '/scan']
    scans = {p['header_ns']: (t, p) for t, p in scan_rows}
    predictions = [(t, p) for t, n, p in rows if n == '/agent/prediction']
    drives = [(t, p) for t, n, p in rows if n == '/drive']
    controls = [(t, p) for t, n, p in rows if n == '/agent/control']
    core = [(t, p) for t, n, p in rows if n == '/sensors/core']
    history = deque(maxlen=4)
    last_header = None
    stable = 0
    replay, observations, expected, fixtures, rejected, fixture_raw = [], [], [], [], [], []
    for timestamp, p in predictions:
        found = scans.get(p['header_ns'])
        if found is None:
            stable = 0
            continue
        scan_t, s = found
        try:
            obs = scan_to_observation(s['ranges'], s['angle_min'], s['angle_increment'], s['range_min'], s['range_max'])
        except ValueError as exc:
            stable = 0
            rejected.append(dict(header_ns=p['header_ns'], error=str(exc)))
            continue
        header = p['header_ns']
        if last_header is None or not 0 < (header-last_header)/1e9 < .045:
            stable = 0
        if not history or (last_header is not None and header-last_header > 200000000):
            history.clear()
            history.extend([obs.copy()]*4)
        else:
            history.append(obs)
        last_header = header
        stable += 1
        physical = np.concatenate(history)
        with torch.inference_mode(), torch.jit.optimized_execution(False):
            output = runtime.module(torch.as_tensor(physical, device=device).unsqueeze(0)).cpu().numpy()[0]
        error = np.abs(output-np.array([p['steer'], p['speed']]))
        trusted = stable >= 4
        replay.append([(timestamp-start)/1e9, *output, *error, int(trusted), (timestamp-scan_t)/1e6])
        if trusted:
            observations.append(physical); expected.append([p['steer'], p['speed']])
            fixtures.append([header, timestamp])
            fixture_raw.append(s['ranges'])
    replay = np.asarray(replay)
    stable_rows = replay[replay[:, 5] == 1]
    scans_t = np.asarray([t for t, _ in scan_rows], dtype=np.int64)
    raw = np.asarray([s['ranges'] for _, s in scan_rows], dtype=np.float32)
    finite = np.where(np.isfinite(raw), raw, np.inf)
    smeta = {k: v for k, v in scan_rows[0][1].items() if k != 'ranges'}
    valid_scan = np.all(np.isfinite(raw) | np.isposinf(raw), axis=1) & np.all(raw >= smeta['range_min'], axis=1)
    positive = [p for _, p in drives if p['speed'] > .05]
    keyed = {p['header_ns']: p for _, p in predictions}
    command_raw = [(p, keyed[p['header_ns']]) for _, p in drives if p['header_ns'] in keyed]
    source_delay = [(t-scans[p['header_ns']][0])/1e6 for t, p in predictions if p['header_ns'] in scans]
    faults = Counter(p['fault_code'] for _, p in core)
    events = [dict(receive_ns=t, **p) for t, n, p in rows if n == '/parameter_events']
    logs = [dict(receive_ns=t, **p) for t, n, p in rows if n == '/rosout']
    dt = np.diff([t for t, _ in drives])/1e9
    dv = np.diff([p['speed'] for _, p in drives])
    good = (dt > .005) & (dt < .1)
    slew = dv[good]/dt[good]
    selected = np.linspace(0, len(observations)-1, min(fixture_count, len(observations)), dtype=int)
    if not len(selected): raise ValueError('No replayable four-frame inputs found')
    fixtures_out = dict(observations=np.asarray(observations, dtype=np.float32)[selected],
                        expected_actions=np.asarray(expected, dtype=np.float32)[selected],
                        raw_scans=np.asarray(fixture_raw, dtype=np.float32)[selected],
                        scan_metadata=np.array([smeta[k] for k in ('angle_min', 'angle_increment', 'range_min', 'range_max')]),
                        source_ns=np.asarray(fixtures, dtype=np.int64)[selected])
    calibrated = lambda p: (p['speed']-0.)/3350.
    result = dict(bag=str(Path(bag).resolve()), policy_sha256=POLICY_SHA, device=device,
        start_kst=datetime.fromtimestamp(start/1e9, timezone(timedelta(hours=9))).isoformat(),
        duration_s=(max(r[0] for r in rows)-start)/1e9, topic_counts=dict(topics),
        database_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(bag).glob('*.db3')},
        scan_metadata=smeta, scan_count=len(scans), scan_receive_gap_ms=stats(np.diff(scans_t)/1e6),
        scan_receive_hz=(len(scans_t)-1)/((scans_t[-1]-scans_t[0])/1e9),
        scans_rejected_by_current_preprocessing=int((~valid_scan).sum()),
        raw_range_min_m=float(finite.min()),
        predictions_total=len(predictions), replayed=int(len(replay)), stable_history_replayed=int(len(stable_rows)),
        replay_error_steering_rad=stats(stable_rows[:, 3]), replay_error_speed_mps=stats(stable_rows[:, 4]),
        replay_coverage_note='Only matching scan headers and four consecutive available processed scans are scored. Missing bag messages cannot reconstruct hidden history.',
        scan_receive_to_prediction_receive_ms=stats(source_delay),
        positive_drive_speed=stats([p['speed'] for p in positive]),
        prediction_speed=stats([p['speed'] for _, p in predictions]),
        wheel_speed_erpm3350_mps=stats([calibrated(p) for _, p in core if calibrated(p) > .2]),
        vesc_fault_counts={str(k): v for k, v in faults.items()},
        motor_current_a=stats([p['current_motor'] for _, p in core]),
        observed_command_slew_mps2=stats(slew),
        prediction_to_drive_steering_max_error=max((abs(a['steer']-b['steer']) for a, b in command_raw), default=None),
        keyboard_transitions=[dict(receive_ns=t, command=p) for i, (t, p) in enumerate(controls)
                              if i == 0 or p != controls[i-1][1]],
        parameter_events=events, relevant_logs=logs, rejected_matched_scans=rejected,
        fixture_samples=len(selected),
        interpretation='Recorded-input output reproducibility and observed telemetry only. No physical/trajectory equivalence or collision-free guarantee.')
    return result, fixtures_out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bag', type=Path, required=True)
    p.add_argument('--device', default='cpu')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--fixture', type=Path)
    a = p.parse_args()
    report, fixture = audit(a.bag, a.device)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n')
    if a.fixture:
        a.fixture.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(a.fixture, **fixture)
    print(json.dumps({k: report[k] for k in ('bag', 'predictions_total', 'stable_history_replayed',
          'replay_error_steering_rad', 'replay_error_speed_mps', 'scans_rejected_by_current_preprocessing')}, indent=2))


if __name__ == '__main__': main()
