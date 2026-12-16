"""Rough lap-time difference of a new model against the model that drove, from recorded real scans (open loop, no driving sim): at every place both models get the same recorded
scans, and the recorded wheel speed is scaled by the ratio of their speed outputs. The new model would reach other places and speeds itself, so this is an estimate, not a lap time.
usage: replay_lap.py DRIVEN.ts TRACK.npz BAG NAME=TS ... (TRACK from lap_profile.py with OUT=)"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import real_vs_sim_scan as X
Z, GB = X.Z, X.GB; ta, npz, b = sys.argv[1:4]; M = dict(x.split('=', 1) for x in sys.argv[4:]); d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); A = np.load(npz)['A']; t = d['scan_t'] - d['scan_t'][0]; P = {'driven': X.StandalonePolicy(ta), **{n: X.StandalonePolicy(f) for n, f in M.items()}}
def run(p, x): p.reset(); return [p.predict(np.asarray(g, np.float32), 1. + .025 * k) for k, g in enumerate(x)][-1]
t0 = A[A[:, 10] > 1., 0][0] + 5; R = []
for ia in np.flatnonzero((A[:, 6] < .045) & (A[:, 10] > 1.) & (A[:, 0] > t0))[::2]:
    i = np.argmin(abs(t - A[ia, 0])); q = np.arange(i - 3, i + 1); x = np.stack([np.nan_to_num(GB.to_obs(d['amin'], d['inc'], d['scan'][k]).astype(np.float64), nan=30., posinf=30.) for k in q]); R.append([A[ia, 1], A[ia, 10], *[min(8., run(p, x)[1]) for p in P.values()]])
R = np.array(R); E = np.arange(0, 51, 1.); Zn = {'s0-13 (first bend)': (0, 13), 's13-20': (13, 20), 's20-31 (S, top)': (20, 31), 's31-45 (hairpins)': (31, 45), 's45-51': (45, 51)}; print(b[12:20], 'frames', len(R), '| seconds against the driven model (negative = faster); ratio of outputs smoothed over 3 m')
for j, n in enumerate(list(P)[1:]):
    dt = np.full(len(E) - 1, np.nan)
    for i in range(len(E) - 1):
        m = abs((R[:, 0] - E[i] - .5 + 25.45) % 50.9 - 25.45) < 1.5; w = (R[:, 0] >= E[i]) & (R[:, 0] < E[i] + 1) if ((R[:, 0] >= E[i]) & (R[:, 0] < E[i] + 1)).sum() > 2 else m
        if m.sum() > 4: r = np.median(R[m, 3 + j] / R[m, 2]); dt[i] = (1 / r - 1) * np.mean(1 / R[w, 1])
    print('  %-8s total %+.2f (bins without data %d) | ' % (n, np.nansum(dt), np.isnan(dt).sum()) + ' '.join('%s %+.2f' % (z, np.nansum(dt[a:c])) for z, (a, c) in Zn.items()))
