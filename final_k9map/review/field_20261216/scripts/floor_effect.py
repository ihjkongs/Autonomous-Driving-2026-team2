"""What do the floor hits do to the model? (read only, open loop on recorded scans, no driving sim)  Each recorded scan near the straight goes through the model three times:
 asis; cleared = forward beams (+-15 deg) that return > 0.7 m short of the mapped wall (map > 5 m) are set to the mapped distance; floor D = a floor line D m ahead of the car is added (beams longer than D / cos are cut to it).
Prints the model's speed target and steer by 1.5 m of s.   usage: floor_effect.py MODEL.ts NAME=BAG:TRACK.npz [...]   env S0 S1 (43.5 50.8), D (8)"""
import sys, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import real_vs_sim_scan as X
Z, GB, F = X.Z, X.GB, X.Z.F; S0, S1, DD = [float(os.environ.get(n, v)) for n, v in (('S0', 43.5), ('S1', 50.8), ('D', 8))]; M = X.StandalonePolicy(sys.argv[1]); rr = np.arange(.3, 16, .025)
def ray(x, y, a): P = x + rr * np.cos(a)[:, None]; Q = y + rr * np.sin(a)[:, None]; j = ((P - Z.OX) / Z.RES).astype(int); i = ((Q - Z.OY) / Z.RES).astype(int); h, w = Z.D.shape; ok = (i >= 0) & (j >= 0) & (i < h) & (j < w); v = np.zeros(P.shape); v[ok] = Z.D[i[ok], j[ok]]; b = v < .04; return np.where(b.any(1), rr[b.argmax(1)], 16.)
def run(f, d): M.reset(); return np.array([M.predict(np.nan_to_num(GB.to_obs(d['amin'], d['inc'], np.where(g < .02, np.nan, g)).astype(np.float64), nan=30., posinf=30.).astype(np.float32), 1. + .025 * j) for j, g in enumerate(f)][-1], float)
for a in sys.argv[2:]:
    n, r = a.split('='); b, f = r.split(':'); d = F.load(os.path.expanduser('~/projects/') + b); A = np.load(f)['A']; t = d['scan_t'] - d['scan_t'][0]; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); m = np.flatnonzero(abs(th) < np.radians(15)); m2 = np.flatnonzero(abs(th) < np.radians(60)); O = []
    for q in A[(A[:, 1] >= S0) & (A[:, 1] < S1) & (A[:, 6] < .035) & (A[:, 10] > 2)]:
        j = int(np.argmin(abs(t - q[0]))); raw, clr, flo = [], [], []; c = 0
        if j < 3: continue
        for g in range(j - 3, j + 1):
            p = A[np.argmin(abs(A[:, 0] - t[g]))]; s = d['scan'][g].astype(float); raw.append(s); e = ray(p[3], p[4], p[5] + th[m]); z = s.copy(); sh = (z[m] < e - .7) & (e > 5) & (z[m] > 2); z[m[sh]] = np.where(e[sh] > 15.5, 65.5, e[sh]); c = sh.mean(); clr.append(z); y = s.copy(); L = DD / np.cos(th[m2]); y[m2] = np.minimum(np.where(np.isfinite(y[m2]), y[m2], 65.5), L); flo.append(y)
        O.append(np.r_[q[1], c, run(raw, d), run(clr, d), run(flo, d), np.interp(q[0] + d['scan_t'][0], d['drive_t'], d['drive'][:, 1])])
    O = np.array(O); print('%s: frames %d (model speed target m/s / steer)' % (n, len(O)))
    for s in np.arange(S0, S1, 1.5):
        k = (O[:, 0] >= s) & (O[:, 0] < s + 1.5)
        if k.sum() > 2: v = np.median(O[k], 0); print('   s %4.1f-%4.1f n %3d short beams %3.0f%% | as recorded %.2f %+.2f | short beams cleared %.2f %+.2f | floor line at %.0f m added %.2f %+.2f | command then %.2f' % (s, s + 1.5, k.sum(), 100 * v[1], v[3], v[2], v[5], v[4], DD, v[7], v[6], v[8]))
