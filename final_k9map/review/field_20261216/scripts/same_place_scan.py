"""What does the LiDAR see differently at the same place in two drives? (read only) Frames whose map-matched pose is near a given
centre-line s (good fit, small lateral offset) are taken from each drive; each scan is put on a common bearing grid relative to the
centre-line direction and the per-bearing median range is compared.
usage: same_place_scan.py S_LIST NAME=BAG:TRACK.npz NAME=BAG:TRACK.npz     e.g. 3,4,5 a=... b=..."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import localize as Z
SS = [float(x) for x in sys.argv[1].split(',')]; D = {}; grid = np.radians(np.arange(-120, 120.1, 1.))
for a in sys.argv[2:]:
    name, rest = a.split('=', 1); b, npz = rest.split(':'); d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); D[name] = (d, np.load(npz)['A'])
for s0 in SS:
    k0 = np.argmin(abs(Z.S - s0)); M = {}
    for name, (d, A) in D.items():
        t = d['scan_t'] - d['scan_t'][0]; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); m = (A[:, 6] < .03) & (abs(A[:, 1] - s0) < .2) & (abs(A[:, 2] + .08) < .15); R = []
        for r_ in A[m]:
            i = np.argmin(abs(t - r_[0])); r = d['scan'][i].astype(float); r = np.where(np.isfinite(r) & (r > .06), np.minimum(r, 30.), np.nan)
            dth = (r_[5] - Z.TH[k0] + np.pi) % (2 * np.pi) - np.pi; R.append(np.interp(grid, th + dth, r))
        M[name] = (np.nanmedian(np.array(R), 0), m.sum(), np.median(A[m, 2]), np.median(A[m, 10]))
    (na, (ra, ca, la, wa)), (nb, (rb, cb, lb, wb)) = M.items(); df = rb - ra
    print('s %.0f: %s frames %d lat %+.2f wheel %.2f | %s frames %d lat %+.2f wheel %.2f' % (s0, na, ca, la, wa, nb, cb, lb, wb))
    for lo, hi in ((-120, -60), (-60, -30), (-30, -10), (-10, 10), (10, 30), (30, 60), (60, 120)):
        g = (np.degrees(grid) >= lo) & (np.degrees(grid) < hi)
        print('   bearing %+4d..%+4d deg: median range %s %.2f m, %s %.2f m | per-bearing difference median %+.2f, p10 %+.2f, p90 %+.2f m, bearings differing by > 0.3 m: %d of %d' % (
            lo, hi, na, np.nanmedian(ra[g]), nb, np.nanmedian(rb[g]), np.nanmedian(df[g]), np.nanpercentile(df[g], 10), np.nanpercentile(df[g], 90), (abs(df[g]) > .3).sum(), g.sum()))
    big = np.flatnonzero(abs(df) > .3)
    if len(big): print('   bearings with > 0.3 m difference (deg: %s -> %s): %s' % (na, nb, ' '.join('%+d:%.1f->%.1f' % (np.degrees(grid[i]), ra[i], rb[i]) for i in big[:40])))
