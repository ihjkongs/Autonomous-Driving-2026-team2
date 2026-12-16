"""Ground speed against wheel speed (ERPM/3350) from map-tracked poses (read only): path of the rear axle over 1 s windows / integral of the wheel speed.
usage: ground_wheel.py TRACK.npz ... (TRACK from lap_profile.py with OUT=); env XR = LiDAR ahead of the rear axle (m, default 0.27), T window (s), STEP frames per chord (default 5, about 0.25 s)"""
import sys, os, numpy as np
XR = float(os.environ.get('XR', .27)); T = float(os.environ.get('T', 1.)); STEP = int(os.environ.get('STEP', 5))
for f in sys.argv[1:]:
    A = np.load(f)['A']; B = A[A[:, 6] < .045]; th = np.unwrap(B[:, 5]); x = B[:, 3] - XR * np.cos(th); y = B[:, 4] - XR * np.sin(th); t = B[:, 0]; v = B[:, 10]; R = []
    def arc(i, j):      # chords over STEP frames, each lengthened to the arc for its heading change: single-frame chords add the pose noise to the path
        q = np.unique(np.r_[np.arange(i, j, STEP), j]); h = np.abs(np.diff(th[q])) / 2; return np.sum(np.hypot(np.diff(x[q]), np.diff(y[q])) * np.where(h > 1e-3, h / np.maximum(np.sin(h), 1e-6), 1.))
    for i in range(0, len(B), 2):
        j = np.searchsorted(t, t[i] + T)
        if j >= len(B) or abs(t[j] - t[i] - T) > .06 or np.diff(t[i:j + 1]).max() > .16 or v[i:j + 1].min() < .8: continue
        w = np.sum((v[i:j] + v[i + 1:j + 1]) / 2 * np.diff(t[i:j + 1])); R.append((B[(i + j) // 2, 1], arc(i, j) / w, w / T, abs(th[j] - th[i]), v[j] - v[i]))
    R = np.array(R); print(os.path.basename(f), 'windows', len(R), 'ground/wheel median %.3f, total path / total wheel %.3f' % (np.median(R[:, 1]), np.sum(R[:, 1] * R[:, 2]) / R[:, 2].sum()))
    def row(n, m):
        if m.sum() >= 6: print('  %-34s %.3f  (p25 %.3f p75 %.3f) n %d' % (n, np.median(R[m, 1]), *np.percentile(R[m, 1], [25, 75]), m.sum()))
    for a, b in ((1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 8)): row('wheel %d-%d m/s' % (a, b), (R[:, 2] >= a) & (R[:, 2] < b))
    for n, m in (('speeding up > 1 m/s per window', R[:, 4] > T), ('steady', abs(R[:, 4]) < .3 * T), ('slowing > 1 m/s per window', R[:, 4] < -T), ('turning > 60 deg', R[:, 3] > 1.05), ('turning < 10 deg', R[:, 3] < .17)): row(n, m)
    for a, b in ((0, 5), (5, 10), (10, 15), (15, 20), (20, 25), (25, 31), (31, 35), (35, 40), (40, 45), (45, 51)): row('s %d-%d' % (a, b), (R[:, 0] >= a) & (R[:, 0] < b))
