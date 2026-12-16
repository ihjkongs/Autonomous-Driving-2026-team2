"""Scans with a return below the LaserScan's own range_min (the stack node rejects such a scan and disarms the drive in keyboard mode):
how many, which beams, what values, and whether there are any in other bags (read only).
usage: scan_reject.py BAG [BAG ...]"""
import sys, os, glob, numpy as np
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../tools')]
import guard_bag_replay as GB
for b in sys.argv[1:]:
    db = sorted(glob.glob(os.path.join(os.path.expanduser('~/projects'), b, '*.db3')))[0]; c = GB.connect(db); R = GB.rows(c, '/scan'); t0 = R[0][0] * 1e-9; n = 0; ev = []; first = None
    for q, x in R:
        amin, inc, rmin, rmax, r = GB.parse_scan(bytes(x)); bad = np.flatnonzero(r < rmin)
        if first is None: first = (rmin, rmax, len(r))
        if len(bad):
            n += 1; th = np.degrees(amin + inc * bad); ev.append((q * 1e-9 - t0, len(bad), th.min(), th.max(), r[bad].min(), r[bad].max(), np.isnan(r).sum(), np.isinf(r).sum(), float(np.nanmin(np.where(r >= rmin, r, np.nan)))))
    print('%s: scans %d, range_min %.3f range_max %.1f rays %d | scans with a return below range_min: %d' % (b[12:52], len(R), *first, n))
    g = []
    for e in ev:
        if g and e[0] - g[-1][-1][0] < 1.0: g[-1].append(e)
        else: g.append([e])
    for k in g:
        a = np.array(k); print('   t %7.2f-%7.2f s: %3d scans, beams per scan %d-%d, bearing %+.0f..%+.0f deg, values %.4f-%.4f m | nearest valid return %.2f m' % (a[0, 0], a[-1, 0], len(a), a[:, 1].min(), a[:, 1].max(), a[:, 2].min(), a[:, 3].max(), a[:, 4].min(), a[:, 5].max(), a[:, 8].min()))
