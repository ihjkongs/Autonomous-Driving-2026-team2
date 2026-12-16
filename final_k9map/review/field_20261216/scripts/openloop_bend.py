"""Open-loop check of the sim plant form in the hairpin (no policy, no driving sim): from the real pose at the start of a window, the recorded steer
commands and the forward speed (GW x wheel speed, env GW, default 1.08) are integrated through K = tan(k u + b) / (1 + Ku v^2) (bicycle model at the rear axle, steer delayed by DELAY),
and the predicted path is compared with the real one at the end of the window. Positive 'wide' = the model ends outside the real path (turns less).
usage: openloop_bend.py TRACK.npz BAG S0 S1 [LIDAR_TO_REAR_AXLE=0.27]"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import localize as Z
A = np.load(sys.argv[1])['A']; d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), sys.argv[2])); s0, s1 = float(sys.argv[3]), float(sys.argv[4]); a = float(sys.argv[5]) if len(sys.argv) > 5 else .27
A = A[A[:, 6] < .035]; t = A[:, 0]; th = np.unwrap(A[:, 5]); xr, yr = A[:, 3] - a * np.cos(th), A[:, 4] - a * np.sin(th); T0 = d['scan_t'][0]
GW = float(os.environ.get('GW', 1.08)); vx = GW * A[:, 10]      # forward speed = GW x wheel speed (the wheel signal is clean; pose differences are too noisy for 1 + Ku v^2)
u = np.unwrap(A[:, 1] * 2 * np.pi / Z.L) * Z.L / 2 / np.pi; lap = np.floor(u / Z.L)
PL = {'C1': (1.18, -.011, .148), 'C3': (1.18, -.011, .12), 'C5': (1.18, -.011, .10)}
print(sys.argv[2][12:40], 'window s %.1f-%.1f, LiDAR %.2f m ahead of the rear axle' % (s0, s1, a)); print('  lap  real: turn deg, v min/mean | plant delay: wide cm (heading short deg) ...')
res = {}
for q in np.unique(lap):
    m = (lap == q) & (A[:, 1] >= s0) & (A[:, 1] <= s1); ix = np.flatnonzero(m)
    if len(ix) < 20 or np.diff(t[ix]).max() > .4 or A[ix, 10].min() < 1.0: continue
    tt = np.arange(t[ix[0]], t[ix[-1]], .005); v = np.interp(tt, t, vx); o = []
    for pn, (k, b, Ku) in PL.items():
        for dl in (.05, .10, .15, .20):
            uu = np.interp(tt + T0 - dl, d['drive_t'], d['drive'][:, 0]); K = np.tan(k * uu + b) / (1 + Ku * v ** 2); h = th[ix[0]] + np.cumsum(v * K / .33) * .005; x = xr[ix[0]] + np.cumsum(v * np.cos(h)) * .005; y = yr[ix[0]] + np.cumsum(v * np.sin(h)) * .005
            e = (x[-1] - xr[ix[-1]], y[-1] - yr[ix[-1]]); hr = th[ix[-1]]; turn = th[ix[-1]] - th[ix[0]]; lat = -e[0] * np.sin(hr) + e[1] * np.cos(hr); wide = -lat * np.sign(turn); o.append((pn, dl, 100 * wide, np.degrees((turn - (h[-1] - th[ix[0]])) * np.sign(turn)))); res.setdefault((pn, dl), []).append(o[-1][2:])
    print('  %2d  %+4.0f deg, v %.2f/%.2f | ' % (q - lap.min(), np.degrees(th[ix[-1]] - th[ix[0]]), v.min(), v.mean()) + '  '.join('%s %.2f: %+.0f (%+.0f)' % x for x in o if x[1] in (.10, .15)))
print('  median over laps: ' + '  '.join('%s %.2f: wide %+.0f cm, heading short %+.0f deg' % (k[0], k[1], *np.median(v, 0)) for k, v in res.items() if k[1] in (.05, .10, .15, .20) and k[0] in ('C1', 'C3')))
