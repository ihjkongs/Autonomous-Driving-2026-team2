"""Which LiDAR differences explain the policy's faster output on the real car? Walls back 2.5 cm, sweep distortion (each beam cast from the pose at
its own time, 270 deg in 18.75 ms), real no-returns, small range noise; same 4-frame policy input. (no driving sim)
usage: scan_gap.py MODEL.ts TRACK.npz BAG [STRIDE]"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import real_vs_sim_scan as X
from scipy.ndimage import distance_transform_edt as edt, zoom
Z, GB = X.Z, X.GB; f = 4; occ = X.occ; sd = (edt(~occ) - edt(occ)) * Z.RES; sd = np.where(sd > 0, sd - Z.RES / 2, sd + Z.RES / 2)
H, W = occ.shape; yy = (np.arange(H * f) + .5) / f - .5; xx = (np.arange(W * f) + .5) / f - .5
from scipy.ndimage import map_coordinates
fine = map_coordinates(sd, np.meshgrid(yy, xx, indexing='ij'), order=1, mode='nearest'); r_ = Z.RES / f
def field(delta): return edt(fine > -delta) * r_
def cast(DT, p):
    c, s = np.cos(p[2] + X.ANG), np.sin(p[2] + X.ANG); r = np.zeros(1080); live = np.ones(1080, bool); h, w = DT.shape
    for _ in range(500):
        i = np.floor((p[1] + r * s - Z.OY) / r_).astype(int); j = np.floor((p[0] + r * c - Z.OX) / r_).astype(int); ok = (i >= 0) & (i < h) & (j >= 0) & (j < w)
        d = np.where(ok, DT[np.clip(i, 0, h - 1), np.clip(j, 0, w - 1)], 0.); r[~ok] = 30.; live &= ok & (d > 1e-4) & (r < 30.); r[live] += np.maximum(d[live] - r_ / 2, r_ / 4)
        if not live.any(): break
    return np.minimum(r, 30.)
ts, npz, b = sys.argv[1:4]; K = int(sys.argv[4]) if len(sys.argv) > 4 else 6; P = X.StandalonePolicy(ts); d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); A = np.load(npz)['A']; t = d['scan_t'] - d['scan_t'][0]
Y = np.c_[A[:, 3:5], np.unwrap(A[:, 5])]; good = A[:, 6] < .035; DL = [0., .025]; FD = [field(x) for x in DL]; rows = []; wd = []; dep = []
def pose(i, q):
    m = good & (abs(A[:, 0] - A[i, 0]) < .2); x = A[m, 0] - A[i, 0]
    if m.sum() < 6: return None
    c = [np.polyfit(x, v, 2) for v in Y[m].T]; e = np.hypot(*(np.polyval(c[k], x) - Y[m, k] for k in (0, 1)))
    return None if np.percentile(e, 90) > .05 else np.stack([np.polyval(k, q - A[i, 0]) for k in c], 1)
def run(x): P.reset(); return [P.predict(np.asarray(g, np.float32), 1. + .025 * k) for k, g in enumerate(x)][-1]
TB = X.ANG / (2 * np.pi) * .025      # beam time from the centre beam: one turn = 25 ms
def castp(DT, ps, gym):      # one pose per beam: cast groups of 12 beams from their own pose
    out = np.empty(1080)
    for g0 in range(0, 1080, 12): out[g0:g0 + 12] = rays(DT, ps[g0 + 6], slice(g0, g0 + 12), gym)
    return out
def rays(DT, p, sl, gym):
    a = p[2] + X.ANG[sl]; c, s = np.cos(a), np.sin(a); r = np.zeros(len(a)); live = np.ones(len(a), bool); h, w = DT.shape; q_ = Z.RES if gym else r_
    for _ in range(500):
        i = np.floor((p[1] + r * s - Z.OY) / q_).astype(int); j = np.floor((p[0] + r * c - Z.OX) / q_).astype(int); ok = (i >= 0) & (i < h) & (j >= 0) & (j < w)
        d = np.where(ok, DT[np.clip(i, 0, h - 1), np.clip(j, 0, w - 1)], 0.); r[~ok] = 30.; live &= ok & (d > 1e-4) & (r < 30.); r[live] += d[live] if gym else np.maximum(d[live] - r_ / 2, r_ / 4)
        if not live.any(): break
    return np.minimum(r, 30.)
N = ['real', 'gym map', 'gym + sweep', 'gym + sweep reversed', 'walls back 2.5', 'walls 2.5 + sweep', 'walls 2.5 + sweep + real no-returns', 'walls 2.5 + sweep + noreturn + far longer']
rng = np.random.RandomState(0); EN = []
for ia in np.flatnonzero(good & (A[:, 10] > 1.))[::K]:
    i = np.argmin(abs(t - A[ia, 0])); q = np.arange(i - 3, i + 1)
    if q[0] < 0 or pose(ia, t[q]) is None: continue
    po = pose(ia, t[q]); pb = [pose(ia, t[k] + TB) for k in q]; pr = [pose(ia, t[k] - TB) for k in q]
    real = np.stack([np.nan_to_num(GB.to_obs(d['amin'], d['inc'], d['scan'][k]).astype(np.float64), nan=30., posinf=30.) for k in q])
    g = np.stack([rays(X.DT, x, slice(None), True) for x in po]); gs = np.stack([castp(X.DT, x, True) for x in pb]); gr = np.stack([castp(X.DT, x, True) for x in pr])
    w0 = np.stack([rays(FD[1], x, slice(None), False) for x in po]); ws = np.stack([castp(FD[1], x, False) for x in pb]); nr = np.where(real > 29, 30., ws); lg = np.where((real > ws + .3) , real, nr)
    S_ = [real, g, gs, gr, w0, ws, nr, lg]; rows.append([A[ia, 1]] + [z for x in S_ for z in run(x)]); EN.append([np.median(abs(np.where(real < 10, x - real, np.nan))[~np.isnan(np.where(real < 10, x, np.nan))]) for x in S_])
R = np.array(rows); corner = (R[:, 0] > 12) & (R[:, 0] < 18); print(b[:34], 'frames', len(R), 'corner', corner.sum())
for k, n in enumerate(N): print('  %-42s speed p50 %.2f p95 %.2f >6 %4.1f%% | vs real p50 %+.2f mean %+.2f corner %+.2f | |steer diff| p50 %.3f | scan |err| p50 %.1f cm' % (n, *np.percentile(R[:, 2 + 2 * k], [50, 95]), 100 * (R[:, 2 + 2 * k] > 6).mean(), np.median(R[:, 2 + 2 * k] - R[:, 2]), np.mean(R[:, 2 + 2 * k] - R[:, 2]), np.median((R[:, 2 + 2 * k] - R[:, 2])[corner]), np.median(abs(R[:, 1 + 2 * k] - R[:, 1])), 100 * np.median([e[k] for e in EN])))
