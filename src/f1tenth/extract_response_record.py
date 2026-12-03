"""Extract command/short-time LiDAR-motion records from ROS2 SQLite without ROS.

Only the scan-registration prior uses ERPM/3350; yaw comes from scan matching,
never /odom (which can be synthesized from steering commands). All output poses
are local estimates, not surveyed global poses. See fit_response_compensation.py.
"""
import argparse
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


def extract(bag, registration_start, output):
    db = next(bag.glob('*.db3'))
    connection = sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True)
    topics = dict(connection.execute('select id,name from topics'))
    start = connection.execute('select min(timestamp) from messages').fetchone()[0]
    scans, times, command, core, prediction = [], [], [], [], []
    for topic_id, stamp, payload in connection.execute(
            'select topic_id,timestamp,data from messages order by timestamp,id'):
        name = topics[topic_id]
        t = (stamp-start)/1e9
        reader = Reader(payload)
        if name == '/scan':
            reader.header()
            values = [reader.f() for _ in range(7)]
            count = reader.u()
            scans.append(np.frombuffer(payload, dtype='<f4', count=count,
                                       offset=reader.pos).copy())
            times.append(t)
            meta = dict(zip(['angle_min', 'angle_max', 'angle_increment',
                             'time_increment', 'scan_time', 'range_min', 'range_max'],
                            values))
        elif name == '/ackermann_cmd':
            reader.header()
            values = [reader.f() for _ in range(5)]
            command.append([t, values[0], values[2]])
        elif name == '/agent/prediction':
            prediction.append(t)
        elif name == '/sensors/core':
            reader.header()
            values = [reader.d() for _ in range(13)]
            core.append([t, values[7]/3350.])
    connection.close()
    raw, tt, ack, core = map(np.asarray, (scans, times, command, core))
    lo = float(prediction[0])
    angles = meta['angle_min']+np.arange(raw.shape[1])*meta['angle_increment']
    front = abs(np.linspace(-2.35, 2.35, 1080)) < np.deg2rad(10)
    proximity = None
    for t, ranges in zip(tt, raw):
        if t <= lo+1:
            continue
        scan = scan_to_observation(ranges, **{k:meta[k] for k in (
            'angle_min', 'angle_increment', 'range_min', 'range_max')})
        if np.quantile(scan[front], .1) < .3:
            proximity = float(t)
            break
    if proximity is None:
        raise ValueError('No near-contact marker; select a suitable analysis window explicitly')
    os.environ['F1_MAPPING_WORKDIR'] = str(output.parent)
    from pose_graph import cloud, icp
    # Reproduce the original fourth-scan registration phase for these two bags.
    selected = np.flatnonzero((tt >= registration_start) & (tt <= proximity+.25))[::4]
    rows = []
    last_w = 0.
    for i, j in zip(selected[:-1], selected[1:]):
        dt = tt[j]-tt[i]
        mid = (tt[i]+tt[j])/2
        sample = core[np.clip(np.searchsorted(core[:,0], mid, side='right')-1,
                              0, len(core)-1)]
        v = float(sample[1])
        reference, normal = cloud(raw[i], angles)
        current, _ = cloud(raw[j], angles)
        dyaw = np.clip(last_w*dt, -.4, .4)
        prior = np.array([max(v,0)*dt*np.cos(dyaw/2),
                          max(v,0)*dt*np.sin(dyaw/2), dyaw])
        result = icp(reference, normal, current, prior, maxdist=.5, iterations=35)
        if result is None or result[1] > .07 or result[2] < .55:
            continue
        relative, rmse, overlap, condition = result
        last_w = relative[2]/dt
        base = relative[:2]+.13*np.array([1-np.cos(relative[2]), -np.sin(relative[2])])
        speed = np.linalg.norm(base)/dt
        effective = np.arctan2(.35*relative[2], np.linalg.norm(base))
        cmd = ack[np.clip(np.searchsorted(ack[:,0], mid, side='right')-1,
                         0, len(ack)-1)]
        rows.append([mid, dt, *relative, rmse, overlap, condition,
                     speed, last_w, effective, cmd[1], cmd[2], v])
    full_motion = np.array(rows)
    motion = full_motion[(full_motion[:,0] < proximity-.25)
                         & (full_motion[:,5] < .04)
                         & (full_motion[:,7] < 40)
                         & (full_motion[:,8] < 4.5)]
    t = np.arange(lo, proximity-.2, .01)
    indices = np.clip(np.searchsorted(ack[:,0], t, side='right')-1, 0, len(ack)-1)
    output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output, name=bag.name, t=t-t[0], command=ack[indices,1:3],
                        mt=motion[:,0]-t[0], motion=motion, full_motion=full_motion,
                        v=motion[:,8], w=motion[:,9], lo=lo, prox=proximity,
                        registration_start=registration_start)
    provenance = dict(
        source_bag=bag.name, database_sha256=hashlib.sha256(db.read_bytes()).hexdigest(),
        record_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
        scan_metadata=meta, bag_start_unix_ns=start, registration_start=registration_start,
        enabled_prediction_start_bag_s=lo, proximity_marker_bag_s=proximity,
        accepted_registration_pairs=len(full_motion), identification_samples=len(motion),
        method='Point-to-line pair ICP, every fourth scan; no odometry yaw;0.13m LiDAR offset.',
        limits='No wheel-angle measurement or surveyed ground truth. Proximity marker is not exact impact time.',
        columns_motion=['bag_time','dt','laser_dx','laser_dy','dyaw','rmse',
                        'overlap','condition','base_speed','yaw_rate','effective_angle',
                        'command_steering','command_speed','ERPM3350_speed'])
    output.with_suffix('.json').write_text(json.dumps(provenance, indent=2)+'\n')
    print(json.dumps(provenance, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bag', type=Path, required=True)
    parser.add_argument('--registration-start', type=float, required=True)
    parser.add_argument('--output', type=Path, required=True)
    cli = parser.parse_args()
    if cli.output.exists():
        raise FileExistsError(cli.output)
    extract(cli.bag, cli.registration_start, cli.output)
