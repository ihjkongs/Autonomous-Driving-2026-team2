"""Following statistics of a two-car drive from lead_track.py's output (read only): how far, how fast, per distance band, closest moments.
usage: lead_stats.py LEAD.npz T0 T1"""
import sys, numpy as np
L = np.load(sys.argv[1])['L']; T0, T1 = float(sys.argv[2]), float(sys.argv[3]); L = L[(L[:, 0] >= T0) & (L[:, 0] <= T1)]; t = L[:, 0]; f = np.isfinite(L[:, 10]); TL = 50.9
first = t[f & (L[:, 14] < 6)][0]; F = f & (t >= first); d, v, vl, be, cmd = L[:, 14], L[:, 6], L[:, 19], L[:, 15], L[:, 7]
print('first seen %.1f s; from then on seen in %.0f%% of %d frames' % (first, 100 * f[t >= first].mean(), (t >= first).sum()))
print('distance (our body to the nearest seen point): p5 %.2f p25 %.2f p50 %.2f p75 %.2f p95 %.2f min %.2f m' % (*np.percentile(d[F], [5, 25, 50, 75, 95]), d[F].min()))
print('time headway distance/own wheel speed: p5 %.2f p50 %.2f s' % tuple(np.percentile((d / np.maximum(v, .3))[F], [5, 50])))
print('lead speed along the track p10/p50/p90 %.2f/%.2f/%.2f | our wheel over the same frames %.2f/%.2f/%.2f' % (*np.percentile(vl[F], [10, 50, 90]), *np.percentile(v[F], [10, 50, 90])))
print('band          frames  own wheel p10/p50/p90    command p50   closing speed p50')
for lo, hi in ((0, .8), (.8, 1.2), (1.2, 1.6), (1.6, 2.2), (2.2, 3.), (3., 4.), (4., 6.)):
    m = F & (d >= lo) & (d < hi)
    if m.sum() > 4: print('%.1f-%.1f m     %4d   %.2f/%.2f/%.2f            %.2f          %+.2f' % (lo, hi, m.sum(), *np.percentile(v[m], [10, 50, 90]), np.median(cmd[m]), np.median((v - vl)[m])))
c = np.flatnonzero(F & (d < 1.2)); ev = np.split(c, np.flatnonzero(np.diff(t[c]) > 1.5) + 1)
print('moments closer than 1.2 m: %d' % len(ev))
for e in ev:
    if len(e) < 2: continue
    k = e[np.argmin(d[e])]; print('  t %.2f-%.2f | min %.2f m at t %.2f, bearing %+.0f deg, s %.1f | own wheel %.2f command %.2f lead %.2f | our clearance to anything %.0f cm' % (t[e[0]], t[e[-1]], d[k], t[k], be[k], L[k, 1], v[k], cmd[k], vl[k], 100 * L[k, 9]))
