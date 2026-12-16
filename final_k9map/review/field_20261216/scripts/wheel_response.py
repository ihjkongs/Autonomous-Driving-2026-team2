"""How the wheels follow the motor command (read only, all recordings with /commands/motor/speed and /sensors/core): wheel acceleration and motor current against the gap command - wheel, and a one-step-ahead
fit dv/dt = clip((gain*cmd(t-delay) - v)/tau, -dec, acc) over 0.3 s windows, to see whether an acceleration ceiling exists. Speeds are ERPM/3350.   usage: wheel_response.py BAG [...]"""
import sys, os, struct, itertools, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../tools')); import field_contact_check as F, glob
ALL = []
for b in sys.argv[1:]:
    p = os.path.expanduser('~/projects/') + b; db = sorted(glob.glob(p + '/*.db3'))[0]; c = F.GB.connect(db); M = F.GB.rows(c, '/commands/motor/speed'); C = F.GB.rows(c, '/sensors/core')
    if len(M) < 100 or len(C) < 100: print('%-60s no motor data' % b); continue
    t0 = C[0][0] * 1e-9; mt = np.array([x[0] for x in M]) * 1e-9 - t0; mv = np.array([struct.unpack_from('<d', bytes(x), 4)[0] for _, x in M]) / 3350.; ct = np.array([x[0] for x in C]) * 1e-9 - t0; K = np.array([F.parse_core(bytes(x)) for _, x in C])
    g = np.arange(max(mt[0], ct[0]), min(mt[-1], ct[-1]), .02); cm = np.interp(g, mt, mv); w = np.interp(g, ct, K[:, 2] / 3350.); I = np.interp(g, ct, K[:, 0]); h = 4; a = np.full(len(g), np.nan); a[h:-h] = (w[2 * h:] - w[:-2 * h]) / (2 * h * .02); ca = np.full(len(g), np.nan); ca[h:-h] = (cm[2 * h:] - cm[:-2 * h]) / (2 * h * .02); m = np.isfinite(a) & (w > 1.2) & (w < 7.5); e = cm - w
    if m.sum() < 200: print('%-60s hardly moving' % b); continue
    s = ' '.join('%.1f:%+.1f/%.0fA(%d)' % (x0, np.median(a[q]), np.median(I[q]), q.sum()) for x0, x1 in ((.5, .9), (.9, 1.3), (1.3, 1.7), (1.7, 2.2), (2.2, 3.), (3., 5.)) for q in [m & (e >= x0) & (e < x1)] if q.sum() >= 8); z = ' '.join('%.1f:%+.1f(%d)' % (x0, np.median(a[q]), q.sum()) for x0, x1 in ((.5, .9), (.9, 1.3), (1.3, 2.), (2., 4.)) for q in [m & (-e >= x0) & (-e < x1)] if q.sum() >= 8)
    print('%-58s cmd slope p95 %+.1f p5 %+.1f | accel by gap %s | brake by gap %s | wheel accel p99 %+.1f p1 %+.1f, A max %.0f' % (b[6:], np.nanpercentile(ca[m], 95), np.nanpercentile(ca[m], 5), s, z, np.percentile(a[m], 99), np.percentile(a[m], 1), I[m].max())); ALL.append((b, g, cm, w, m))
R = []
for tau, gain, acc, dly in itertools.product((.18, .22, .26, .30, .35), (.90, .94, .98), (2.5, 2.75, 3.25, 4., 5., 9.), (0., .02, .04, .06)):
    E = []
    for b, g, cm, w, m in ALL:
        k = int(round(dly / .02)); u = gain * np.r_[np.full(k, cm[0]), cm[:len(cm) - k]]; v = w.copy(); n = 15; x = w[:-n].copy()      # 0.3 s ahead from every sample
        for i in range(n): x = x + .02 * np.clip((u[i:len(u) - n + i] - x) / tau, -7., acc)
        up = m[:-n] & (u[:-n] - w[:-n] > .5); E.append((x - w[n:])[up])
    E = np.concatenate(E); R.append((np.sqrt(np.mean(E ** 2)), tau, gain, acc, dly, np.mean(E)))
print('0.3 s prediction while speeding up: rms error (m/s), tau, gain, acceleration ceiling, delay, mean error'); R.sort()
for r in R[:8]: print('  %.3f tau %.2f gain %.2f ceiling %.2f delay %.2f bias %+.3f' % r)
for acc in (2.5, 2.75, 3.25, 4., 5., 9.): r = min(x for x in R if x[3] == acc); print('  best with ceiling %.2f: rms %.3f (tau %.2f gain %.2f delay %.2f) bias %+.3f' % (acc, r[0], r[1], r[2], r[4], r[5]))
