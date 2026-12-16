"""How much the car really turns for a given steer command, without the map (read only, no simulation): yaw and ground motion come from matching each LiDAR scan with the one 2 frames (0.05 s) later.
Measured heading change over 0.4 s windows is divided by the prediction of the C3 plant (k 1.18 b -0.011 Ku 0.120, delay 0.12 s) driven by the recorded steer command and the measured ground speed.
A ratio is comparable BETWEEN drives; its absolute level carries the scan's own motion distortion.   usage: scan_turn.py NAME=BAG:T0:T1[,T0:T1...] [...]   (windows = driving without wall contact)"""
import sys, os, numpy as np
from multiprocessing import Pool
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../tools')); import field_contact_check as F
K, L, W = 2, .33, .4
def icp(A, B, x0):
    tr = cKDTree(A); a, tx, ty = x0
    for _ in range(25):
        c, s = np.cos(a), np.sin(a); q = B @ np.array([[c, s], [-s, c]]) + [tx, ty]; D, i = tr.query(q, distance_upper_bound=.3); m = np.isfinite(D)
        if m.sum() < 60: return None
        P, Q = B[m], A[i[m]]; pm, qm = P.mean(0), Q.mean(0); U, _, V = np.linalg.svd((P - pm).T @ (Q - qm)); R = V.T @ U.T
        if np.linalg.det(R) < 0: V[1] *= -1; R = V.T @ U.T
        an = np.arctan2(R[1, 0], R[0, 0]); t = qm - R @ pm; e = abs(an - a) + abs(t[0] - tx); a, tx, ty = an, t[0], t[1]
        if e < 1e-5: break
    return a, tx, ty
def one(a):
    n, r = a.split('='); b, w = r.split(':', 1); d = F.load(os.path.expanduser('~/projects/') + b); T0 = d['scan_t'][0]; t = d['scan_t'] - T0; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); k = np.zeros(len(t), bool)
    for q in w.split(','): lo, hi = map(float, q.split(':')); k |= (t >= lo) & (t <= hi)
    def pts(i): r = d['scan'][i].astype(float); m = (r > .12) & (r < 10) & np.isfinite(r); return np.c_[r[m] * np.cos(th[m]), r[m] * np.sin(th[m])][::2]
    O = np.full((len(t), 3), np.nan); x = (0., 0., 0.); C = {}
    for i in np.flatnonzero(k[:-K] & k[K:]):
        for j in (i, i + K):
            if j not in C: C[j] = pts(j)
        o = icp(C[i], C[i + K], x); C.pop(i - 1, None)
        if o is None: x = (0., 0., 0.); continue
        x = o; O[i] = o
    dt = np.r_[t[K:] - t[:-K], [np.nan] * K]; tm = t + dt / 2; yr = O[:, 0] / dt; vg = np.hypot(O[:, 1], O[:, 2]) / dt; g = np.isfinite(yr) & (vg < 9); G = np.arange(0, t[-1], .01); near = np.min(abs(G[:, None] - tm[g][np.clip(np.searchsorted(tm[g], G)[:, None] + np.arange(-1, 1), 0, g.sum() - 1)]), 1) < .06
    Y, V = np.interp(G, tm[g], yr[g]), np.interp(G, tm[g], vg[g]); u = np.interp(G - .12, d['drive_t'] - T0, d['drive'][:, 0]); wh = np.interp(G, d['odom_t'] - T0, d['odom_v']); p = V * np.tan(1.18 * u - .011) / (L * (1 + .12 * V ** 2)); m = int(W / .01); R = []
    for i in range(0, len(G) - m, m):
        s = slice(i, i + m)
        if near[s].all(): R.append((G[i] + W / 2, Y[s].sum() * .01, p[s].sum() * .01, V[s].mean(), wh[s].mean(), np.abs(u[s]).mean(), wh[s][-1] - wh[s][0]))
    return n, np.array(R), np.c_[G, Y, V, u, wh, p, near]
if __name__ == '__main__':
    A = sys.argv[1:]
    with Pool(4) as P: X = P.map(one, A, chunksize=1)
    if os.environ.get('SAVE'): np.savez(os.environ['SAVE'], **{n: s for n, _, s in X})
    for n, R, _ in X:
        q = np.abs(np.degrees(R[:, 2])) > 8; z = R[:, 1] / np.where(R[:, 2] == 0, np.nan, R[:, 2]); o = []
        for lo, hi in ((1.2, 2.2), (2.2, 3.2), (3.2, 4.2), (4.2, 5.2), (5.2, 7)):
            m = q & (R[:, 3] >= lo) & (R[:, 3] < hi); o.append('%.1f-%.1f %s n %2d' % (lo, hi, '%.2f (%.2f-%.2f)' % (np.median(z[m]), *np.percentile(z[m], [25, 75])) if m.sum() > 2 else '   -           ', m.sum()))
        rng = np.random.default_rng(0); sl = q & (R[:, 3] > 1.2) & (R[:, 3] < 3.2) & (R[:, 5] > .30); bs = [np.median(rng.choice(z[sl], sl.sum())) for _ in range(1000)] if sl.sum() > 3 else [np.nan]; print('%-13s hairpin speeds (1.2-3.2 m/s, steer > 0.30): %.3f, 90%% interval %.3f-%.3f, n %d' % (n, np.median(z[sl]) if sl.any() else np.nan, *np.percentile(bs, [5, 95]), sl.sum()))
        st = (R[:, 5] < .12) & (R[:, 4] > 3); f = q & (R[:, 5] > .40)
        print('%-13s turn measured / C3 by ground speed: %s | full steer (> 0.40): %.2f n %d, speed %.2f | ground / wheel: straight %.3f, turning %.3f' % (n, ' | '.join(o), np.median(z[f]) if f.any() else np.nan, f.sum(), np.median(R[f, 3]) if f.any() else np.nan, np.median((R[:, 3] / R[:, 4])[st]), np.median((R[:, 3] / np.maximum(R[:, 4], .1))[q])))
