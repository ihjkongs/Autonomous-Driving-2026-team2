"""Has a wall moved between two drives? (read only, no simulation) From good map-matched frames on the first straight (s 0-6), the real
LiDAR returns of the forward beams are put into map coordinates and expressed as (s, lateral offset from the centre line). The bend's
outer wall (right side, s 6-14) is then compared drive against drive, bin by bin. The poses come from the same map for both drives,
so a difference between the drives is a difference of the real wall (or of the pose fit), not of the map.
usage: wall_place.py NAME=BAG:TRACK.npz[:T0:T1] [...]   env: SIDE=R|L (default R), S0,S1 = s range (6,14), FW = half angle of the beams used, deg (30)"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import localize as Z
from scipy.spatial import cKDTree
tree = cKDTree(Z.cl); out = {}; bins = np.arange(float(os.environ.get('S0', 6.)), float(os.environ.get('S1', 14.)) + .01, 1.); SIDE = os.environ.get('SIDE', 'R'); FW = float(os.environ.get('FW', 30.))
for a in sys.argv[1:]:
    name, rest = a.split('=', 1); q = rest.split(':'); b, npz = q[:2]; T0, T1 = (float(q[2]), float(q[3])) if len(q) == 4 else (-1e9, 1e9); d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); A = np.load(npz)['A']
    t = d['scan_t'] - d['scan_t'][0]; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); fw = abs(th) < np.radians(FW); H = []
    m = (A[:, 6] < .03) & (A[:, 1] > 0.) & (A[:, 1] < 6.) & (abs(A[:, 2]) < .4) & (A[:, 0] >= T0) & (A[:, 0] <= T1)
    for r_ in A[m]:
        i = np.argmin(abs(t - r_[0])); r = d['scan'][i].astype(float); ok = fw & np.isfinite(r) & (r > 1.) & (r < 12.)
        x = r_[3] + r[ok] * np.cos(r_[5] + th[ok]); y = r_[4] + r[ok] * np.sin(r_[5] + th[ok]); _, k = tree.query(np.c_[x, y])
        lat = -(x - Z.cl[k, 0]) * np.sin(Z.TH[k]) + (y - Z.cl[k, 1]) * np.cos(Z.TH[k]); H.append(np.c_[Z.S[k], lat])
    H = np.vstack(H); R = H[(H[:, 1] < -.3) & (H[:, 1] > -1.6)] if SIDE == 'R' else H[(H[:, 1] > .3) & (H[:, 1] < 1.6)]; out[name] = [np.median(R[(R[:, 0] >= u) & (R[:, 0] < u + 1.), 1]) if ((R[:, 0] >= u) & (R[:, 0] < u + 1.)).sum() > 30 else np.nan for u in bins[:-1]]
    print('%s: frames used %d, returns on side %s of s %.0f-%.0f: %d' % (name, m.sum(), SIDE, bins[0], bins[-1], ((R[:, 0] >= bins[0]) & (R[:, 0] < bins[-1])).sum()))
print('wall on side %s, median lateral offset from the centre line (m, negative = right) per 1 m of s from %.0f to %.0f:' % (SIDE, bins[0], bins[-1]))
for k, v in out.items(): print('  %-10s %s' % (k, ' '.join('%6.2f' % x for x in v)))
ks = list(out)
for k in ks[1:]: print('  %s minus %s (%s = wall further out, track wider): %s' % (k, ks[0], 'negative' if SIDE == 'R' else 'positive', ' '.join('%+6.2f' % (x - y) for x, y in zip(out[k], out[ks[0]]))))
