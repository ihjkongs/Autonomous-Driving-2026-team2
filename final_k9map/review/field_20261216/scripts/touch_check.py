"""Independent signs of a wall touch around given times (read only): how far the nearest LiDAR points are from (or inside) the right body side, the wheel speed against the command and the motor current.
usage: touch_check.py BAG=T1,T2,... [...]     BAG = folder under ~/projects, T = seconds from the first scan"""
import sys, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../tools')); import field_contact_check as F
for a in sys.argv[1:]:
    b, ts = a.split('='); d = F.load(os.path.expanduser('~/projects/') + b); t0 = d['scan_t'][0]; t = d['scan_t'] - t0; C = F.GB.rows(F.GB.connect(d['db']), '/sensors/core'); ct = np.array([r[0] for r in C]) * 1e-9 - t0; I = np.array([F.parse_core(bytes(x))[0] for _, x in C])
    th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); f = np.interp
    for tc in map(float, ts.split(',')):
        print('%s  t %.2f' % (b[12:], tc))
        for i in np.flatnonzero((t >= tc - .31) & (t <= tc + .7))[::3]:
            r = d['scan'][i].astype(float); g = (r > .05) & np.isfinite(r); x, y = r * np.cos(th), r * np.sin(th); q = g & (x > F.BOX[0]) & (x < F.BOX[1]) & (y < 0); n = -y[q].max() - F.BOX[2] if q.any() else np.nan; T = d['scan_t'][i]
            print('  %+.2f s | right wall to body side %+5.1f cm, points past it %3d | wheel %.2f cmd %.2f steer %+.2f | motor A %+6.1f' % (t[i] - tc, 100 * n, (y[q] > -F.BOX[2]).sum(), f(T, d['odom_t'], d['odom_v']), f(T, d['drive_t'], d['drive'][:, 1]), f(T, d['drive_t'], d['drive'][:, 0]), f(t[i], ct, I)))
