"""Does the car turn less while it brakes? (read only) Measured / predicted heading change over 0.3 s windows (as dtheta_fit.py, plant k/(1+Ku v^2)) split by the wheel acceleration in the window.
usage: brake_turn.py K B KU DELAY GW NAME=TRACK.npz:BAG [...]"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import localize as Z
k, b, Ku, dl, GW = map(float, sys.argv[1:6]); T, DT, L = .3, .01, .33; n = 30; R = []
for a in sys.argv[6:]:
    nm, r = a.split('=', 1); f, bag = r.split(':'); A = np.load(f)['A']; d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), bag)); A = A[A[:, 6] < .035]; t = A[:, 0]; th = np.unwrap(A[:, 5]); T0 = d['scan_t'][0]
    for i in np.flatnonzero(A[:, 10] > 1.5):
        j = np.searchsorted(t, t[i] + T)
        if j >= len(t) or abs(t[j] - t[i] - T) > .04 or np.diff(t[i:j + 1]).max() > .16: continue
        tt = t[i] + DT * (np.arange(n) + .5); v = GW * np.interp(tt + T0, d['odom_t'], d['odom_v']); u = np.interp(tt + T0 - dl, d['drive_t'], d['drive'][:, 0]); p = np.sum(v * np.tan(k * u + b) / (L * (1 + Ku * v * v))) * DT; m = th[j] - th[i]
        if abs(m - p) > .6: continue      # a jump of the map match
        R.append((v.mean(), (np.interp(tt[-1] + T0, d['odom_t'], d['odom_v']) - np.interp(tt[0] + T0, d['odom_t'], d['odom_v'])) / (T - DT), p, m, abs(u).mean()))
R = np.array(R); R[R[:, 2] < 0, 2:4] *= -1; R = R[R[:, 2] > np.radians(6)]; print('windows', len(R), 'plant k %.2f Ku %.3f delay %.2f' % (k, Ku, dl))
for lo, hi in ((1.5, 2.6), (2.6, 3.6), (3.6, 4.6), (4.6, 6.8)):
    o = []
    for a0, a1, nm in ((-20, -4, 'braking > 4'), (-4, -2, 'braking 2-4'), (-2, .7, 'steady'), (.7, 20, 'speeding up')):
        q = R[(R[:, 0] >= lo) & (R[:, 0] < hi) & (R[:, 1] >= a0) & (R[:, 1] < a1)]; o.append('%s %s' % (nm, '%.2f (p25 %.2f p75 %.2f n %d)' % (q[:, 3].sum() / q[:, 2].sum(), *np.percentile(q[:, 3] / q[:, 2], [25, 75]), len(q)) if len(q) > 5 else '-'))
    print('  ground speed %.1f-%.1f: ' % (lo, hi) + ' | '.join(o))
