"""Did the car itself change between drives? (read only, no simulation)  Two checks that do not use the map:
 1 wheel acceleration against motor current on near-straight driving (|steer| < 0.12, wheel 2-6.3 m/s): a = c I + d, plus the drag while the current is near zero;
 2 the share of time the wheels stay behind the command.      Only the given time window is used, so that pushing against a wall is left out.
usage: car_change.py NAME=BAG[:T0:T1[,T0:T1...]] [...]"""
import sys, os, glob, struct, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../tools')); import field_contact_check as F
rng = np.random.default_rng(0)
for a in sys.argv[1:]:
    n, r = a.split('='); b, _, w = r.partition(':'); d = F.load(os.path.expanduser('~/projects/') + b); t0 = d['scan_t'][0]; C = F.GB.rows(F.GB.connect(d['db']), '/sensors/core')
    ct = np.array([x[0] for x in C]) * 1e-9 - t0; K = np.array([F.parse_core(bytes(x)) for _, x in C]); g = np.arange(ct[0] + .2, ct[-1] - .2, .04); v = np.interp(g, ct, K[:, 2] / 3350.); I = np.interp(g, ct, K[:, 0]); V = np.interp(g, ct, K[:, 1]) if K.shape[1] > 3 else None
    h = .10; acc = (np.interp(g + h, g, v) - np.interp(g - h, g, v)) / 2 / h; Im = (np.interp(g - h, g, I) + np.interp(g, g, I) + np.interp(g + h, g, I)) / 3; st = np.interp(g, d['drive_t'] - t0, d['drive'][:, 0]); cm = np.interp(g, d['drive_t'] - t0, d['drive'][:, 1])
    k = np.zeros(len(g), bool)
    for q in (w.split(',') if w else ['0:1e9']): lo, hi = map(float, q.split(':')); k |= (g >= lo) & (g <= hi)
    s = k & (abs(st) < .12) & (v > 2.) & (v < 6.3); p = s & (Im > 8); o = []
    bl = (g // 1.).astype(int)
    if p.sum() < 20: print('%-12s too few samples (%d) duration %.0f s' % (n, p.sum(), ct[-1])); continue
    def fit(m): A = np.c_[Im[m], np.ones(m.sum())]; return np.linalg.lstsq(A, acc[m], rcond=None)[0] @ np.array([[20., 28.], [1., 1.]])
    f0 = fit(p); ub = np.unique(bl[p]); bs = []
    for _ in range(300):
        c = rng.choice(ub, len(ub)); m = np.concatenate([np.flatnonzero(p & (bl == i)) for i in c] or [np.zeros(0, int)]); A = np.c_[Im[m], np.ones(len(m))]; bs.append(np.linalg.lstsq(A, acc[m], rcond=None)[0] @ np.array([20., 1.]))
    hi = s & (Im > 24); co = k & (abs(st) < .2) & (abs(Im) < 3) & (v > 2)
    print('%-12s n %4d | accel at 20 A %.2f (p10 %.2f p90 %.2f), at 28 A %.2f | current > 24 A: accel median %.2f n %d | near 0 A: accel %.2f n %d | wheels behind command > 0.8 m/s %.0f%% | top wheel %.2f' % (n, p.sum(), f0[0], *np.percentile(bs, [10, 90]), f0[1], np.median(acc[hi]) if hi.any() else np.nan, hi.sum(), np.median(acc[co]) if co.any() else np.nan, co.sum(), 100 * np.mean((cm - v)[s] > .8), v[k].max()))
