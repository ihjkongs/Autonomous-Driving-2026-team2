"""low-speed, hard-steer curvature of the real car against the plant form, split by |steer| (read only)"""
import os, sys, numpy as np
sys.path[:0] = [sys.argv[1]]
import field_contact_check as F
U, V, K, W = [], [], [], []
for b in sys.argv[2:]:
    d = F.load(os.path.join(os.path.expanduser('~/projects'), b)); t, w, vx = F.icp_rates(d); vw = np.interp(t, d['odom_t'], d['odom_v'])
    u = np.interp(t - .15, d['drive_t'], d['drive'][:, 0]); du = abs(u - np.interp(t - .35, d['drive_t'], d['drive'][:, 0]))
    m = (vw > .5) & np.isfinite(w) & np.isfinite(vx) & (vx > .5) & (vx < 8) & (du < .06); U.append(u[m]); V.append(vx[m]); K.append(w[m] / vx[m] * .33); W.append(vw[m]); print(b[12:40], m.sum())
U, V, K, W = map(np.concatenate, (U, V, K, W))
m1 = lambda q, u, v: np.tan(q[0] * u + q[1]) / (1 + q[2] * v ** 2)
print('steady steer only (change < 0.06 in 0.2 s). measured/predicted curvature median: C1(Ku .148)  C3(Ku .12) | measured radius m p50 | n')
for ua, ub in ((.2, .3), (.3, .4), (.4, .46), (.46, .49)):
    for a, b in ((1.2, 1.6), (1.6, 2.0), (2.0, 2.4), (2.4, 3.0), (3.0, 4.0), (4.0, 5.5)):
        m = (V >= a) & (V < b) & (abs(U) >= ua) & (abs(U) < ub)
        if m.sum() > 12: print('  |u| %.2f-%.2f  v %.1f-%.1f   %5.2f  %5.2f | R %.2f | wheel/ground %.2f | %d' % (ua, ub, a, b, np.median(K[m] / m1((1.18, -.011, .148), U[m], V[m])), np.median(K[m] / m1((1.18, -.011, .12), U[m], V[m])), .33 / np.median(abs(K[m])), np.median(W[m] / V[m]), m.sum()))
