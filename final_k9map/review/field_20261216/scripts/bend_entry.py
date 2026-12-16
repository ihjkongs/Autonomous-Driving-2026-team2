"""Every pass of the first bend (s 8.5-12) in several drives: wheel speed on the way in, lateral offset and the smallest body clearance (read only; tracks from lap_profile.py).
Also the time spent per stretch of the lap, so that two speed limits can be compared. Places follow the driven distance (zone_pass.steady_s).
usage: bend_entry.py NAME=TRACK.npz[:T0:T1] [...]"""
import sys, io, contextlib, numpy as np
a = sys.argv; sys.argv = ['zone_pass', a[1].split('=')[1].split(':')[0]]
with contextlib.redirect_stdout(io.StringIO()): import zone_pass as Z
ST = [0, 5, 13, 19, 29, 41, 50.9]; L = Z.L
def at(t, d, v, x): return np.interp(x, d, v)
for x in a[1:]:
    n, r = x.split('='); r = r.split(':'); A = np.load(r[0])['A']; t = A[:, 0]
    s = Z.steady_s(A); u = np.unwrap(s * 2 * np.pi / L) * L / 2 / np.pi; u = np.maximum.accumulate(u); k = np.r_[True, np.diff(u) > 1e-3]
    if len(r) > 2: k &= (t >= float(r[1])) & (t <= float(r[2]))
    A, t, u = A[k], t[k], u[k]; print(n); R = []; T = []
    for q in range(int(u[0] // L), int(u[-1] // L) + 1):
        b = q * L; z = (u >= b + 8.) & (u <= b + 12.5)
        if z.sum() >= 3 and u[0] <= b + 3. and u[-1] >= b + 12.:
            w = (u >= b + 1.5) & (u <= b + 8.5); bad = w.sum() < 4 or np.diff(u[w]).max() > 1.5      # the place jumped on the way in: speeds at s 2-8 would be interpolated
            g = A[z]; i = np.argmin(g[:, 7]); sp = [np.interp(b + p, u, A[:, 10]) for p in (2, 4, 5, 6, 7, 8)]; (None if bad else R.append(sp + [g[i, 7] * 100])); f = (u >= b + 4) & (u <= b + 12.5)
            print('  t %6.1f wheel at s 2 4 5 6 7 8: %s | smallest clearance %5.1f cm %s at t %.2f, wheel there %.2f | steering at the limit (> 0.45) %.2f s' % (np.interp(b + 8, u, t), 'place lost' if bad else ' '.join('%.2f' % v for v in sp), g[i, 7] * 100, 'L' if g[i, 8] > 0 else 'R', g[i, 0], g[i, 10], (np.diff(t[f], append=t[f][-1]) * (A[f, 12] > .45)).sum()))
        e = [b + p for p in ST]
        if u[0] <= e[0] and u[-1] >= e[-1] and np.diff(u[(u >= e[0]) & (u <= e[-1])]).max() < 2.5: T.append(np.diff(np.interp(e, u, t)))
    if R: R = np.array(R); f = R[:, 0] > 5; print('  passes with a known place %d, at speed (wheel > 5 at s 2) %d: median wheel %s, clearance median %.1f min %.1f cm, under 3 cm %d' % (len(R), f.sum(), ' '.join('%.2f' % v for v in np.median(R[f], 0)[:-1]), np.median(R[f, -1]), R[f, -1].min(), (R[f, -1] < 3).sum())) if f.any() else None
    if T: T = np.array(T); print('  full laps %d, median seconds per stretch s %s: %s | sum %.2f' % (len(T), '-'.join('%g' % p for p in ST), ' '.join('%.2f' % v for v in np.median(T, 0)), np.median(T.sum(1))))
