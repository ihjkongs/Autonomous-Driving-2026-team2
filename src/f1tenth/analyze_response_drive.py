"""Inspect a recorded response-compensation trial without a ROS installation.

Read-only input. Motion is local pairwise LiDAR registration, not wheel-angle
feedback or surveyed ground truth. Stops and recording gaps split the analysis.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone, timedelta
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO/'maps/qualifying_20261201/scripts'))
sys.path.insert(0, str(REPO/'src/f1tenth_ros/f1tenth_stack'))
from reader import Reader
from f1tenth_stack.policy_input import scan_to_observation

ACK_TOPICS = ['/agent/prediction', '/agent/nominal_command',
              '/agent/compensated_candidate', '/agent/command_preview',
              '/drive', '/ackermann_cmd', '/teleop']


def stats(values):
    x = np.asarray(values)
    x = x[np.isfinite(x)]
    if not len(x):
        return None
    return dict(count=len(x), mean=float(np.mean(x)), min=float(np.min(x)),
                p05=float(np.quantile(x, .05)), median=float(np.median(x)),
                p95=float(np.quantile(x, .95)), max=float(np.max(x)))


def past(a, t):
    return a[np.clip(np.searchsorted(a[:, 0], t, side='right')-1, 0, len(a)-1)]


def extract(bag, output):
    db = next(bag.glob('*.db3'))
    con = sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True)
    topics = dict(con.execute('select id,name from topics'))
    start, end = con.execute('select min(timestamp),max(timestamp) from messages').fetchone()
    data = {name: [] for name in ACK_TOPICS}
    headers = {name: [] for name in ACK_TOPICS}
    ranges, times, stamps, core, controls, logs = [], [], [], [], [], []
    for tid, stamp, payload in con.execute('select topic_id,timestamp,data from messages order by timestamp,id'):
        name = topics[tid]
        t = (stamp-start)/1e9
        r = Reader(payload)
        if name in ACK_TOPICS:
            h = r.header()
            values = [r.f() for _ in range(5)]
            data[name].append([t, values[0], values[2]])
            headers[name].append(h['sec']*10**9+h['nanosec'])
        elif name.startswith('/commands/') or name == '/sensors/servo_position_command':
            data.setdefault(name, []).append([t, r.d()])
        elif name == '/sensors/core':
            r.header()
            core.append([t, *[r.d() for _ in range(13)], r.i(), r.i(), r.i()])
        elif name == '/scan':
            h = r.header()
            values = [r.f() for _ in range(7)]
            count = r.u()
            ranges.append(np.frombuffer(payload, dtype='<f4', count=count, offset=r.pos).copy())
            times.append(t)
            stamps.append(h['sec']*10**9+h['nanosec'])
            metadata = dict(zip(['angle_min', 'angle_max', 'angle_increment',
                                 'time_increment', 'scan_time', 'range_min', 'range_max'], values))
        elif name == '/agent/control':
            command = r.s()
            if command != 'heartbeat' and (not controls or controls[-1][1] != command):
                controls.append([t, command])
        elif name == '/rosout':
            r.i(); r.u()
            level, node, message = r.byte(), r.s(), r.s()
            logs.append(dict(t=t, level=level, node=node, message=message))
    con.close()
    output.mkdir(parents=True, exist_ok=True)
    z = dict(t=np.asarray(times), stamp=np.asarray(stamps, dtype=np.int64),
             ranges=np.asarray(ranges), core=np.asarray(core))
    z.update({name.replace('/', '_'): np.asarray(rows) for name, rows in data.items()})
    z.update({name.replace('/', '_')+'_headers': np.asarray(h, dtype=np.int64)
              for name, h in headers.items()})
    np.savez_compressed(output/'extracted.npz', **z)
    info = dict(bag=bag.name, database_sha256=hashlib.sha256(db.read_bytes()).hexdigest(),
                start_unix_ns=start, duration_s=(end-start)/1e9, scan_metadata=metadata,
                controls=controls, logs=logs,
                core_columns=['time', 'temp_fet', 'temp_motor', 'current_motor',
                              'current_input', 'avg_id', 'avg_iq', 'duty_cycle',
                              'ERPM', 'voltage_input', 'charge_drawn', 'charge_regen',
                              'energy_drawn', 'energy_regen', 'displacement',
                              'distance_traveled', 'fault_code'])
    (output/'extraction.json').write_text(json.dumps(info, indent=2)+'\n')
    return z, info


def inspect(z, info, output):
    pred, drive, core = z['_agent_prediction'], z['_drive'], z['core']
    if not len(pred):
        raise ValueError('No recorded predictions')
    cuts = np.r_[0, np.flatnonzero(np.diff(pred[:, 0]) > .25)+1, len(pred)]
    windows = [(float(pred[a, 0]), float(pred[b-1, 0])) for a, b in zip(cuts[:-1], cuts[1:])]
    active = lambda t: np.logical_or.reduce([(t >= a) & (t <= b) for a, b in windows])
    nominal, candidate = z['_agent_nominal_command'], z['_agent_compensated_candidate']
    ci = active(core[:, 0]); di = active(drive[:, 0]) & (drive[:, 2] > 0)
    # Topics produced in one callback share the exact source scan header.
    def by_header(source, target):
        a = z[source]; b = z[target]
        lookup = {int(h): i for i, h in enumerate(z[target+'_headers'])}
        pairs = [(i, lookup[int(h)]) for i, h in enumerate(z[source+'_headers'])
                 if int(h) in lookup and active(np.array([a[i, 0]]))[0]]
        pairs = np.asarray(pairs, dtype=int)
        difference = a[pairs[:, 0], 1:3]-b[pairs[:, 1], 1:3]
        return dict(samples=len(pairs), max_abs_steering_rad=float(abs(difference[:, 0]).max()),
                    max_abs_speed_mps=float(abs(difference[:, 1]).max()))
    matches = dict(candidate_vs_drive=by_header('_agent_compensated_candidate', '_drive'),
                   drive_vs_mux=by_header('_drive', '_ackermann_cmd'))
    # Motor and servo scalar publications inherit no header; match closest command
    # in receive time and retain only sub-15ms pairs. Report residuals explicitly.
    ack = z['_ackermann_cmd']
    conversions = {}
    for name, column in [('_commands_motor_speed', 2), ('_commands_servo_position', 1)]:
        b = z[name]
        right = np.clip(np.searchsorted(ack[:, 0], b[:, 0]), 0, len(ack)-1)
        left = np.maximum(0, right-1)
        ids = np.where(abs(ack[left, 0]-b[:, 0]) < abs(ack[right, 0]-b[:, 0]), left, right)
        valid = (abs(ack[ids, 0]-b[:, 0]) < .015) & active(b[:, 0])
        coef = np.polyfit(ack[ids[valid], column], b[valid, 1], 1)
        conversions[name] = dict(gain=float(coef[0]), offset=float(coef[1]),
                                 absolute_residual_p95=float(np.quantile(abs(b[valid, 1]-np.polyval(coef, ack[ids[valid], column])), .95)))
    m = info['scan_metadata']
    obs = np.array([scan_to_observation(rr, **{k: m[k] for k in (
        'angle_min', 'angle_increment', 'range_min', 'range_max')}) for rr in z['ranges']])
    angles = np.linspace(-2.35, 2.35, 1080)
    front = np.quantile(obs[:, abs(angles)<np.deg2rad(10)], .1, axis=1)
    np.savez_compressed(output/'observations.npz', obs=obs, front=front)
    si = active(z['t'])
    commands = dict(original_model_speed=stats(pred[:, 2]),
                    nominal_speed=stats(nominal[active(nominal[:, 0]), 2]),
                    final_speed=stats(drive[di, 2]),
                    erpm3350_speed=stats(core[ci, 8]/3350.),
                    motor_current_a=stats(core[ci, 3]), battery_current_a=stats(core[ci, 4]),
                    front_p10_m=stats(front[si]))
    kst = timezone(timedelta(hours=9))
    summary = dict(source=info['bag'], start_kst=datetime.fromtimestamp(info['start_unix_ns']/1e9, kst).isoformat(),
                   duration_s=info['duration_s'], active_prediction_windows_bag_s=windows,
                   active_prediction_duration_s=sum(b-a for a, b in windows),
                   sample_counts=dict(scans=len(z['t']), predictions=len(pred), core=len(core)),
                   exact_header_matches=matches, conversion_fits=conversions, statistics=commands,
                   faults_all=dict(Counter(map(int, core[:, -1]))),
                   moving_front_below_0p3m_samples=int(np.sum(si & (front<.3))),
                   control_events=info['controls'],
                   relevant_logs=[r for r in info['logs'] if r['level'] >= 30 or any(
                       s in r['message'] for s in ['enabled', 'stopped', 'compensation', 'Model loaded'])],
                   limits=['ERPM/3350 is a calibrated wheel-speed proxy, not independent ground speed.',
                           'No uncorrected drive of the same trajectory; causal before/after improvement cannot be measured from duration alone.'])
    (output/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    print(json.dumps(summary, indent=2), flush=True)
    return summary


def motion(z, summary, output):
    os.environ['F1_MAPPING_WORKDIR'] = str(output)
    from pose_graph import cloud, icp
    metadata = json.loads((output/'extraction.json').read_text())['scan_metadata']
    angles = metadata['angle_min']+np.arange(z['ranges'].shape[1])*metadata['angle_increment']
    rows = []
    for a, b in summary['active_prediction_windows_bag_s']:
        ids = np.flatnonzero((z['t'] >= a) & (z['t'] <= b))[::4]
        last_w = 0.
        for i, j in zip(ids[:-1], ids[1:]):
            dt = z['t'][j]-z['t'][i]; mid = (z['t'][i]+z['t'][j])/2
            if not 0 < dt < .18:
                continue
            v = float(past(z['core'], mid)[8]/3350)
            dyaw = np.clip(last_w*dt, -.4, .4)
            prior = [max(0, v)*dt*np.cos(dyaw/2), max(0, v)*dt*np.sin(dyaw/2), dyaw]
            result = icp(*cloud(z['ranges'][i], angles), cloud(z['ranges'][j], angles)[0],
                         np.asarray(prior), maxdist=.5, iterations=35)
            if result is None:
                continue
            rel, rmse, overlap, condition = result
            if rmse>.07 or overlap<.55:
                continue
            last_w = rel[2]/dt
            base = rel[:2]+.13*np.array([1-np.cos(rel[2]), -np.sin(rel[2])])
            speed = np.linalg.norm(base)/dt
            effective = np.arctan2(.35*rel[2], np.linalg.norm(base))
            rows.append([mid, dt, *rel, rmse, overlap, condition, speed, last_w, effective, i, j])
    np.save(output/'lidar_motion.npy', np.array(rows))
    print('Motion registrations:', len(rows), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bag', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--motion', action='store_true')
    args = parser.parse_args()
    if (args.output/'extracted.npz').exists():
        z = dict(np.load(args.output/'extracted.npz'))
        info = json.loads((args.output/'extraction.json').read_text())
    else:
        z, info = extract(args.bag, args.output)
    summary = inspect(z, info, args.output)
    if args.motion:
        motion(z, summary, args.output)
