"""Policy output on the recorded scan against the output on the gym-exact scan of a map at the same poses, by 1 m of s (no driving sim).
Shows where along the track the map still makes the policy steer or speed differently from the real LiDAR.
usage: region_policy_check.py MODEL.ts MAP.png TRACK.npz BAG S_LO S_HI [STRIDE]"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import real_vs_sim_scan as X
from PIL import Image
from scipy.ndimage import distance_transform_edt as edt
Z, GB = X.Z, X.GB; ts, mp, npz, b = sys.argv[1:5]; lo, hi = float(sys.argv[5]), float(sys.argv[6]); K = int(sys.argv[7]) if len(sys.argv) > 7 else 2
X.DT = edt(~(np.asarray(Image.open(mp).convert('L'))[::-1] <= 128)) * Z.RES
P = X.StandalonePolicy(ts); d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); A = np.load(npz)['A']; t = d['scan_t'] - d['scan_t'][0]; Y = np.c_[A[:, 3:5], np.unwrap(A[:, 5])]; good = A[:, 6] < .035
def pose(i, q):
    m = good & (abs(A[:, 0] - A[i, 0]) < .2); x = A[m, 0] - A[i, 0]
    if m.sum() < 6: return None
    c = [np.polyfit(x, v, 2) for v in Y[m].T]; e = np.hypot(*(np.polyval(c[k], x) - Y[m, k] for k in (0, 1)))
    return None if np.percentile(e, 90) > .05 else np.stack([np.polyval(k, q - A[i, 0]) for k in c], 1)
def run(x): P.reset(); return [P.predict(np.asarray(g, np.float32), 1. + .025 * k) for k, g in enumerate(x)][-1]
R = []
for ia in np.flatnonzero(good & (A[:, 10] > 1.) & (A[:, 1] >= lo) & (A[:, 1] < hi))[::K]:
    i = np.argmin(abs(t - A[ia, 0])); q = np.arange(i - 3, i + 1); po = pose(ia, t[q]) if q[0] >= 0 else None
    if po is None: continue
    real = np.stack([np.nan_to_num(GB.to_obs(d['amin'], d['inc'], d['scan'][k]).astype(np.float64), nan=30., posinf=30.) for k in q]); sim = np.stack([X.cast(x) for x in po]); z = (real[-1] - sim[-1]); n = len(z) // 3
    R.append([A[ia, 1], *run(real), *run(sim), *[np.median(z[k * n:(k + 1) * n][real[-1][k * n:(k + 1) * n] < 10]) for k in range(3)]])
R = np.array(R); print(b[12:40], os.path.basename(mp)[:24], 'frames', len(R)); print('   s   n | steer real / map (map-real) | speed real / map (map-real) | range real-map cm: right third, front, left third')
for a in np.arange(lo, hi, 1.):
    m = (R[:, 0] >= a) & (R[:, 0] < a + 1)
    if m.sum() > 3: print('  %3d %3d | %+.2f / %+.2f (%+.3f) | %.2f / %.2f (%+.2f) | %+5.1f %+5.1f %+5.1f' % (a, m.sum(), np.median(R[m, 1]), np.median(R[m, 3]), np.median(R[m, 3] - R[m, 1]), np.median(R[m, 2]), np.median(R[m, 4]), np.median(R[m, 4] - R[m, 2]), *(100 * np.nanmedian(R[m, 5:8], 0))))
