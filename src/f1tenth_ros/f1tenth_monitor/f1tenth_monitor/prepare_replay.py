"""Export known mapping-run SLAM poses and scans for a ROS-free UI preview.

This does not localize a new driving run. The trajectory must belong to the exact
bag that created the map; that provenance is checked against mapping_report.json.
"""
import argparse
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import struct

import numpy as np

from .core import MapData, scan_points, transform_points


class CDR:
    def __init__(self, data):
        if data[:2]!=b'\x00\x01':
            raise ValueError('Expected little-endian ROS2 CDR')
        self.data, self.pos = data, 4

    def get(self, fmt, alignment=4):
        self.pos += (-(self.pos-4))%alignment
        value = struct.unpack_from('<'+fmt, self.data, self.pos)[0]
        self.pos += struct.calcsize(fmt)
        return value

    def header(self):
        sec, ns, size = self.get('i'), self.get('I'), self.get('I')
        self.pos += size
        return sec*10**9+ns


def export(bag, trajectory, map_yaml, output, start=None, duration=60., erpm_gain=3350., erpm_offset=0.):
    if not math.isfinite(duration) or duration<=0 or not math.isfinite(erpm_gain) or abs(erpm_gain)<1:
        raise ValueError('Duration must be positive and ERPM calibration finite/nonzero')
    map_data = MapData(map_yaml)
    provenance = json.loads((map_yaml.parent/'mapping_report.json').read_text())
    if provenance['source_bag']!=bag.name:
        raise ValueError('Trajectory is not from this bag; new runs require actual localization.')
    expected = provenance.get('sha256', {}).get('trajectory.csv')
    if expected and hashlib.sha256(trajectory.read_bytes()).hexdigest()!=expected:
        raise ValueError('Trajectory does not match the mapping report')
    with trajectory.open() as stream:
        poses = list(csv.DictReader(stream))
    first = float(poses[0]['bag_time_s']) if start is None else start
    poses = [p for p in poses if first<=float(p['bag_time_s'])<=first+duration]
    if not poses:
        raise ValueError('No poses in requested interval')
    db = next(bag.glob('*.db3'))
    con = sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True)
    topic = con.execute("select id from topics where name='/scan'").fetchone()[0]
    bag_start = con.execute('select min(timestamp) from messages').fetchone()[0]
    wanted = {int(p['scan_index']): p for p in poses}
    frames = []
    for index, (timestamp, payload) in enumerate(con.execute('select timestamp,data from messages where topic_id=? order by timestamp,id', (topic,))):
        if index not in wanted:
            continue
        row = wanted[index]
        t = (timestamp-bag_start)/1e9
        if abs(t-float(row['bag_time_s']))>.003:
            raise ValueError('Trajectory timestamps do not match this bag')
        reader = CDR(payload)
        reader.header()
        a0, a1, da, ti, st, rmin, rmax = [reader.get('f') for _ in range(7)]
        count = reader.get('I')
        ranges = np.frombuffer(payload, dtype='<f4', count=count, offset=reader.pos)
        laser = [float(row[k]) for k in ('laser_x_m', 'laser_y_m', 'yaw_rad')]
        base = [float(row[k]) for k in ('base_x_m', 'base_y_m', 'yaw_rad')]
        points = transform_points(scan_points(ranges, a0, da, rmin, min(rmax, 12.)), laser)
        frames.append(dict(t=t, pose=base, points=np.round(points, 3).tolist()))
    if not frames:
        raise ValueError('No scans matched the selected trajectory')
    for name, label in [('/sensors/core','vehicle'),('/drive','command'),('/agent/prediction','prediction')]:
        entry = con.execute('select id from topics where name=?', (name,)).fetchone()
        if entry is None:
            continue
        series, times = [], []
        for timestamp,payload in con.execute('select timestamp,data from messages where topic_id=? and timestamp>=? and timestamp<=? order by timestamp,id',
                (entry[0],int(bag_start+(frames[0]['t']-.3)*1e9),int(bag_start+(frames[-1]['t']+.01)*1e9))):
            r = CDR(payload); r.header()
            if label=='vehicle':
                v = [r.get('d',8) for _ in range(13)]
                r.get('i'); r.get('i'); fault = r.get('i')
                values = dict(speed_mps=(v[7]-erpm_offset)/erpm_gain, erpm=v[7],
                    motor_current_a=v[2], battery_current_a=v[3], voltage_v=v[8], fault_code=fault)
            else:
                v = [r.get('f') for _ in range(5)]
                values = dict(steering_rad=v[0], speed_mps=v[2])
            times.append((timestamp-bag_start)/1e9); series.append(values)
        if not times:
            continue
        for frame in frames:
            k = int(np.searchsorted(times,frame['t'],side='right'))-1
            if k>=0 and frame['t']-times[k]<.3:
                frame.setdefault('telemetry',{})[label] = series[k]
    con.close()
    session = dict(schema='f1tenth-monitor-replay-v1', source='recorded_slam',
                   bag=bag.name, map_sha256=hashlib.sha256(map_yaml.read_bytes()).hexdigest(),
                   source_db_sha256=hashlib.sha256(db.read_bytes()).hexdigest(),
                   bag_start_unix_ns=bag_start,
                   map_image_sha256=map_data.image_sha256,
                   trajectory_sha256=hashlib.sha256(trajectory.read_bytes()).hexdigest(),
                   telemetry_calibration=dict(erpm_gain=erpm_gain, erpm_offset=erpm_offset),
                   note='Previously optimized mapping-run poses, not a new AMCL localization result.',
                   frames=frames)
    output.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(output, 'wt') as stream:
        json.dump(session, stream, separators=(',', ':'), allow_nan=False)
    print(json.dumps(dict(output=str(output), frames=len(frames), source='recorded_slam',
                         duration_s=frames[-1]['t']-frames[0]['t'])), flush=True)
    return session


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bag', type=Path, required=True)
    parser.add_argument('--trajectory', type=Path, required=True)
    parser.add_argument('--map', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--start', type=float)
    parser.add_argument('--duration', type=float, default=60.)
    parser.add_argument('--erpm-gain', type=float, default=3350.)
    parser.add_argument('--erpm-offset', type=float, default=0.)
    args = parser.parse_args()
    export(args.bag, args.trajectory, args.map, args.output, args.start, args.duration,
           args.erpm_gain,args.erpm_offset)


if __name__=='__main__':
    main()
