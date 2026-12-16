"""Wheel response per drive (read only): time constant and steady gain of wheel speed (ERPM/3350) after the motor command while speeding up, with the 3.25 m/s2 ceiling, and the wheel acceleration per ampere, to see
whether the car changed (weight, detection box) between drives. Intervals are block bootstraps over 2 s blocks.   usage: tau_by_drive.py BAG [...]"""
import sys, os, struct, itertools, glob, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../tools')); import field_contact_check as F
rng = np.random.default_rng(0)
for b in sys.argv[1:]:
    c = F.GB.connect(sorted(glob.glob(os.path.expanduser('~/projects/') + b + '/*.db3'))[0]); M = F.GB.rows(c, '/commands/motor/speed'); C = F.GB.rows(c, '/sensors/core')
    if len(C) < 500: continue
    t0 = C[0][0] * 1e-9; mt = np.array([x[0] for x in M]) * 1e-9 - t0; mv = np.array([struct.unpack_from('<d', bytes(x), 4)[0] for _, x in M]) / 3350.; ct = np.array([x[0] for x in C]) * 1e-9 - t0; K = np.array([F.parse_core(bytes(x)) for _, x in C])
    g = np.arange(max(mt[0], ct[0]), min(mt[-1], ct[-1]), .02); cm = np.interp(g, mt, mv); w = np.interp(g, ct, K[:, 2] / 3350.); I = np.interp(g, ct, K[:, 0]); n = 15; e = cm[:-n] - w[:-n]; q = (w[:-n] > 1.2) & (w[:-n] < 7.5) & (e > .5) & (e < 2.2); bl = (g[:-n] // 2).astype(int)
    P = {}
    for tau, gain in itertools.product(np.arange(.20, .46, .025), (.92, .94, .96)):
        x = w[:-n].copy(); u = gain * np.r_[cm[0], cm[:-1]]
        for i in range(n): x = x + .02 * np.clip((u[i:len(u) - n + i] - x) / tau, -20., 3.25)
        P[tau, gain] = (x - w[n:])[q] ** 2
    B = bl[q]; ub = np.unique(B); ix = {k: np.flatnonzero(B == k) for k in ub}; T = []
    for r in range(60): s = np.concatenate([ix[k] for k in rng.choice(ub, len(ub))]); T.append(min(P, key=lambda k: P[k][s].mean())[0])
    best = min(P, key=lambda k: P[k].mean()); h = 4; a = np.full(len(g), np.nan); a[h:-h] = (w[2 * h:] - w[:-2 * h]) / (2 * h * .02); m = np.isfinite(a) & (w > 1.5) & (w < 6.5) & (I > 12) & (cm - w > .4); A = np.c_[I[m], w[m], np.ones(m.sum())]; z = np.linalg.lstsq(A, a[m], rcond=None)[0]
    print('%-56s V %.1f | tau %.3f (p10 %.3f p90 %.3f) gain %.2f rms %.3f n %d | wheel accel per A %.3f m/s2, at 20 A and 3.5 m/s %.2f' % (b[6:], np.median(K[:, 3]), best[0], np.percentile(T, 10), np.percentile(T, 90), best[1], np.sqrt(P[best].mean()), q.sum(), z[0], z @ [20, 3.5, 1]))
