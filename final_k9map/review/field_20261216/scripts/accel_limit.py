"""Is the node's acceleration / deceleration limit (4 / 7) what holds the car back? (read only) For each drive: how often the limited command trails the model's own target, how hard the wheels
accelerate for a given gap between command and wheel speed, and the motor current, duty and battery voltage then.   usage: accel_limit.py NAME=BAG[:T0:T1] [...]"""
import sys, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../tools')); import field_contact_check as F
for a in sys.argv[1:]:
    n, r = a.split('='); r = r.split(':'); d = F.load(os.path.expanduser('~/projects/') + r[0]); c = F.GB.connect(d['db']); t0 = d['scan_t'][0]
    T = lambda R: np.array([x[0] for x in R]) * 1e-9 - t0
    P = F.GB.rows(c, '/agent/prediction'); pt = T(P); pv = np.array([F.FB.parse_drive(bytes(x)) for _, x in P]).reshape(-1, 2)[:, 1]
    C = F.GB.rows(c, '/sensors/core'); ct = T(C); K = np.array([F.parse_core(bytes(x)) for _, x in C]); dt = d['drive_t'] - t0; dv = d['drive'][:, 1]; ds = d['drive'][:, 0]
    lo, hi = (float(r[1]), float(r[2])) if len(r) > 2 else (dt[0], dt[-1]); g = np.arange(lo, hi, .02); f = np.interp; tg, cm, w = f(g, pt, pv), f(g, dt, dv), K[:, 2] / 3350.; w = f(g, ct, w); st = abs(f(g, dt, ds)); I, du, V = f(g, ct, K[:, 0]), f(g, ct, K[:, 1]), f(g, ct, K[:, 3])
    h = 5; acc = np.full(len(g), np.nan); acc[h:-h] = (w[2 * h:] - w[:-2 * h]) / (2 * h * .02); ca = np.full(len(g), np.nan); ca[h:-h] = (cm[2 * h:] - cm[:-2 * h]) / (2 * h * .02); m = (w > 1.5) & np.isfinite(acc)
    print('%s  moving %.1f s' % (n, m.sum() * .02)); up, dn = m & (tg - cm > .15), m & (cm - tg > .15)
    print('  the limiter holds the command below the target %.1f%% of the time (median gap %.2f m/s), above it %.1f%% (median %.2f)' % (100 * up.sum() / m.sum(), np.median((tg - cm)[up]) if up.any() else 0, 100 * dn.sum() / m.sum(), np.median((cm - tg)[dn]) if dn.any() else 0))
    print('  command slope p95 %+.2f p5 %+.2f m/s2 | wheel slope p95 %+.2f p99 %+.2f, p5 %+.2f p1 %+.2f | motor current max %.0f min %.0f A, duty max %.2f, voltage min %.1f max %.1f' % (np.nanpercentile(ca[m], 95), np.nanpercentile(ca[m], 5), *np.percentile(acc[m], [95, 99, 5, 1]), I[m].max(), I[m].min(), du[m].max(), V[m].min(), V[m].max()))
    for nm, e in (('speeding up', cm - w), ('slowing down', w - cm)):
        for a0, a1 in ((.0, .2), (.2, .4), (.4, .6), (.6, .8), (.8, 1.0), (1.0, 1.3), (1.3, 1.8)):
            for sn, sq in (('straight', st < .12), ('turning ', st > .25)):
                q = m & (e >= a0) & (e < a1) & sq
                if q.sum() >= 15: print('    %-12s command-wheel gap %.1f-%.1f %s %4d: wheel accel median %+.2f p90 %+.2f | motor A median %+.0f p90 %+.0f | wheel %.1f' % (nm, a0, a1, sn, q.sum(), np.median(acc[q]), np.percentile(acc[q], 90 if nm[0:2] == 'sp' else 10), np.median(I[q]), np.percentile(I[q], 90 if nm[0:2] == 'sp' else 10), np.median(w[q])))
