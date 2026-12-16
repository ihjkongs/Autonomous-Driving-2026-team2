"""How fast can the real car take the left-end hairpin? Geometry + measured turning limit (no driving sim).
Widest-radius line inside the corridor (body half width 0.15 m + margin) for s 28-47, then the ground speed whose full-steer radius
R = 0.33 (1 + Ku v^2) / tan(k 0.48 + b) (k 1.18, b -0.011, Ku 0.148 = field fit) equals the line radius, with acc 4 / dec 7 limits."""
import sys, os, numpy as np
sys.argv = ['x']; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import localize as Z
from scipy.optimize import minimize
L = Z.L; q = np.arange(27., 48., .15); f = lambda a: np.interp(q, np.r_[Z.S, L], np.r_[a, a[0]])
P = np.c_[f(Z.cl[:, 0]), f(Z.cl[:, 1])]
for _ in range(3): P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
d = np.gradient(P, axis=0); n = np.c_[-d[:, 1], d[:, 0]] / np.hypot(*d.T)[:, None]
def free(p): i = ((p[1] - Z.OY) / Z.RES).astype(int); j = ((p[0] - Z.OX) / Z.RES).astype(int); return not Z.occ[i, j]
def reach(p, v):
    for r in np.arange(0, 2., .01):
        if not free(p + r * v): return r
    return 2.
wl = np.array([reach(p, v) for p, v in zip(P, n)]); wr = np.array([reach(p, -v) for p, v in zip(P, n)]); print('corridor width s 31-45: min %.2f median %.2f m' % ((wl + wr)[(q > 31) & (q < 45)].min(), np.median((wl + wr)[(q > 31) & (q < 45)])))
def curv(o):
    X = P + o[:, None] * n; a, b, c = X[:-2], X[1:-1], X[2:]; A = (b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]; e = np.hypot(*(b - a).T) * np.hypot(*(c - b).T) * np.hypot(*(c - a).T)
    return 2 * A / np.maximum(e, 1e-9), np.r_[0, np.cumsum(np.hypot(*np.diff(X, axis=0).T))]
for mg in (.10, .05):
    lo, hi = -(wr - .15 - mg), wl - .15 - mg; mid = (lo + hi) / 2; bad = lo > hi; lo = np.where(bad, mid, lo); hi = np.where(bad, mid, hi); kn = np.arange(0, len(q), 3); up = lambda z: np.interp(np.arange(len(q)), kn, z); o = np.clip(0 * mid, lo, hi)[kn]
    for pw in (2, 4, 8, 12):
        cost = lambda z: (np.mean(abs(curv(up(z))[0]) ** pw)) ** (1 / pw) + 60 * np.mean(np.maximum(up(z) - hi, 0) ** 2 + np.maximum(lo - up(z), 0) ** 2) * 100 + 2e-3 * np.mean(np.diff(z, 2) ** 2) * 100
        o = minimize(cost, o, method='L-BFGS-B', options=dict(maxiter=400, maxfun=200000)).x
    k, s = curv(up(o)); k = np.convolve(abs(k), np.ones(3) / 3, 'same'); R = 1 / np.maximum(k, 1e-6); sm = q[1:-1]; tn = np.tan(1.18 * .48 - .011)
    for nm, kf in (('full steer', 1.), ('5% steer reserve', .95)):
        v = np.sqrt(np.clip((R * tn * kf / .33 - 1) / .148, .5, 49)); ds = np.diff(s)[:-1]
        for i in range(1, len(v)): v[i] = min(v[i], np.sqrt(v[i - 1] ** 2 + 2 * 4 * ds[i]))
        for i in range(len(v) - 2, -1, -1): v[i] = min(v[i], np.sqrt(v[i + 1] ** 2 + 2 * 7 * ds[i]))
        m = (sm > 31) & (sm < 45); t = np.sum(ds[m] / v[m]); print('margin %2.0f cm, %-17s' % (100 * mg, nm), 'tightest radii (s: R m -> ground v):', '  '.join('%.1f: %.2f -> %.2f' % (sm[w][np.argmin(R[w])], R[w].min(), v[w].min()) for a, b in ((32, 35.8), (35.8, 39.2), (39.2, 43)) for w in [(sm > a) & (sm < b)]), '| s31-45 time %.2f s' % t)
S = '/tmp/claude-1000/s/723778740543/scratchpad/'
for c in (3, 5, 8):
    A = np.load(S + 'r16_%d.npz' % c)['A']; A = A[A[:, 6] < .045]; s, t, w = A[:, 1], A[:, 0], A[:, 10]; ix = np.flatnonzero((s > 31) & (s < 45) & (w > .3)); g = [z for z in np.split(ix, np.flatnonzero(np.diff(t[ix]) > 3) + 1) if len(z) > 40 and s[z[-1]] > 43.5]
    print('R16 cap %d real: s31-45 time p50 %.2f s (n %d); lowest wheel speed per bend' % (c, np.median([t[z[-1]] - t[z[0]] for z in g]), len(g)), [round(float(np.median([w[z][(s[z] > a) & (s[z] < b)].min() for z in g])), 2) for a, b in ((32, 35.8), (35.8, 39.2), (39.2, 43))], 'ground = about 1.06-1.10 x')
print('radius needed for ground v:', {v: round(.33 * (1 + .148 * v * v) / np.tan(1.18 * .48 - .011), 2) for v in (1.8, 2.0, 2.2, 2.4, 2.6, 2.8)})
