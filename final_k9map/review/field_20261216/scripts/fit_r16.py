"""Curvature response of the real car in the R16 bags (cap 3/5/8) against the sim plants C1/C3, by ground speed and |steer| (read only).
K = L*yaw_rate/ground speed from scan-to-scan ICP; sim plant form K = tan(k u + b) / (1 + Ku v^2). Refits M1 (that form) and M2 (plus a lateral grip cap).
usage: fit_r16.py BAG [BAG ...]"""
import os, sys, numpy as np
from scipy.optimize import least_squares
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')); sys.path[:0] = [R + '/tools']
import field_contact_check as F
D = {}
for b in sys.argv[1:]:
    d = F.load(os.path.join(os.path.expanduser('~/projects'), b)); t, w, vx = F.icp_rates(d); vw = np.interp(t, d['odom_t'], d['odom_v'])
    best = None
    for dl in (.1, .15, .2, .25):
        u = np.interp(t - dl, d['drive_t'], d['drive'][:, 0]); m = (vw > .5) & np.isfinite(w) & np.isfinite(vx) & (vx > .5) & (vx < 8); r = np.corrcoef(u[m], w[m] / vx[m])[0, 1]
        if best is None or r > best[0]: best = (r, dl, u[m], vx[m], w[m] / vx[m] * .33, vw[m])
    D[b.split('_a4')[0][-6:]] = best[2:]; print(b, 'best steer lead %.2f s corr %.3f, ground/wheel p50 %.3f' % (best[1], best[0], np.median(best[3] / best[5])))
U, V, K = [np.concatenate([D[n][i] for n in D]) for i in range(3)]
def m1(q, u, v): return np.tan(q[0] * u + q[1]) / (1 + q[2] * v ** 2)
def m2(q, u, v): x = m1(q, u, v); a = v ** 2 * abs(x) / .33; return x / (1 + (a / q[3]) ** 4) ** .25
P = {'C1 (Ku .148)': (m1, (1.18, -.011, .148)), 'C3 (Ku .12)': (m1, (1.18, -.011, .12))}; z = abs(U) > .1
P['M1 refit'] = (m1, least_squares(lambda q: m1(q, U[z], V[z]) - K[z], [1.1, 0, .12], bounds=([.6, -.1, 0], [1.8, .1, 1]), loss='soft_l1', f_scale=.04).x)
P['M2 refit'] = (m2, least_squares(lambda q: m2(q, U[z], V[z]) - K[z], [1.1, 0, .08, 8.], bounds=([.6, -.1, 0, 3.], [1.8, .1, 1, 25.]), loss='soft_l1', f_scale=.04).x)
for n, (f, q) in P.items(): print('%-13s' % n, np.round(q, 3), 'median |res| %.4f' % np.median(abs(f(q, U[z], V[z]) - K[z])))
print('measured/predicted curvature, |u| > .3 (n, lateral accel p50/p95 m/s^2)'); print('  ground v   ', '  '.join(P))
for a, b in ((1.5, 2), (2, 2.5), (2.5, 3), (3, 3.5), (3.5, 4), (4, 4.5), (4.5, 5), (5, 5.5), (5.5, 6.5)):
    m = (V >= a) & (V < b) & (abs(U) > .3)
    if m.sum() > 15: al = V[m] ** 2 * abs(K[m]) / .33; print('  %.1f-%.1f  ' % (a, b), '  '.join('%10.2f' % np.median(K[m] / f(q, U[m], V[m])) for f, q in P.values()), '  n %d  a_lat %.1f/%.1f' % (m.sum(), *np.percentile(al, [50, 95])))
