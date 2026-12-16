"""First bend, pass by pass, anchored at s = 5 (from the well-fitted frame nearest to it) (read only): entry offset and heading, wheel speed, steer command, and the heading change really made (scan matching, scan_turn.py with SAVE=...) against the C3 prediction.
usage: bend_turn.py SCAN_TURN.npz NAME=TRACK.npz [...]      NAME as in scan_turn.py"""
import sys, io, contextlib, numpy as np
a = sys.argv; sys.argv = ['zone_pass', a[2].split('=')[1]]
with contextlib.redirect_stdout(io.StringIO()): import zone_pass as Z
import localize as LZ
Q = np.load(a[1]); DT = (.2, .4, .6, .8, 1.0); cl = LZ.cl; TH = LZ.TH
for x in a[2:]:
    n, f = x.split('='); A = np.load(f)['A']; s = Z.steady_s(A); t = A[:, 0]; G, Y, V, u, wh, p, near = Q[n].T; M = []; print(n)
    c_ = np.flatnonzero((s > 3.5) & (s < 6.5) & (A[:, 6] < .03)); g_ = np.split(c_, np.flatnonzero(np.diff(t[c_]) > 3) + 1) if len(c_) else []
    for i in [q[np.argmin(abs(s[q] - 5))] for q in g_]:
        t0 = t[i] + (5 - s[i]) / max(np.interp(t[i], G, wh) * 1.07, 1.); j = np.argmin(abs(G - t0)); q = slice(j, j + 101)
        if j + 101 > len(G) or near[q].mean() < .9: print('  t %6.2f  no scan match here' % t0); continue
        k = np.argmin(np.hypot(*(cl - A[i, 3:5]).T)); h = (A[i, 5] - TH[k] + np.pi) % (2 * np.pi) - np.pi; w = lambda v, e: np.interp(t0 + e, G, v); cy, cp, cs = np.cumsum(Y[q]) * .01, np.cumsum(p[q]) * .01, np.cumsum(u[q]) * .01; e = [int(round(z * 100)) for z in DT]
        c = np.nanmin(A[(t > t0) & (t < t0 + 1.4), 2]) * 100 if A.shape[1] > 7 else np.nan
        r = [A[i, 2], np.degrees(h), *[w(wh, z) for z in (0., *DT)], *[cs[z] for z in e], *[np.degrees(cy[z]) for z in e], *[np.degrees(cp[z]) for z in e]]; M.append(r)
        print('  t %6.2f col2 %+.2f heading %+5.1f | wheel %s | steer area %s | turned %s | C3 %s' % (t0, r[0], r[1], ' '.join('%.2f' % z for z in r[2:8]), ' '.join('%+.2f' % z for z in r[8:13]), ' '.join('%4.0f' % z for z in r[13:18]), ' '.join('%4.0f' % z for z in r[18:23])))
    if M: r = np.median([m for m in M if m[2] > 5.4] or [[np.nan] * 23], 0); print('  median of %d fast passes: col2 %+.2f heading %+.1f | wheel %s | steer area %s | turned %s | C3 %s | turned / C3 at 1 s %.2f' % (sum(m[2] > 5.4 for m in M), r[0], r[1], ' '.join('%.2f' % z for z in r[2:8]), ' '.join('%+.2f' % z for z in r[8:13]), ' '.join('%4.0f' % z for z in r[13:18]), ' '.join('%4.0f' % z for z in r[18:23]), r[17] / r[22]))
