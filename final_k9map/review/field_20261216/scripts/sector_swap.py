"""Which part of the scan makes the model command a different speed at the same place in two drives? (open loop, no driving sim)
Frames of drive B are paired with frames of drive A at nearly the same map-matched pose (s, lateral offset, heading). The model runs on
B's scans, on A's scans, and on B's scans with one 30-degree sector taken from A. The sector whose swap moves the speed output most of
the way from B to A is where the two drives look different to the model.
usage: sector_swap.py MODEL.ts S_LO S_HI A=BAG:TRACK.npz B=BAG:TRACK.npz"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import real_vs_sim_scan as X
Z, GB = X.Z, X.GB; P = X.StandalonePolicy(sys.argv[1]); lo, hi = float(sys.argv[2]), float(sys.argv[3]); D = []
for a in sys.argv[4:6]:
    name, rest = a.split('=', 1); b, npz = rest.split(':'); d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); A = np.load(npz)['A']; t = d['scan_t'] - d['scan_t'][0]
    m = np.flatnonzero((A[:, 6] < .03) & (A[:, 1] >= lo) & (A[:, 1] < hi) & (A[:, 10] > 4.)); F = []
    for ia in m:
        i = np.argmin(abs(t - A[ia, 0]))
        if i < 3: continue
        F.append((A[ia], np.stack([np.nan_to_num(GB.to_obs(d['amin'], d['inc'], d['scan'][k]).astype(np.float64), nan=30., posinf=30.) for k in range(i - 3, i + 1)])))
    D.append((name, F))
def run(x): P.reset(); return [P.predict(np.asarray(g, np.float32), 1. + .025 * k) for k, g in enumerate(x)][-1]
(na, FA), (nb, FB_) = D; n = FA[0][1].shape[1]; ang = np.degrees(np.linspace(-2.35, 2.35, n)); edges = np.arange(-135, 136, 30); R = []
for rb, ob in FB_:
    c = [(abs(ra[1] - rb[1]) / .15 + abs(ra[2] - rb[2]) / .06 + abs((ra[5] - rb[5] + np.pi) % (2 * np.pi) - np.pi) / np.radians(1.5), k) for k, (ra, oa) in enumerate(FA)]
    e, k = min(c); ra, oa = FA[k]
    if abs(ra[1] - rb[1]) > .2 or abs(ra[2] - rb[2]) > .08 or abs((ra[5] - rb[5] + np.pi) % (2 * np.pi) - np.pi) > np.radians(2.): continue
    row = [rb[1], run(ob)[1], run(oa)[1], rb[10], ra[10]]
    for u in edges[:-1]:
        g = (ang >= u) & (ang < u + 30); h = ob.copy(); h[:, g] = oa[:, g]; row.append(run(h)[1]); row.append(np.median(ob[-1, g] - oa[-1, g]))
    R.append(row)
R = np.array(R); print('pairs %d (s %.0f-%.0f) | model speed on %s scans p50 %.2f, on %s scans p50 %.2f, difference p50 %+.2f | wheel %s %.2f %s %.2f' % (
    len(R), lo, hi, nb, np.median(R[:, 1]), na, np.median(R[:, 2]), np.median(R[:, 1] - R[:, 2]), nb, np.median(R[:, 3]), na, np.median(R[:, 4])))
print('sector (deg, + = left) | speed with this sector from %s: change p50 (share of the %s-%s difference) | range in the sector, %s minus %s, p50' % (na, nb, na, nb, na))
for j, u in enumerate(edges[:-1]):
    ch = R[:, 5 + 2 * j] - R[:, 1]; print('  %+4d..%+4d | %+.2f m/s (%3.0f%%) | %+.2f m' % (u, u + 30, np.median(ch), 100 * np.median(ch) / np.median(R[:, 2] - R[:, 1]), np.median(R[:, 6 + 2 * j])))
