"""Turn-in of the first bend: is the model's steer different because the car is somewhere else, or because the scan looks different? (read only, open loop)
For each pass (frames s S0-S1) the model gets (a) the recorded scans and (b) scans ray-cast from the map at the same poses. Same poses, so (b) holds everything that position and heading explain.
usage: pose_or_scan.py MODEL.ts NAME=BAG:TRACK.npz [...]   env S0 S1 (4.5 7.5)"""
import sys, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import real_vs_sim_scan as X
Z, GB, F = X.Z, X.GB, X.Z.F; S0, S1 = float(os.environ.get('S0', 4.5)), float(os.environ.get('S1', 7.5)); M = X.StandalonePolicy(sys.argv[1]); rr = np.arange(.1, 16, .025)
def ray(x, y, a): P = x + rr * np.cos(a)[:, None]; Q = y + rr * np.sin(a)[:, None]; j = ((P - Z.OX) / Z.RES).astype(int); i = ((Q - Z.OY) / Z.RES).astype(int); h, w = Z.D.shape; ok = (i >= 0) & (j >= 0) & (i < h) & (j < w); v = np.zeros(P.shape); v[ok] = Z.D[i[ok], j[ok]]; b = v < .04; return np.where(b.any(1), rr[b.argmax(1)], 16.)
def run(f, d): M.reset(); return np.array([M.predict(np.nan_to_num(GB.to_obs(d['amin'], d['inc'], np.where(g < .02, np.nan, g)).astype(np.float64), nan=30., posinf=30.).astype(np.float32), 1. + .025 * j) for j, g in enumerate(f)][-1], float)
for a in sys.argv[2:]:
    n, r = a.split('='); b, f = r.split(':'); d = F.load(os.path.expanduser('~/projects/') + b); A = np.load(f)['A']; t = d['scan_t'] - d['scan_t'][0]; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); O = []
    for q in A[(A[:, 1] >= S0) & (A[:, 1] < S1) & (A[:, 6] < .035) & (A[:, 10] > 3.2)]:
        j = int(np.argmin(abs(t - q[0]))); ps = [A[np.argmin(abs(A[:, 0] - t[g]))] for g in range(j - 3, j + 1)]
        if max(abs(p[0] - t[g]) for p, g in zip(ps, range(j - 3, j + 1))) > .03: continue
        k = np.argmin(np.hypot(*(Z.cl - q[3:5]).T)); hd = np.degrees((q[5] - Z.TH[k] + np.pi) % (2 * np.pi) - np.pi); rs, ms = [d['scan'][g].astype(float) for g in range(j - 3, j + 1)], [ray(p[3], p[4], p[5] + th) for p in ps]; e = ms[-1]; z = rs[-1]; w = np.isfinite(z) & (z < 12) & (e < 12); O.append(np.r_[q[0], q[1], q[2], hd, run(rs, d), run(ms, d), np.median((z - e)[w & (abs(th) < .5)]) if (w & (abs(th) < .5)).sum() > 20 else np.nan, np.interp(q[0] + d['scan_t'][0], d['drive_t'], d['drive'][:, 0])])
    O = np.array(O); print('%s: frames %d' % (n, len(O)))
    for s in np.arange(S0, S1, .5):
        k = (O[:, 1] >= s) & (O[:, 1] < s + .5)
        if k.sum() > 1: v = np.median(O[k], 0); print('   s %.1f n %2d offset %+.2f heading %+5.1f | steer: real scan %+.2f, map scan at the same pose %+.2f | speed: real %.2f, map %.2f | ahead real - map %+.2f m' % (s, k.sum(), v[2], v[3], v[4], v[6], v[5], v[7], v[8]))
