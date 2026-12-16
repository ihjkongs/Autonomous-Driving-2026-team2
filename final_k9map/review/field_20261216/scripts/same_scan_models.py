"""Several models on the same recorded scans at the approach of the first-straight-end bend (read only, open loop, no driving sim): median
speed output per 1 m of s, for each recording. Same scans for every model, so a difference between columns is a difference of the models,
and a difference between recordings is a difference of what the LiDAR saw (wall position, own path and speed).
usage: same_scan_models.py REC=BAG:TRACK.npz[:T0:T1] ... -- NAME=MODEL.ts ...     env S0,S1 (1,9), CAP (8)"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import real_vs_sim_scan as X
Z, GB = X.Z, X.GB; k = sys.argv.index('--'); P = [(a.split('=', 1)[0], X.StandalonePolicy(a.split('=', 1)[1])) for a in sys.argv[k + 1:]]; S0, S1, CAP = [float(os.environ.get(n, v)) for n, v in (('S0', 1), ('S1', 9), ('CAP', 8))]
def run(p, x): p.reset(); return [p.predict(np.asarray(g, np.float32), 1. + .025 * j) for j, g in enumerate(x)][-1]
for a in sys.argv[1:k]:
    n, r = a.split('=', 1); q = r.split(':'); T0, T1 = (float(q[2]), float(q[3])) if len(q) == 4 else (-1e9, 1e9); d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), q[0])); A = np.load(q[1])['A']; st = d['scan_t'] - d['scan_t'][0]
    # passes at speed only: wheel > 5 m/s somewhere in the 1.5 s before
    m = (A[:, 6] < .045) & (A[:, 1] >= S0) & (A[:, 1] < S1) & (A[:, 0] >= T0) & (A[:, 0] <= T1); I = [i for i in np.flatnonzero(m) if A[(A[:, 0] > A[i, 0] - 1.5) & (A[:, 0] <= A[i, 0]), 10].max() > 5.]; O = []
    for i in I:
        j = int(np.argmin(abs(st - A[i, 0]))); f = [np.nan_to_num(GB.to_obs(d['amin'], d['inc'], np.where(d['scan'][g] < .02, np.nan, d['scan'][g])).astype(np.float64), nan=30., posinf=30.) for g in range(j - 3, j + 1)]
        O.append([A[i, 1], A[i, 10], A[i, 11]] + [min(v, CAP) if c else v for _, p in P for c, v in enumerate(run(p, f))])
    O = np.array(O); print('%s: frames %d' % (n, len(O))); print('    s      n  wheel  cmd | ' + ' '.join('%6s' % x for x, _ in P) + '  (model speed, m/s) | steer ' + ' '.join('%6s' % x for x, _ in P))
    for s in np.arange(S0, S1, 1.):
        b = O[(O[:, 0] >= s) & (O[:, 0] < s + 1)]
        if len(b) >= 4: print('   %2d-%-2d  %3d  %.2f  %.2f | %s                     |       %s' % (s, s + 1, len(b), *np.median(b[:, 1:3], 0), ' '.join('%6.2f' % np.median(b[:, 4 + 2 * g]) for g in range(len(P))), ' '.join('%+6.2f' % np.median(b[:, 3 + 2 * g]) for g in range(len(P)))))
