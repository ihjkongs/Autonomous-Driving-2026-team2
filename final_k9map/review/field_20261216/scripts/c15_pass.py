"""Crash corner (s 11-18) pass by pass from lap_profile tracks (read only): wheel speed and line against the smallest clearance,
a straight-line fit of clearance on the wheel speed inside the bend, and a lap-time estimate for speed caps that were not driven.
usage: c15_pass.py CAP=TRACK.npz [CAP=TRACK.npz ...]   e.g. 3=r16_3.npz 5=r16_5.npz 8=r16_8.npz  (tracks saved by lap_profile.py with OUT=...)
columns of a track: t, s, lat, x, y, theta, fit, clearance, side, cx, wheel v, speed command, steer"""
import sys, numpy as np
L = 50.9; T = {}; R = []
def at(B, s0, c):
    k = np.argmin(abs(B[:, 1] - s0)); return B[k, c] if abs(B[k, 1] - s0) < .4 else np.nan
for a in sys.argv[1:]:
    cap, f = a.split('=', 1); cap = float(cap); A = np.load(f)['A']; A = A[A[:, 6] < .045]; u = np.unwrap(A[:, 1] * 2 * np.pi / L) * L / 2 / np.pi; T[cap] = (A, u)
    lap = np.floor((u - 5.) / L); print('cap %g: %s' % (cap, f.split('/')[-1])); print('   t    wheel: s11-12.5 s12-13 s13.5-14.5 min13-14.5 s15.5 | cmd s13.5 s15 | lat s12 s13.5 s15  min | steer>=.45 | clearance side at s')
    for k in np.unique(lap):
        B = A[(lap == k) & (A[:, 1] > 10.5) & (A[:, 1] < 18.5)]
        if len(B) < 8 or B[:, 1].min() > 12.2 or B[:, 1].max() < 15.3: continue
        m = lambda a, b, fn=np.mean: fn(B[(B[:, 1] >= a) & (B[:, 1] < b), 10]) if ((B[:, 1] >= a) & (B[:, 1] < b)).any() else np.nan
        C = B[(B[:, 1] > 13.5) & (B[:, 1] < 17.5)]; j = np.argmin(C[:, 7]); ts = np.median(np.diff(B[:, 0])) * np.sum(abs(C[:, 12]) >= .45)
        r = [B[0, 0], m(11, 12.5), m(12, 13), m(13.5, 14.5), m(13, 14.5, np.min), at(B, 15.5, 10), at(B, 13.5, 11), at(B, 15, 11), at(B, 12, 2), at(B, 13.5, 2), at(B, 15, 2), C[:, 2].min(), ts, 100 * C[j, 7]]
        R.append([cap] + r); print(' %6.1f        %4.2f     %4.2f    %4.2f       %4.2f     %4.2f |   %4.2f  %4.2f | %+5.2f %+5.2f %+5.2f %+5.2f |   %4.2f s   | %5.1f cm   %s   %4.1f' % (*r, 'L' if C[j, 8] > 0 else 'R', C[j, 1]))
R = np.array(R); n = ['wheel s11-12.5', 'wheel s12-13', 'wheel s13.5-14.5', 'wheel min s13-14.5', 'wheel s15.5', 'cmd s13.5', 'cmd s15', 'lat s12', 'lat s13.5', 'lat s15', 'lat min', 'steer>=.45']
Q = R[(R[:, 0] > 4) & (R[:, 3] > 3.)]; print('rolling passes at caps above 4 (%d; the standing start is left out): correlation with the clearance' % len(Q))
for i, x in enumerate(n):
    g = np.isfinite(Q[:, i + 2]); a, b = np.polyfit(Q[g, i + 2], Q[g, 14], 1); print('  %-19s r %+.2f  slope %+6.1f cm per unit (n %d)' % (x, np.corrcoef(Q[g, i + 2], Q[g, 14])[0, 1], a, g.sum()))
a, b = np.polyfit(Q[:, 4], Q[:, 14], 1); e = Q[:, 14] - (a * Q[:, 4] + b); print('fit on wheel s13.5-14.5 (range %.2f-%.2f m/s): %.1f cm per 0.1 m/s, residual sd %.1f cm' % (Q[:, 4].min(), Q[:, 4].max(), a / 10, e.std(ddof=2)))
print('  clearance at 3.9 / 4.0 / 4.1 / 4.2 / 4.3 / 4.4 m/s: ' + ' / '.join('%.1f' % (a * v + b) for v in (3.9, 4., 4.1, 4.2, 4.3, 4.4)) + ' cm (below %.2f is extrapolated)' % Q[:, 4].min())
for c in sorted(T):
    q = R[(R[:, 0] == c) & (R[:, 3] > 2.6)]; print('  cap %g: wheel s13.5-14.5 %.2f-%.2f (mean %.2f), clearance %s cm' % (c, q[:, 4].min(), q[:, 4].max(), q[:, 4].mean(), np.round(np.sort(q[:, 14]), 1).tolist()))
if 5. in T:
    def prof(c):
        A, u = T[c]; A = A[u - u[0] > L * .6]; b = np.floor(A[:, 1] / .5).astype(int); return np.array([[np.median(A[b == i, j]) if (b == i).sum() > 1 else np.nan for i in range(int(L / .5) + 1)] for j in (10, 11)])
    v, c = prof(5.); g = np.isfinite(v); v, c = v[g], c[g]; r = np.median(v[c > 4.9] / c[c > 4.9]); print('lap estimate from the cap-5 speed profile (measured lap 12.05 s; wheel/command at the cap %.3f):' % r)
    print('  share of the lap where the cap-5 command is above 4.0 / 4.25 / 4.5 / 4.95: ' + ' / '.join('%.0f%%' % (100 * np.mean(c > x)) for x in (4., 4.25, 4.5, 4.95)))
    for x in (3., 4., 4.25, 4.5): print('  cap %.2f: %.2f s (wheel clipped at %.2f) to %.2f s (command clipped)' % (x, 12.05 * np.sum(1 / np.minimum(v, x * r)) / np.sum(1 / v), x * r, 12.05 * np.sum(1 / np.where(c > x, v * x / c, v)) / np.sum(1 / v)))
    print('  check: cap 3 measured 16.27-16.45 s')
