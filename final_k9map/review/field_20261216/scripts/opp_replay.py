"""Models on the recorded real scans that contain another car (open loop, no driving sim): what speed and steer each model commands when an
object that is not on the map is ahead, by its distance and bearing. Frames and labels come from follow_stats.py (OUT=LABELS.npz).
The poses are those of the recorded drive, so this compares reactions to the same real scans; it does not show how a drive would continue.
Speeds are the model outputs cut at CAP (the recorded drive's limit); the recorded command is after the node's acceleration limit.
usage: opp_replay.py LABELS.npz BAG CAP NAME=MODEL.ts [NAME=MODEL.ts ...]   (env T0,T1: also print these seconds frame by frame)"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import real_vs_sim_scan as X
Z, GB = X.Z, X.GB; lab, b, cap = sys.argv[1], sys.argv[2], float(sys.argv[3]); M = [a.split('=', 1) for a in sys.argv[4:]]
L = np.load(lab); R = L['R']; R = R[R[:, 3] > 0]; idx = L['idx']; assert len(R) == len(idx)
d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); P = [(n, X.StandalonePolicy(f)) for n, f in M]
def run(p, x): p.reset(); return [p.predict(np.asarray(g, np.float32), 1. + .025 * k) for k, g in enumerate(x)][-1]
keep = np.flatnonzero((abs(R[:, 5]) < 35) & (R[:, 4] < 3.) & (R[:, 2] > 1.) & (R[:, 6] > .12) & (R[:, 6] < .7)); O = []
for j in keep:
    i = int(idx[j]); q = np.arange(i - 3, i + 1)
    if q[0] < 0: continue
    real = np.stack([np.nan_to_num(GB.to_obs(d['amin'], d['inc'], np.where(d['scan'][k] < .02, np.nan, d['scan'][k])).astype(np.float64), nan=30., posinf=30.) for k in q])
    O.append([j] + [v for _, p in P for v in run(p, real)])
O = np.array(O); J = O[:, 0].astype(int); r, be, v, cmd = R[J, 4], abs(R[J, 5]), R[J, 2], R[J, 8]; sg = np.sign(R[J, 5])
print(b[12:], '| frames with an off-map object 0.12-0.7 m wide within 3 m and +-35 deg while moving: %d | speeds cut at %.1f' % (len(O), cap))
print('  bearing  distance  frames  own wheel | recorded command | ' + ' | '.join('%s speed p50 (<=2.0 in), steer away' % n for n, _ in M))
for b0, b1 in ((0, 10), (10, 20), (20, 35)):
    for r0, r1 in ((.4, 1.), (1., 1.5), (1.5, 2.2), (2.2, 3.)):
        m = (be >= b0) & (be < b1) & (r >= r0) & (r < r1)
        if m.sum() < 8: continue
        s = '  %2d-%2d deg %.1f-%.1f m  %4d   %.2f  |  %.2f  | ' % (b0, b1, r0, r1, m.sum(), np.median(v[m]), np.median(cmd[m]))
        for k in range(len(M)):
            sp = np.minimum(O[m, 2 + 2 * k], cap); st = O[m, 1 + 2 * k]      # steer away from the object: positive when turning to the other side
            s += '%.2f (%3.0f%%), %+.3f | ' % (np.median(sp), 100 * (sp <= 2.).mean(), np.median(-sg[m] * st))
        print(s)
if os.environ.get('T0'):
    t0, t1 = float(os.environ['T0']), float(os.environ['T1']); print('  frame by frame %.1f-%.1f s: t, distance, bearing, own wheel, recorded command | per model speed, steer' % (t0, t1))
    for a in np.flatnonzero((R[J, 0] >= t0) & (R[J, 0] <= t1)):
        print('   %6.2f %.2f %+5.1f %.2f %.2f | ' % (R[J[a], 0], r[a], R[J[a], 5], v[a], cmd[a]) + ' | '.join('%.2f %+.2f' % (min(O[a, 2 + 2 * k], cap), O[a, 1 + 2 * k]) for k in range(len(M))))
