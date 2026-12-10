"""Robust grip estimate: yaw rate from SLAM heading over a window, speed from ERPM / 2950.
usage: grip_from_slam.py <slam_prefix> [window_s]   (needs <prefix>_dyn.npz from calib_from_slam.py)"""
import sys, numpy as np
pref = sys.argv[1]; W = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
P = np.load(pref + '_poses.npy'); t, x, y, th = P.T; th = np.unwrap(th)
D = np.load(pref + '_dyn.npz'); erpm, steer = D['erpm'], D['steer']
v = erpm / 2950.0
# centered windows of W seconds
i0 = np.searchsorted(t, t - W / 2); i1 = np.clip(np.searchsorted(t, t + W / 2), 0, len(t) - 1)
dt = t[i1] - t[i0]; ok = dt > 0.6 * W
w = np.where(ok, (th[i1] - th[i0]) / np.maximum(dt, 1e-6), np.nan)
vs = np.where(ok, np.hypot(x[i1] - x[i0], y[i1] - y[i0]) / np.maximum(dt, 1e-6), np.nan)
# steady: steering roughly constant over the window
st_rng = np.array([np.ptp(steer[a:b + 1]) for a, b in zip(i0, i1)])
mv = ok & (v > 0.8)
print(f'window {W} s: SLAM speed / ERPM speed median {np.nanmedian(vs[mv] / v[mv]):.3f}')
alat = v * np.abs(w)
print('speed      n    a_lat p50  p90  p99 | full lock (|steer|>=0.4, steady) n  a_lat p50  eff steer')
for lo, hi in ((0.8, 1.8), (1.8, 2.4), (2.4, 3.0), (3.0, 4.0), (4.0, 7.0)):
    s = mv & (v >= lo) & (v < hi)
    fl = s & (np.abs(steer) >= 0.4) & (st_rng < 0.1)
    if s.sum() < 20: continue
    line = f'{lo:.1f}-{hi:.1f}  {s.sum():5d}   {np.nanpercentile(alat[s], 50):5.2f} {np.nanpercentile(alat[s], 90):5.2f} {np.nanpercentile(alat[s], 99):5.2f}'
    if fl.sum() >= 10:
        line += f' | {fl.sum():4d}  {np.nanmedian(alat[fl]):5.2f}  {np.nanmedian(np.arctan(np.abs(w[fl]) * 0.33 / v[fl])):.3f} rad'
    print(line)
print(f'overall a_lat p95 {np.nanpercentile(alat[mv], 95):.2f}  p99 {np.nanpercentile(alat[mv], 99):.2f}')
a_lon = np.gradient(np.convolve(v, np.ones(9) / 9, 'same'), t)
print(f'a_lon from ERPM: p1 {np.percentile(a_lon[mv], 1):.2f}  p5 {np.percentile(a_lon[mv], 5):.2f}  p95 {np.percentile(a_lon[mv], 95):.2f}  p99 {np.percentile(a_lon[mv], 99):.2f}')
