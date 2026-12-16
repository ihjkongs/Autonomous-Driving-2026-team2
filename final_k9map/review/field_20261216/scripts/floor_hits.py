"""Is the LiDAR looking at the floor? (read only, no simulation)  Off-wall points (inside the track, > 0.25 m from any mapped wall) are kept in the CAR's frame. An object or person stays at one map place while the car drives past;
floor hits of a tilted LiDAR stay at one distance ahead of the car (x = h / tan(pitch)) and spread across y.  Prints per drive: share of frames with > 5 such points more than 3 m ahead, their distance ahead, the spread, how that distance
changes while the car moves (0 = moves with the car, -1 = fixed on the map), and the pitch for a LiDAR height H (env H, default 0.17 m).
usage: floor_hits.py NAME=BAG:TRACK.npz[:T0:T1] [...]    env S0, S1 = stretch of the lap (default 42-50.9)"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import localize as Z
from scipy.spatial import cKDTree
s0, s1, h = float(os.environ.get('S0', 42)), float(os.environ.get('S1', 50.9)), float(os.environ.get('H', .17)); tr = cKDTree(Z.cl)
def wall(x, y): j = ((x - Z.OX) / Z.RES).astype(int); i = ((y - Z.OY) / Z.RES).astype(int); H, W = Z.D.shape; ok = (i >= 0) & (j >= 0) & (i < H) & (j < W); v = np.full(len(x), -1.); v[ok] = Z.D[i[ok], j[ok]]; return v
for a in sys.argv[1:]:
    n, r = a.split('='); q = r.split(':'); d = Z.F.load(os.path.expanduser('~/projects/') + q[0]); A = np.load(q[1])['A']; t = d['scan_t'] - d['scan_t'][0]; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); lo, hi = (float(q[2]), float(q[3])) if len(q) > 3 else (-1, 1e9)
    k = np.flatnonzero((A[:, 1] >= s0) & (A[:, 1] < s1) & (A[:, 6] < .04) & (A[:, 0] >= lo) & (A[:, 0] <= hi)); X = []; hit = 0
    for f in k:
        i = np.argmin(abs(t - A[f, 0])); R = d['scan'][i].astype(float); m = (R > 3) & (R < 14) & np.isfinite(R) & (abs(th) < np.radians(20)); cx, cy = R[m] * np.cos(th[m]), R[m] * np.sin(th[m]); c, s_ = np.cos(A[f, 5]), np.sin(A[f, 5]); x = A[f, 3] + c * cx - s_ * cy; y = A[f, 4] + s_ * cx + c * cy
        e, j = tr.query(np.c_[x, y]); g = (wall(x, y) > .25) & (e < .9); hit += g.sum() > 5
        if g.sum() > 5: X.append((A[f, 0], A[f, 1], np.median(cx[g]), np.percentile(cx[g], 90) - np.percentile(cx[g], 10), cy[g].min(), cy[g].max(), g.sum(), np.polyfit(cy[g], cx[g], 1)[0] if np.ptp(cy[g]) > .2 else np.nan))
    X = np.array(X)
    if len(X) < 5: print('%-12s frames %3d | floor-like points in %3.0f%% of the frames' % (n, len(k), 100. * hit / max(len(k), 1))); continue
    u = X[:, 1]; g = np.abs(np.diff(u)) < .6; dx = np.diff(X[:, 2])[g]; du = np.diff(u)[g]; sl = np.polyfit(u, X[:, 2], 1)[0]; D = np.median(X[:, 2])
    print('%-12s frames %3d | floor-like points in %3.0f%% of the frames, %2.0f per frame | %.1f m ahead (p10 %.1f p90 %.1f), depth of the line %.2f m, from y %+.2f to %+.2f, slope %+.2f | distance change per metre driven %+.2f | nose-down pitch for %.2f m height %.2f deg' % (n, len(k), 100. * hit / len(k), np.median(X[:, 6]), D, *np.percentile(X[:, 2], [10, 90]), np.median(X[:, 3]), np.median(X[:, 4]), np.median(X[:, 5]), np.nanmedian(X[:, 7]), sl, h, np.degrees(np.arctan(h / D))))
