"""Curvature response of the real car from the map-tracked poses (not scan-to-scan ICP): yaw rate = d(heading)/dt and forward speed = d(position)/dt
over +-0.1 s, against the sim plant form  yaw rate = v tan(k u + b) / (L (1 + Ku v^2)),  u = steer command DELAY s earlier. Read only.
usage: yaw_fit_pose.py NAME=TRACK.npz:BAG [...]"""
import sys, os, numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import localize as Z
U, V, W, SS, NM = [], [], [], [], []
for a in sys.argv[1:]:
    n, r = a.split('=', 1); f, b = r.split(':'); A = np.load(f)['A']; d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); A = A[A[:, 6] < .035]; t = A[:, 0]; th = np.unwrap(A[:, 5]); T0 = d['scan_t'][0]; best = None
    for i in range(4, len(A) - 4):
        pass
    k = 4; dt = t[2 * k:] - t[:-2 * k]; ok = (dt < .55) & (dt > .1); w = (th[2 * k:] - th[:-2 * k]) / dt; c, s = np.cos(th[k:-k]), np.sin(th[k:-k]); v = ((A[2 * k:, 3] - A[:-2 * k, 3]) * c + (A[2 * k:, 4] - A[:-2 * k, 4]) * s) / dt; tm = t[k:-k]
    for dl in (.05, .1, .15, .2, .25):
        u = np.interp(tm + T0 - dl, d['drive_t'], d['drive'][:, 0]); m = ok & (v > .8) & (A[k:-k, 10] > .8); r = np.corrcoef(u[m], w[m] / v[m])[0, 1]
        if best is None or r > best[0]: best = (r, dl, u[m], v[m], w[m], A[k:-k, 1][m])
    print('%-6s frames %d, best steer delay %.2f s (corr %.3f), forward speed / wheel speed p50 %.3f' % (n, len(best[2]), best[1], best[0], np.median(best[3] / np.interp(tm, t, A[:, 10])[ok & (v > .8) & (A[k:-k, 10] > .8)])))
    U.append(best[2]); V.append(best[3]); W.append(best[4]); SS.append(best[5]); NM += [n] * len(best[2])
U, V, W, SS, NM = *map(np.concatenate, (U, V, W, SS)), np.array(NM); L = .33
f = lambda q, u, v: v * np.tan(q[0] * u + q[1]) / (L * (1 + q[2] * v ** 2)); z = abs(U) > .08
P = {'C1': (1.18, -.011, .148), 'C3': (1.18, -.011, .12), 'C5': (1.18, -.011, .10)}
P['refit'] = tuple(least_squares(lambda q: f(q, U[z], V[z]) - W[z], [1.2, 0, .12], bounds=([.7, -.1, 0], [2.2, .1, 1]), loss='soft_l1', f_scale=.3).x)
for n, q in P.items(): print('%-6s k %.3f b %+.3f Ku %.3f | median |yaw-rate error| %.3f rad/s' % (n, *q, np.median(abs(f(q, U[z], V[z]) - W[z]))))
print('measured / predicted yaw rate (median), by |steer| and forward speed: ' + '  '.join(P) + ' | n')
for ua, ub in ((.15, .3), (.3, .42), (.42, .49)):
    for a, b in ((1.2, 1.8), (1.8, 2.4), (2.4, 3.2), (3.2, 4.2), (4.2, 5.2), (5.2, 6.5)):
        m = (V >= a) & (V < b) & (abs(U) >= ua) & (abs(U) < ub)
        if m.sum() > 15: print('  |u| %.2f-%.2f v %.1f-%.1f  ' % (ua, ub, a, b) + '  '.join('%5.2f' % np.median(W[m] / f(q, U[m], V[m])) for q in P.values()) + ' | %d | measured radius %.2f m' % (m.sum(), np.median(V[m] / abs(W[m]))))
print('by place (all steer > 0.15): measured / predicted  ' + '  '.join(P))
for w, (lo, hi) in dict(c10=(8, 11.5), c15=(13, 17.5), h1=(32, 35.8), h2=(35.8, 39.2), h3=(39.2, 43)).items():
    for n in dict.fromkeys(NM):
        m = (SS >= lo) & (SS < hi) & (abs(U) > .15) & (NM == n)
        if m.sum() > 15: print('  %-3s %-6s ' % (w, n) + '  '.join('%5.2f' % np.median(W[m] / f(q, U[m], V[m])) for q in P.values()) + ' | n %d v p50 %.1f' % (m.sum(), np.median(V[m])))
