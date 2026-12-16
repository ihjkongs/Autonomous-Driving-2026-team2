"""Does the car's own body (detection box) appear in its LiDAR scans? (read only) Per 5 degree sector: share of rays that are missing / closer than 0.45 m, and the 1st / 5th percentile range, for several drives.
usage: self_returns.py NAME=BAG[:T0:T1] [...]"""
import sys, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../tools')); import field_contact_check as F
D = {}
for a in sys.argv[1:]:
    n, r = a.split('='); r = r.split(':'); d = F.load(os.path.expanduser('~/projects/') + r[0]); t = d['scan_t'] - d['scan_t'][0]; v = np.interp(d['scan_t'], d['odom_t'], d['odom_v']); k = v > 1.
    if len(r) > 2: k &= (t >= float(r[1])) & (t <= float(r[2]))
    S = d['scan'][k].astype(float); th = np.degrees(d['amin'] + d['inc'] * np.arange(S.shape[1])); D[n] = (S, th); print('%s: %d moving scans, %d rays, %.1f to %.1f deg' % (n, len(S), S.shape[1], th[0], th[-1]))
print('sector centre (deg, + left) | per drive: missing %% / < 0.45 m %% / p1 range m / p5 range m')
th = next(iter(D.values()))[1]
for c in np.arange(-132.5, 135, 5):
    o = []
    for n, (S, th) in D.items(): q = S[:, abs(th - c) <= 2.5]; b = ~np.isfinite(q) | (q <= .05) | (q > 60); g = np.where(b, np.nan, q); o.append('%4.1f %5.1f %5.2f %5.2f' % (100 * b.mean(), 100 * np.nanmean(g < .45), np.nanpercentile(g, 1), np.nanpercentile(g, 5)))
    print('%7.1f | ' % c + ' | '.join(o))
for n, (S, th) in D.items():      # rays whose range hardly changes while driving = the car itself
    g = np.where((S > .03) & (S < 60), S, np.nan); sd = np.nanpercentile(g, 90, 0) - np.nanpercentile(g, 10, 0); q = np.flatnonzero((sd < .05)); print('%s: rays with a fixed range while driving: %d %s' % (n, len(q), '' if not len(q) else ['%.0f deg %.2f m' % (th[i], np.nanmedian(g[:, i])) for i in q[::max(1, len(q) // 8)]]))
