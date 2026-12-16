"""LiDAR points that are NOT on the map's walls, seen from one stretch of the lap, drive against drive (read only, no simulation): people, objects or moved walls that the policy sees.
Points of well-fitted frames are put into map coordinates; those inside the track more than 0.25 m from any mapped wall are clustered on a 0.2 m grid.
usage: extra_points.py S0 S1 NAME=BAG:TRACK.npz[:T0:T1] [...]"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import localize as Z
from scipy.spatial import cKDTree
s0, s1 = map(float, sys.argv[1:3]); tr = cKDTree(Z.cl)
def wall(x, y): j = ((x - Z.OX) / Z.RES).astype(int); i = ((y - Z.OY) / Z.RES).astype(int); H, W = Z.D.shape; ok = (i >= 0) & (j >= 0) & (i < H) & (j < W); v = np.full(len(x), 9.); v[ok] = Z.D[i[ok], j[ok]]; return v, ok
for a in sys.argv[3:]:
    n, r = a.split('='); q = r.split(':'); d = Z.F.load(os.path.expanduser('~/projects/') + q[0]); A = np.load(q[1])['A']; t = d['scan_t'] - d['scan_t'][0]; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); lo, hi = (float(q[2]), float(q[3])) if len(q) > 3 else (-1, 1e9)
    k = np.flatnonzero((A[:, 1] >= s0) & (A[:, 1] < s1) & (A[:, 6] < .035) & (A[:, 0] >= lo) & (A[:, 0] <= hi)); C = {}; mn = []
    for f in k:
        i = np.argmin(abs(t - A[f, 0])); R = d['scan'][i].astype(float); m = (R > .1) & (R < 12) & np.isfinite(R); c, s_ = np.cos(A[f, 5] + th[m]), np.sin(A[f, 5] + th[m]); x = A[f, 3] + R[m] * c; y = A[f, 4] + R[m] * s_; v, ok = wall(x, y); e, j = tr.query(np.c_[x, y]); g = (v > .25) & ok & (e < .9); mn.append(g.sum())
        for key in set(zip((x[g] // .2).astype(int), (y[g] // .2).astype(int))): C[key] = C.get(key, 0) + 1
    print('%s s %.0f-%.0f: frames %d, off-wall points per frame median %.0f max %.0f' % (n, s0, s1, len(k), np.median(mn) if mn else 0, max(mn or [0])))
    for (gx, gy), c in sorted(C.items(), key=lambda z: -z[1])[:14]:
        if c >= max(3, .25 * len(k)): p = np.array([gx * .2 + .1, gy * .2 + .1]); e, j = tr.query(p); print('    map x %.1f y %.1f  seen in %d frames, at track place s %.1f, %.2f m from the centre line' % (*p, c, Z.S[j], e))
