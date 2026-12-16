"""Held-out check of a corrected map (no driving sim): gym-exact scans on the old and the new map at the same poses against the recorded scans, and the
policy output on each. usage: map_check.py MODEL.ts NEWMAP.png TRACK.npz BAG [STRIDE]; PNG=path draws the changed cells"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import real_vs_sim_scan as X
from PIL import Image
from scipy.ndimage import distance_transform_edt as edt
Z, GB = X.Z, X.GB; ts, mp, npz, b = sys.argv[1:5]; K = int(sys.argv[5]) if len(sys.argv) > 5 else 4; new = np.asarray(Image.open(mp).convert('L'))[::-1] <= 128; DT = {'old map': X.DT, 'new map': edt(~new) * Z.RES}
if os.environ.get('PNG'):
    c = np.full(new.shape + (3,), 255, np.uint8); o = X.occ; c[new] = 110; c[o & ~new] = (220, 60, 60); c[~o & new] = (40, 90, 220); Image.fromarray(c[::-1]).resize((c.shape[1] * 3, c.shape[0] * 3), 0).save(os.environ['PNG'])
P = X.StandalonePolicy(ts); d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); A = np.load(npz)['A']; t = d['scan_t'] - d['scan_t'][0]; Y = np.c_[A[:, 3:5], np.unwrap(A[:, 5])]; good = A[:, 6] < .035
def pose(i, q):
    m = good & (abs(A[:, 0] - A[i, 0]) < .2); x = A[m, 0] - A[i, 0]
    if m.sum() < 6: return None
    c = [np.polyfit(x, v, 2) for v in Y[m].T]; e = np.hypot(*(np.polyval(c[k], x) - Y[m, k] for k in (0, 1)))
    return None if np.percentile(e, 90) > .05 else np.stack([np.polyval(k, q - A[i, 0]) for k in c], 1)
def run(x): P.reset(); return [P.predict(np.asarray(g, np.float32), 1. + .025 * k) for k, g in enumerate(x)][-1]
rows, er = [], []
for ia in np.flatnonzero(good & (A[:, 10] > 1.))[::K]:
    i = np.argmin(abs(t - A[ia, 0])); q = np.arange(i - 3, i + 1); po = pose(ia, t[q]) if q[0] >= 0 else None
    if po is None: continue
    real = np.stack([np.nan_to_num(GB.to_obs(d['amin'], d['inc'], d['scan'][k]).astype(np.float64), nan=30., posinf=30.) for k in q]); v = [A[ia, 1], *run(real)]; e = []
    for n in DT: X.DT = DT[n]; s = np.stack([X.cast(x) for x in po]); v += run(s); m = real[-1] < 10; z = (real[-1] - s[-1])[m]; e += [np.median(abs(z)), np.mean(z > .3), np.mean(z < -.3), np.median(z)]
    rows.append(v); er.append(e)
R, e = np.array(rows), 100 * np.array(er); co = (R[:, 0] > 12) & (R[:, 0] < 18); print(b[:34], 'frames', len(R), 'corner', co.sum())
for k, n in enumerate(['recorded'] + list(DT)):
    q = R[:, 2 + 2 * k]; dv = q - R[:, 2]; ex = '' if not k else '| range |err| p50 %.1f cm, bias %+.1f cm, real longer %.1f%%, shorter %.1f%%' % (np.median(e[:, 4 * k - 4]), np.median(e[:, 4 * k - 1]), e[:, 4 * k - 3].mean(), e[:, 4 * k - 2].mean())
    print('  %-9s speed p50 %.2f p95 %.2f >6 %4.1f%% | vs recorded p50 %+.2f mean %+.2f |.| %.2f, corner s12-18 %+.2f | |steer diff| p50 %.3f %s' % (n, *np.percentile(q, [50, 95]), 100 * (q > 6).mean(), np.median(dv), dv.mean(), abs(dv).mean(), np.median(dv[co]), np.median(abs(R[:, 1 + 2 * k] - R[:, 1])), ex))
