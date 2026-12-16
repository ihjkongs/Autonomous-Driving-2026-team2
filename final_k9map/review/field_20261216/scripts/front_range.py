"""Do the straight-ahead beams return short of the wall? (read only, no simulation)  On the straight (s S0-S1) the beams within +-4 deg are compared with the distance to the mapped wall along the same direction (ray march from the map-matched pose).
short = measured < mapped - 0.7 m while the map has free space for more than 7 m.  For short frames: where the return lies ahead of the car, and whether it follows the car (constant distance = floor) or stays on the map (an object).
Also the model's speed target in short and normal frames at the same place.   usage: front_range.py NAME=BAG:TRACK.npz [...]   env S0 S1 (43.5 50.8)"""
import sys, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, H + '/../../../tools']; import localize as Z, final_bag_check as FB
s0, s1 = float(os.environ.get('S0', 43.5)), float(os.environ.get('S1', 50.8)); F = Z.F; rr = np.arange(0, 16, .025)
def ray(x, y, a): X = x + rr * np.cos(a); Y = y + rr * np.sin(a); j = ((X - Z.OX) / Z.RES).astype(int); i = ((Y - Z.OY) / Z.RES).astype(int); h, w = Z.D.shape; ok = (i >= 0) & (j >= 0) & (i < h) & (j < w); v = np.zeros(len(rr)); v[ok] = Z.D[i[ok], j[ok]]; b = np.flatnonzero(v < .04); b = b[b > 8]; return rr[b[0]] if len(b) else 16.
for a in sys.argv[1:]:
    n, r = a.split('='); b, f = r.split(':'); d = F.load(os.path.expanduser('~/projects/') + b); A = np.load(f)['A']; T0 = d['scan_t'][0]; t = d['scan_t'] - T0; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); m = np.flatnonzero(abs(th) < np.radians(4)); c = F.GB.connect(d['db']); P = F.GB.rows(c, '/agent/prediction'); pt = np.array([x[0] for x in P]) * 1e-9 - T0; pv = np.array([FB.parse_drive(bytes(x)) for _, x in P]).reshape(-1, 2)[:, 1]
    R = []
    for q in A[(A[:, 1] >= s0) & (A[:, 1] < s1) & (A[:, 6] < .03)]:
        i = np.argmin(abs(t - q[0])); z = d['scan'][i][m].astype(float); e = np.array([ray(q[3], q[4], q[5] + th[k]) for k in m[::3]]); z3 = z[::3]; g = np.isfinite(z3) & (z3 > .1) & (e > 7) & (e < 15)
        if g.sum() < 6 or np.interp(q[0], t, np.interp(d['scan_t'], d['odom_t'], d['odom_v'])) < 1: continue
        sh = g & (z3 < e - .7); w = lambda o: np.interp(q[0] + o + T0, d['odom_t'], d['odom_v']); R.append((q[0], q[1], sh.sum() / g.sum(), np.median((z3 * np.cos(th[m][::3]))[sh]) if sh.any() else np.nan, np.median(e[g]), np.interp(q[0], pt, pv), (w(.1) - w(-.1)) / .2, w(0)))
    R = np.array(R)
    if len(R) < 5: print('%-12s too few frames %d' % (n, len(R))); continue
    k = R[:, 2] > .5; x = R[k]; o = '%-12s frames %3d | short %3.0f%%' % (n, len(R), 100 * k.mean())
    if k.sum() > 4:
        same = np.abs(np.diff(x[:, 0])) < .3; u, v = np.diff(x[:, 1])[same], np.diff(x[:, 3])[same]; o += ' | return %.1f m ahead (p10 %.1f p90 %.1f), wall on the map %.1f | per metre driven the return comes closer by %.2f m' % (np.median(x[:, 3]), *np.percentile(x[:, 3], [10, 90]), np.median(x[:, 4]), -np.sum(v) / max(np.sum(u), .01))
    o += ' | short by place: ' + ' '.join('s%.0f %s' % (p, '%3.0f%%' % (100 * k[(R[:, 1] >= p) & (R[:, 1] < p + 1.5)].mean()) if ((R[:, 1] >= p) & (R[:, 1] < p + 1.5)).sum() > 2 else '  -') for p in np.arange(s0, s1 - .5, 1.5))
    o += ' | model target s 44.5-48: short %.2f, normal %.2f' % tuple(np.median(R[q_, 5]) if q_.sum() > 1 else np.nan for q_ in (k & (R[:, 1] > 44.5) & (R[:, 1] < 48), ~k & (R[:, 1] > 44.5) & (R[:, 1] < 48)))
    print(o)
