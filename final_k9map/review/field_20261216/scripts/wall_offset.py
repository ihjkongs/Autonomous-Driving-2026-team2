"""How far are the real walls from the sim map walls, and does moving the map walls explain the policy's faster output? (no driving sim)
Width test: beam at +90 deg plus beam at -90 deg is independent of the lateral localisation error. Then the policy runs on sim scans whose walls
are smoothed and moved back by delta. usage: wall_offset.py MODEL.ts TRACK.npz BAG [STRIDE]"""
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
Y = np.c_[A[:, 3:5], np.unwrap(A[:, 5])]; good = A[:, 6] < .035; DL = [0., .0125, .025, .0375, .05, .075]; FD = [field(x) for x in DL]; rows = []; wd = []; dep = []
def pose(i, q):
    m = good & (abs(A[:, 0] - A[i, 0]) < .2); x = A[m, 0] - A[i, 0]
    if m.sum() < 6: return None
    c = [np.polyfit(x, v, 2) for v in Y[m].T]; e = np.hypot(*(np.polyval(c[k], x) - Y[m, k] for k in (0, 1)))
    return None if np.percentile(e, 90) > .05 else np.stack([np.polyval(k, q - A[i, 0]) for k in c], 1)
def run(x): P.reset(); return [P.predict(np.asarray(g, np.float32), 1. + .025 * k) for k, g in enumerate(x)][-1]
deg = np.degrees(X.ANG); L90 = abs(deg - 90) < 3; R90 = abs(deg + 90) < 3
for ia in np.flatnonzero(good & (A[:, 10] > 1.))[::K]:
    i = np.argmin(abs(t - A[ia, 0])); q = np.arange(i - 3, i + 1); po = pose(ia, t[q]) if q[0] >= 0 else None
    if po is None: continue
    real = np.stack([np.nan_to_num(GB.to_obs(d['amin'], d['inc'], d['scan'][k]).astype(np.float64), nan=30., posinf=30.) for k in q]); sims = [np.stack([cast(F, x) for x in po]) for F in FD]; gym = np.stack([X.cast(x) for x in po])
    rows.append([A[ia, 1], *run(real), *run(gym), *[z for s in sims for z in run(s)]]); wid = lambda s: np.median(s[-1][L90]) + np.median(s[-1][R90]); wd.append([wid(real), wid(gym), *map(wid, sims)])
R, w = np.array(rows), np.array(wd); m = w[:, 0] < 4; corner = (R[:, 0] > 12) & (R[:, 0] < 18); print(b[:34], 'frames', len(R), 'corner frames', corner.sum())
print('  width left+right at +-90 deg, real minus sim (cm): gym map p25/50/75 %s' % np.round(100 * np.percentile((w[:, 0] - w[:, 1])[m], [25, 50, 75]), 1).tolist(), '|', '  '.join('d%.1fcm %+.1f' % (100 * x, 100 * np.median((w[:, 0] - w[:, 2 + k])[m])) for k, x in enumerate(DL)))
for n, k in [('real scan', 1), ('gym scan', 3)] + [('smooth, walls back %.1f cm' % (100 * x), 5 + 2 * i) for i, x in enumerate(DL)]:
    print('  %-28s speed p50 %.2f p95 %.2f max %.2f  >6 %4.1f%% | vs real p50 %+.2f mean %+.2f, corner s12-18 %+.2f | |steer diff| p50 %.3f' % (n, *np.percentile(R[:, k + 1], [50, 95, 100]), 100 * (R[:, k + 1] > 6).mean(), np.median(R[:, k + 1] - R[:, 2]), np.mean(R[:, k + 1] - R[:, 2]), np.median((R[:, k + 1] - R[:, 2])[corner]) if corner.any() else np.nan, np.median(abs(R[:, k] - R[:, 1]))))
