"""Minimal ROS2 CDR decoder for the message types in exportrosbag (no external deps)."""
import sqlite3, struct, os, re


class R:
    def __init__(self, b):
        self.b = bytes(b)
        self.o = 4  # skip encapsulation header; alignment is relative to here

    def al(self, n):
        r = (self.o - 4) % n
        if r:
            self.o += n - r

    def f(self, fmt, size):
        self.al(size)
        v = struct.unpack_from('<' + fmt, self.b, self.o)[0]
        self.o += size
        return v

    def i32(self): return self.f('i', 4)
    def u32(self): return self.f('I', 4)
    def f32(self): return self.f('f', 4)
    def f64(self): return self.f('d', 8)
    def u8(self):
        v = self.b[self.o]; self.o += 1; return v

    def s(self):
        n = self.u32()
        v = self.b[self.o:self.o + n - 1].decode('utf-8', 'replace') if n else ''
        self.o += n
        return v

    def hdr(self):
        sec = self.i32(); ns = self.u32(); fr = self.s()
        return sec + ns * 1e-9, fr

    def f32arr(self):
        n = self.u32(); self.al(4)
        v = struct.unpack_from('<%df' % n, self.b, self.o); self.o += 4 * n
        return v


def ackermann(b):
    r = R(b); st, _ = r.hdr()
    steer = r.f32(); sv = r.f32(); speed = r.f32(); acc = r.f32(); jerk = r.f32()
    return dict(stamp=st, steer=steer, speed=speed, acc=acc)


def odom(b):
    r = R(b); st, _ = r.hdr(); r.s()
    px, py, pz = r.f64(), r.f64(), r.f64()
    qx, qy, qz, qw = r.f64(), r.f64(), r.f64(), r.f64()
    for _ in range(36): r.f64()
    vx, vy, vz = r.f64(), r.f64(), r.f64()
    wx, wy, wz = r.f64(), r.f64(), r.f64()
    import math
    yaw = math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz))
    return dict(stamp=st, x=px, y=py, yaw=yaw, vx=vx, wz=wz)


def vesc(b):
    r = R(b); st, _ = r.hdr()
    names = ['temp_fet', 'temp_motor', 'current_motor', 'current_input', 'avg_id', 'avg_iq',
             'duty_cycle', 'speed', 'voltage_input']
    d = {n: r.f64() for n in names}
    for _ in range(4): r.f64()
    d['displacement'] = r.i32(); d['distance'] = r.i32(); d['fault'] = r.i32()
    d['stamp'] = st
    return d


def scan(b):
    r = R(b); st, _ = r.hdr()
    amin, amax, ainc, tinc, stime, rmin, rmax = [r.f32() for _ in range(7)]
    ranges = r.f32arr()
    return dict(stamp=st, amin=amin, amax=amax, ainc=ainc, rmin=rmin, rmax=rmax, ranges=ranges)


def string(b):
    r = R(b); return r.s()


def f64msg(b):
    r = R(b); return r.f64()


def rosout(b):
    r = R(b)
    sec = r.i32(); ns = r.u32(); lvl = r.u8(); name = r.s(); msg = r.s()
    return dict(stamp=sec + ns * 1e-9, level=lvl, name=name, msg=msg)


DEC = {
    'ackermann_msgs/msg/AckermannDriveStamped': ackermann,
    'nav_msgs/msg/Odometry': odom,
    'vesc_msgs/msg/VescStateStamped': vesc,
    'sensor_msgs/msg/LaserScan': scan,
    'std_msgs/msg/String': string,
    'std_msgs/msg/Float64': f64msg,
    'rcl_interfaces/msg/Log': rosout,
}


def db_path(bagdir):
    for f in os.listdir(bagdir):
        if f.endswith('.db3'):
            return os.path.join(bagdir, f)


def topics(bagdir):
    con = sqlite3.connect(f'file:{db_path(bagdir)}?mode=ro', uri=True)
    return {n: (i, t) for i, n, t in con.execute('select id,name,type from topics')}


def read(bagdir, topic, limit=None, raw=False):
    """Yield (t_sec, decoded) for a topic. t = bag receive timestamp."""
    con = sqlite3.connect(f'file:{db_path(bagdir)}?mode=ro', uri=True)
    row = con.execute('select id,type from topics where name=?', (topic,)).fetchone()
    if not row:
        return
    tid, typ = row
    q = 'select timestamp,data from messages where topic_id=? order by timestamp'
    if limit: q += f' limit {int(limit)}'
    dec = DEC.get(typ)
    for ts, data in con.execute(q, (tid,)):
        if raw or dec is None:
            yield ts * 1e-9, data
        else:
            try:
                yield ts * 1e-9, dec(data)
            except Exception as e:  # noqa
                yield ts * 1e-9, None
