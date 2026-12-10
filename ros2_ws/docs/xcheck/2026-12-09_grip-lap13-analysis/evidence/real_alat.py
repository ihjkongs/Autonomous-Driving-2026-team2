"""real-car lateral acceleration from SLAM yaw rate (w) x speed; dyn npz made by src/f1tenth/tools/mapping/calib_from_slam.py
(v, w from SLAM poses smoothed 7 samples; erpm from /sensors/core; steer = /ackermann_cmd steering command).
run from ros2_ws: src/f1tenth/.venv/Scripts/python.exe docs/xcheck/2026-12-09_grip-lap13-analysis/evidence/real_alat.py"""
import os, numpy as np
H = os.path.dirname(os.path.abspath(__file__))
def ma(x, n): return np.convolve(x, np.ones(n) / n, 'same')
for f in ['m24slam_dyn.npz', 'm24l8_dyn.npz']:
    d = np.load(os.path.join(H, f)); v, w, e, st = d['v'], d['w'], np.abs(d['erpm']), np.abs(d['steer'])
    mv = v > 1.0
    k = np.median(v[mv & (np.abs(w) < 0.3)] / np.maximum(e[mv & (np.abs(w) < 0.3)], 1)); vw = e * k
    print(f, 'samples |w|>5 rad/s (SLAM jumps):', int(np.sum(np.abs(w) > 5)), '| raw SLAM v*w p99 %.1f max %.1f' % (np.percentile(np.abs(v * w)[mv], 99), np.abs(v * w)[mv].max()))
    for n in (4, 8):
        wf = ma(np.clip(w, -5, 5), n); a = np.abs(ma(vw, n) * wf)
        out = ['avg %.2fs: p99 %.1f p99.9 %.1f max %.1f' % (n * 0.026, np.percentile(a[mv], 99), np.percentile(a[mv], 99.9), a[mv].max())]
        for lo, hi in ((2, 3), (3, 4), (4, 5), (5, 7)):
            m = mv & (vw >= lo) & (vw < hi)
            top = m & (a >= np.percentile(a[m], 99))
            out.append('v%d-%d p99 %.1f max %.1f (cmd steer at top1%% %.2f)' % (lo, hi, np.percentile(a[m], 99), a[m].max(), np.median(st[top])))
        print('  wheel-speed ' + ' | '.join(out))
