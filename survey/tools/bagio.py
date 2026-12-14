"""Read-only ROS 2 Foxy CDR/SQLite readers; no ROS installation required."""
from pathlib import Path
import sqlite3
import struct


class Reader:
    def __init__(self, data):
        if bytes(data[:4]) != b'\x00\x01\x00\x00':
            raise ValueError('Expected little-endian CDR encapsulation')
        self.data, self.offset = data, 4

    def scalar(self, fmt, size):
        self.offset += (-(self.offset - 4)) % size
        value = struct.unpack_from('<' + fmt, self.data, self.offset)[0]
        self.offset += size
        return value

    def i32(self): return self.scalar('i', 4)
    def u32(self): return self.scalar('I', 4)
    def f32(self): return self.scalar('f', 4)
    def f64(self): return self.scalar('d', 8)
    def byte(self): return self.scalar('B', 1)

    def string(self):
        n = self.u32()
        text = bytes(self.data[self.offset:self.offset+n-1]).decode('utf8') if n else ''
        self.offset += n
        return text

    def header(self):
        stamp = self.i32() * 10**9 + self.u32()
        return stamp, self.string()


def decode(typ, data):
    r = Reader(data)
    if typ == 'std_msgs/msg/String': return r.string()
    if typ == 'std_msgs/msg/Float64': return r.f64()
    if typ == 'sensor_msgs/msg/LaserScan':
        stamp, frame = r.header()
        keys = ('angle_min', 'angle_max', 'angle_increment', 'time_increment', 'scan_time', 'range_min', 'range_max')
        d = dict(zip(keys, [r.f32() for _ in keys]))
        n = r.u32()
        d.update(header_ns=stamp, frame=frame, ranges=struct.unpack_from('<%df' % n, data, r.offset))
        return d
    if typ == 'ackermann_msgs/msg/AckermannDriveStamped':
        stamp, frame = r.header()
        steer, steer_rate, speed, acceleration, jerk = [r.f32() for _ in range(5)]
        return dict(header_ns=stamp, frame=frame, steer=steer, speed=speed, acceleration=acceleration)
    if typ == 'vesc_msgs/msg/VescStateStamped':
        stamp, frame = r.header()
        keys = ('temperature_pcb', 'temperature_motor', 'current_motor', 'current_input', 'avg_id', 'avg_iq',
                'duty_cycle', 'speed', 'voltage_input', 'amp_hours', 'amp_hours_charged', 'watt_hours', 'watt_hours_charged')
        d = dict(zip(keys, [r.f64() for _ in keys]))
        d.update(header_ns=stamp, displacement=r.i32(), distance=r.i32(), fault_code=r.i32())
        return d
    if typ == 'rcl_interfaces/msg/Log':
        stamp = r.i32()*10**9+r.u32()
        return dict(header_ns=stamp, level=r.byte(), name=r.string(), message=r.string())
    if typ == 'rcl_interfaces/msg/ParameterEvent':
        stamp = r.i32()*10**9+r.u32()
        node = r.string()
        result = dict(header_ns=stamp, node=node)
        def parameter():
            name = r.string()
            kind = r.byte()
            values = [None, bool(r.byte()), r.scalar('q', 8), r.f64(), r.string()]
            values.extend(([r.byte() for _ in range(r.u32())],
                           [bool(r.byte()) for _ in range(r.u32())],
                           [r.scalar('q', 8) for _ in range(r.u32())],
                           [r.f64() for _ in range(r.u32())],
                           [r.string() for _ in range(r.u32())]))
            return name, values[kind]
        for key in ('new', 'changed', 'deleted'):
            result[key] = dict(parameter() for _ in range(r.u32()))
        return result
    return None


def messages(bag, names=None):
    """Yield receive timestamp, topic, decoded data from all SQLite splits."""
    bag = Path(bag).resolve()
    databases = [bag] if bag.suffix == '.db3' else sorted(bag.glob('*.db3'))
    if not databases: raise ValueError('No SQLite rosbag files: ' + str(bag))
    # ROS split numbering is chronological; preserve it for >9 splits as well.
    def split_key(p):
        tail = p.stem.rsplit('_', 1)[-1]
        return int(tail) if tail.isdigit() else 0
    for db in sorted(databases, key=split_key):
        with sqlite3.connect(db.as_uri()+'?mode=ro', uri=True) as con:
            topics = {i: (name, typ) for i, name, typ in con.execute('select id,name,type from topics')}
            ids = [i for i, (name, _) in topics.items() if names is None or name in names]
            if not ids: continue
            query = 'select timestamp,topic_id,data from messages where topic_id in (%s) order by timestamp,id' % ','.join('?' for _ in ids)
            for timestamp, tid, data in con.execute(query, ids):
                name, typ = topics[tid]
                value = decode(typ, data)
                if value is not None: yield timestamp, name, value
