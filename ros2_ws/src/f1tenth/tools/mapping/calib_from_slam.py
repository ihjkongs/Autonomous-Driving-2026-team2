"""Measure ERPM per m/s, lateral and longitudinal acceleration from SLAM poses + VESC/drive logs.
usage: calib_from_slam.py <bag_dir> <slam_prefix>"""
import sys, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bagdec

bag, pref = sys.argv[1:3]
P = np.load(pref + '_poses.npy')  # t, x, y, yaw
t, x, y, yaw = P.T
# smooth positions/heading over ~0.3 s and differentiate
def sm(a, w=7):
    k = np.ones(w) / w; return np.convolve(np.pad(a, w // 2, mode='edge'), k, 'valid')
yaw_u = np.unwrap(yaw)
xs, ys, ths = sm(x), sm(y), sm(yaw_u)
dt = np.gradient(t)
v = np.hypot(np.gradient(xs), np.gradient(ys)) / dt
w = np.gradient(ths) / dt
a_lon = np.gradient(sm(v, 5)) / dt
core = [(m['stamp'], m['speed']) for _, m in bagdec.read(bag, '/sensors/core')]
core = np.array(core)
erpm = np.interp(t, core[:, 0], core[:, 1])
drv = [(m['stamp'], m['steer'], m['speed']) for _, m in bagdec.read(bag, '/ackermann_cmd')] or \
      [(m['stamp'], m['steer'], m['speed']) for _, m in bagdec.read(bag, '/drive')]
drv = np.array(drv)
steer = np.interp(t, drv[:, 0], drv[:, 1]); cmd = np.interp(t, drv[:, 0], drv[:, 2])
mv = v > 0.8
st_ = mv & (np.abs(w) < 0.15) & (np.abs(a_lon) < 1.0)
ratio = erpm[st_] / v[st_]
print(f'ERPM per m/s (straight, steady, {st_.sum()} samples): median {np.median(ratio):.0f}, IQR {np.percentile(ratio, 25):.0f}-{np.percentile(ratio, 75):.0f}')
print(f'commanded speed x 3350 vs ERPM: median ERPM/(cmd*3350) {np.median(erpm[mv] / np.maximum(cmd[mv] * 3350, 1)):.3f}')
alat = v * np.abs(w)
for lo, hi in ((0.8, 1.8), (1.8, 2.4), (2.4, 3.0), (3.0, 4.0), (4.0, 7.0)):
    s = mv & (v >= lo) & (v < hi)
    big = s & (np.abs(steer) >= 0.35)
    if s.sum() < 20: continue
    print(f'v {lo:.1f}-{hi:.1f}: n {s.sum():4d}  a_lat p50/p90/p99 {np.percentile(alat[s], 50):.2f}/{np.percentile(alat[s], 90):.2f}/{np.percentile(alat[s], 99):.2f}'
          + (f'  |steer|>=0.35: n {big.sum():3d} a_lat p50 {np.median(alat[big]):.2f}, eff steer {np.median(np.arctan(np.abs(w[big]) * 0.33 / v[big])):.3f} rad' if big.sum() >= 10 else ''))
print(f'a_lat overall p95 {np.percentile(alat[mv], 95):.2f} p99 {np.percentile(alat[mv], 99):.2f} max {alat[mv].max():.2f}')
print(f'a_lon p1 (brake) {np.percentile(a_lon[mv], 1):.2f}  p99 (accel) {np.percentile(a_lon[mv], 99):.2f}')
print(f'speed max {v[mv].max():.2f} m/s, mean {v[mv].mean():.2f}')
np.savez(pref + '_dyn.npz', t=t, v=v, w=w, a_lon=a_lon, erpm=erpm, steer=steer, cmd=cmd)
