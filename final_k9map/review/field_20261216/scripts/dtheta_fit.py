"""Turning response of the real car from heading changes over short windows (read only, no driving sim).
Heading itself comes from the map-tracked poses (a few degrees of error on a change of tens of degrees; no differentiation). The prediction is the
sim plant form integrated over the same window with the recorded steer command and GW x wheel speed:
    yaw rate = v tan(k u(t - delay) + b) / (L (1 + Ku v^2)).
Prints measured / predicted heading change by place and speed for the sim plants and for a refit of (k, b, Ku, delay).
usage: dtheta_fit.py NAME=TRACK.npz:BAG [...]   env GW (default 1.08), T (window s, default 0.5), NOFIT=1 skips the refit"""
import sys, os, numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import localize as Z
GW = float(os.environ.get('GW', 1.08)); T = float(os.environ.get('T', .5)); L = .33; DT = .01; n = int(round(T / DT)); W = []
for a in sys.argv[1:]:
    nm, r = a.split('=', 1); f, b = r.split(':'); A = np.load(f)['A']; d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); A = A[A[:, 6] < .035]; t = A[:, 0]; th = np.unwrap(A[:, 5]); T0 = d['scan_t'][0]
    for i in np.flatnonzero(A[:, 10] > .8)[::2]:
        j = np.searchsorted(t, t[i] + T)
        if j >= len(t) or abs(t[j] - t[i] - T) > .04 or np.diff(t[i:j + 1]).max() > .16: continue
        tt = t[i] + DT * (np.arange(n) + .5); v = GW * np.interp(tt, t, A[:, 10])
        if v.min() < .8 * GW: continue
        W.append((nm, A[i, 1], tt + T0, v, th[j] - th[i], d))
print('windows', len(W), 'of %.1f s, forward speed = %.2f x wheel speed' % (T, GW))
def pred(q, dl):
    o = np.empty(len(W))
    for k, (nm, s, tt, v, dth, d) in enumerate(W): u = np.interp(tt - dl, d['drive_t'], d['drive'][:, 0]); o[k] = np.sum(v * np.tan(q[0] * u + q[1]) / (L * (1 + q[2] * v ** 2))) * DT
    return o
Y = np.array([w[4] for w in W]); SS = np.array([w[1] for w in W]); VV = np.array([w[3].mean() for w in W]); NM = np.array([w[0] for w in W]); big = abs(Y) > np.radians(8)
P = {'C1': ((1.18, -.011, .148), .15), 'C3': ((1.18, -.011, .12), .15), 'C5': ((1.18, -.011, .10), .15), 'C8': ((1.25, -.011, .148), .15)}; best = None      # C8: as C3 in the hairpin, as little as C1 at speed
for dl in (() if os.environ.get('NOFIT') else (.05, .10, .15, .20)):
    r = least_squares(lambda q: pred(q, dl) - Y, [1.2, 0., .12], bounds=([.7, -.08, 0.], [2.5, .08, .6]), loss='soft_l1', f_scale=.1)
    print('  refit at delay %.2f: k %.3f b %+.4f Ku %.3f | median |error| %.1f deg' % (dl, *r.x, np.degrees(np.median(abs(r.fun))))); c = np.median(abs(pred(r.x, dl) - Y))
    if best is None or c < best[0]: best = (c, tuple(r.x), dl)
if best: P['refit'] = (best[1], best[2])
PR = {k: pred(*v) for k, v in P.items()}
for k, (q, dl) in P.items(): print('%-6s k %.3f b %+.4f Ku %.3f delay %.2f | median |heading error| over %.1f s: %.1f deg (turning windows %.1f deg)' % (k, *q, dl, T, np.degrees(np.median(abs(PR[k] - Y))), np.degrees(np.median(abs(PR[k] - Y)[big]))))
print('measured / predicted heading change (median over windows that turn > 8 deg): ' + '  '.join(P) + ' | n, mean speed')
for w, (lo, hi) in dict(c10=(8, 11.5), c15=(13, 17.5), h1=(31.5, 35.0), h2=(35.6, 38.6), h3=(39.2, 42.5)).items():
    for nm in dict.fromkeys(NM):
        m = big & (SS >= lo) & (SS < hi) & (NM == nm)
        if m.sum() >= 6: print('  %-3s %-4s ' % (w, nm) + '  '.join('%5.2f' % np.median(Y[m] / PR[k][m]) for k in P) + ' | %3d  %.1f m/s' % (m.sum(), np.median(VV[m])))
print('by mean forward speed (turning windows):')
for a, b in ((1.2, 1.8), (1.8, 2.3), (2.3, 2.8), (2.8, 3.4), (3.4, 4.0), (4.0, 4.6), (4.6, 5.2), (5.2, 6.5)):
    m = big & (VV >= a) & (VV < b)
    if m.sum() >= 8: print('  v %.1f-%.1f  ' % (a, b) + '  '.join('%5.2f' % np.median(Y[m] / PR[k][m]) for k in P) + ' | %3d' % m.sum())
print('lateral acceleration (mean speed x heading change / T), m/s^2: measured median and p90 against what C3 predicts for the same commands')
AM = VV * abs(Y) / T; AP = VV * abs(PR['C3']) / T
for a, b in ((2, 4), (4, 6), (6, 8), (8, 10), (10, 12), (12, 16)):
    m = (AP >= a) & (AP < b)
    if m.sum() >= 6: print('  C3 predicts %2d-%2d: measured p50 %.1f p90 %.1f | measured/predicted %.2f | n %d, speed p50 %.1f, by bag %s' % (a, b, np.median(AM[m]), np.percentile(AM[m], 90), np.median(AM[m] / AP[m]), m.sum(), np.median(VV[m]), ' '.join('%s:%d' % (k, (NM[m] == k).sum()) for k in dict.fromkeys(NM))))
print('  highest measured: p99 %.1f, max %.1f m/s^2 (g = 9.8)' % (np.percentile(AM, 99), AM.max()))
