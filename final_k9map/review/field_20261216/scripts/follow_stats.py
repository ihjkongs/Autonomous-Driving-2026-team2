"""Other car in the real scans of a two-car drive (read only): beams whose range is much shorter than the map's own scan at the tracked
pose are taken as 'not on the map' (the other car). Reports how often a car is in view, the following distance against own wheel speed,
and how the car looks to the LiDAR (width in beams and metres, error-coded beams next to it). Saves per-frame labels if OUT is set.
usage: follow_stats.py BAG TRACK.npz MAP.png [STRIDE]"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import real_vs_sim_scan as X
from PIL import Image
from scipy.ndimage import distance_transform_edt as edt
Z = X.Z; b, npz, mp = sys.argv[1:4]; K = int(sys.argv[4]) if len(sys.argv) > 4 else 2
X.DT = edt(~(np.asarray(Image.open(mp).convert('L'))[::-1] <= 128)) * Z.RES
d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); A = np.load(npz)['A']; t0 = d['scan_t'][0]; st = d['scan_t'] - t0; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1])
ot, ov = d['odom_t'] - t0, d['odom_v']; R = []; LAB = []
for k in np.flatnonzero(A[:, 6] < .045)[::K]:
    i = np.argmin(abs(st - A[k, 0])); r = d['scan'][i].astype(float); ok = np.isfinite(r) & (r > .02) & (r < 10); sim = np.interp(th, X.ANG, X.cast(A[k, 3:6]))
    obj = ok & (r < sim - .30) & (abs(th) < np.radians(100)) & (r < 4.); err = (r < .02)
    if obj.sum() < 8: R.append([A[k, 0], A[k, 1], np.interp(A[k, 0], ot, ov), 0, np.nan, np.nan, np.nan, err.sum(), A[k, 11]]); continue
    j = np.flatnonzero(obj); m = j[np.argmin(r[j])]; near = j[abs(r[j] - r[m]) < .5]; w = np.hypot(r[near[0]] * np.cos(th[near[0]]) - r[near[-1]] * np.cos(th[near[-1]]), r[near[0]] * np.sin(th[near[0]]) - r[near[-1]] * np.sin(th[near[-1]]))
    R.append([A[k, 0], A[k, 1], np.interp(A[k, 0], ot, ov), obj.sum(), r[m], np.degrees(th[m]), w, err.sum(), A[k, 11]]); LAB.append((i, obj))
R = np.array(R); n = len(R); c = R[:, 3] > 0; print(b[12:], '| frames with a good pose %d (%.0f s)' % (n, n * K * .05))
print('  another object within 4 m in view: %d frames (%.0f%%), beams labelled not-on-map: %d in all, per frame p50 %d' % (c.sum(), 100 * c.mean(), R[c, 3].sum(), np.median(R[c, 3])))
f = c & (abs(R[:, 5]) < 20) & (R[:, 2] > .5); print('  ahead within +-20 deg while moving: %d frames (%.0f s)' % (f.sum(), f.sum() * K * .05))
if f.sum() > 20:
    print('    distance to it: p5 %.2f p25 %.2f p50 %.2f p75 %.2f m | own wheel speed p50 %.2f m/s' % (*np.percentile(R[f, 4], [5, 25, 50, 75]), np.median(R[f, 2])))
    for lo, hi in ((0, .6), (.6, 1.), (1., 1.5), (1.5, 2.5), (2.5, 4.)):
        m = f & (R[:, 4] >= lo) & (R[:, 4] < hi)
        if m.sum() > 5: print('    distance %.1f-%.1f m: %4d frames, own wheel p10/p50/p90 %.2f/%.2f/%.2f, speed command p50 %.2f' % (lo, hi, m.sum(), *np.percentile(R[m, 2], [10, 50, 90]), np.median(R[m, 8])))
w = R[c & (R[:, 4] > .5) & (R[:, 4] < 2.) & (abs(R[:, 5]) < 30), 6]; print('  width of the nearest cluster seen at 0.5-2 m ahead: p10 %.2f p50 %.2f p90 %.2f m (n %d)' % (*np.percentile(w, [10, 50, 90]), len(w)))
e = R[:, 7] > 0; print('  frames with error-coded beams (< 0.02 m): %d; of these with another object in view: %d' % (e.sum(), (e & c).sum()))
if os.environ.get('OUT'): np.savez_compressed(os.environ['OUT'], R=R, idx=np.array([i for i, _ in LAB]), obj=np.array([o for _, o in LAB]))
