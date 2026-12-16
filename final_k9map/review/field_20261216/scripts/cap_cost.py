"""What does the steer-linked cap cost, and where? Quasi-static speed plan on B's teacher path (W004 out_vm03_v07), NOT a driving simulation:
v <= vmax, v <= the speed at which the steering authority u = U still gives the path curvature (kappa L = tan(k u + b)(1+.008v^2)/(1+Ku v^2)),
then forward/backward accel 4 / decel 7. With a cap: v <= SteerCap.raw(steer needed at v), kept for hold seconds. No policy error, no delay."""
import os, sys, json, numpy as np
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')); sys.path.insert(0, R + '/overlay/files/src/f1tenth')
import mzK_steercap as SC
z = np.load(R + '/lab/reports/W004_files/out_vm03_v07.npz', allow_pickle=True); print({k: getattr(z[k], 'shape', None) for k in z.files})
key = [k for k in z.files if getattr(z[k], 'ndim', 0) == 2 and z[k].shape[1] >= 2 and len(z[k]) > 50][0]; P = z[key][:, :2].astype(float)
if np.hypot(*(P[0] - P[-1])) < 1e-6: P = P[:-1]
d = np.hypot(*np.diff(np.r_[P, P[:1]], axis=0).T); s = np.r_[0, np.cumsum(d)]; L = s[-1]; N = int(L / .05); q = np.arange(N) * L / N
X = np.interp(q, s, np.r_[P[:, 0], P[0, 0]]); Y = np.interp(q, s, np.r_[P[:, 1], P[0, 1]]); ds = L / N
def sm(a, n=7): return np.convolve(np.r_[a[-n:], a, a[:n]], np.ones(n) / n, 'same')[n:-n]
def D(a): return (np.roll(a, -1) - np.roll(a, 1)) / (2 * ds)
X, Y = sm(X), sm(Y); x1, y1 = D(X), D(Y); K = sm((x1 * D(y1) - y1 * D(x1)) / (x1 ** 2 + y1 ** 2) ** 1.5)
cl = np.loadtxt(R + '/overlay/files/src/f1tenth/installation/maps/FinalIsland_20261215_out/FinalIsland_20261215_out_centerline.csv', delimiter=',')[:, :2]
cs = np.r_[0, np.cumsum(np.hypot(*np.diff(cl, axis=0).T))]; CS = cs[[np.argmin(np.hypot(*(cl - (a, b)).T)) for a, b in zip(X, Y)]]
V = np.arange(.8, 8.01, .02); WB = .33
def need(Ku, k=1.18, b=-.011): return (np.arctan(np.abs(K)[:, None] * WB * (1 + Ku * V ** 2) / (1 + .008 * V ** 2)) - (b * np.sign(K))[:, None]) / k
def plan(vm, Ku, sc=None, U=.44, hold=True):
    u = need(Ku); ok = (u <= U) & (V <= vm)
    if sc: c = SC.SteerCap(**SC.VARIANTS[sc]); cap = np.array([[c.raw(a) for a in row] for row in u]); ok &= V <= np.maximum(cap, V[0] + .01)
    v = np.array([V[np.flatnonzero(~r)[0] - 1] if (~r).any() and (~r).argmax() > 0 else (V[0] if (~r).any() else V[-1]) for r in ok])
    def fb(v):
        for _ in range(2):
            for i in range(N): v[i] = min(v[i], np.sqrt(v[i - 1] ** 2 + 2 * 4 * ds))
            for i in range(N - 1, -1, -1): v[i] = min(v[i], np.sqrt(v[(i + 1) % N] ** 2 + 2 * 7 * ds))
        return v
    v = fb(v)
    if sc and hold:
        for _ in range(3):
            un = np.array([np.interp(a, V, r) for a, r in zip(v, u)]); c0 = np.array([c.raw(a) for a in un]); t = np.cumsum(ds / v); T = t[-1]; h = c0.copy()
            for i in np.flatnonzero(np.isfinite(c0)):
                j = i
                for m in range(1, N):
                    j = (i + m) % N; dt = (t[j] - t[i]) % T
                    if dt > SC.DEFAULT['hold']: break
                    h[j] = min(h[j], c0[i])
            v = fb(np.minimum(v, h))
    return v
SEC = [('s 5-18 first corner + narrow bend', 5, 18), ('s 18-31 upper section', 18, 31), ('s 31-45 left-end hairpin', 31, 45), ('rest (bottom straight)', 45, 56)]
def rep(n, v):
    t = ds / v; o = []
    for nm, a, b in SEC: m = ((CS >= a) & (CS < b)) if b <= 45 else ((CS >= a) | (CS < 5)); o.append('%5.2f s (min %.2f)' % (t[m].sum(), v[m].min()))
    print('%-34s lap %.2f  | %s' % (n, t.sum(), ' | '.join(o)))
print('path %.1f m, min radius %.2f m' % (L, 1 / abs(K).max())); print('sections:', [x[0] for x in SEC])
for Ku in (.12, .148):
    print('--- Ku', Ku)
    for vm in (5., 6.):
        rep('limit %g, no forced cap' % vm, plan(vm, Ku))
        for sc in ('sc20n', 'sc18n', 'sc16'): rep('limit %g + %s' % (vm, sc), plan(vm, Ku, sc))
    v = plan(5., Ku); h = (CS >= 31) & (CS < 45); w = v.copy(); w[h] = np.minimum(w[h], np.where(np.array([np.interp(a, V, r) for a, r in zip(v, need(Ku))])[h] >= .36, 2.0, 9)); rep('limit 5, 2.0 in hairpin only', w)
rep('flat limit 2', plan(2., .148)); rep('flat limit 2.6', plan(2.6, .148))
