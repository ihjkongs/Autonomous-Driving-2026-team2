"""Two models on the same recorded real scans (open loop, no driving sim): steer and speed output by 1 m of s.
The poses are those of the recorded drive, so this shows what the second model would command at the places the first one drove through.
usage: two_model_real_scan.py MODEL_A.ts MODEL_B.ts TRACK.npz BAG S_LO S_HI [STRIDE]"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import real_vs_sim_scan as X
Z, GB = X.Z, X.GB; ta, tb, npz, b = sys.argv[1:5]; lo, hi = float(sys.argv[5]), float(sys.argv[6]); K = int(sys.argv[7]) if len(sys.argv) > 7 else 1
PA, PB = X.StandalonePolicy(ta), X.StandalonePolicy(tb); d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); A = np.load(npz)['A']; t = d['scan_t'] - d['scan_t'][0]
def run(P, x): P.reset(); return [P.predict(np.asarray(g, np.float32), 1. + .025 * k) for k, g in enumerate(x)][-1]
R = []
for ia in np.flatnonzero((A[:, 6] < .045) & (A[:, 10] > 1.) & (A[:, 1] >= lo) & (A[:, 1] < hi))[::K]:
    i = np.argmin(abs(t - A[ia, 0])); q = np.arange(i - 3, i + 1)
    if q[0] < 0: continue
    real = np.stack([np.nan_to_num(GB.to_obs(d['amin'], d['inc'], d['scan'][k]).astype(np.float64), nan=30., posinf=30.) for k in q]); R.append([A[ia, 1], *run(PA, real), *run(PB, real), A[ia, 11], A[ia, 12]])
R = np.array(R); print(b[12:40], 'frames', len(R), '| A', os.path.basename(ta), '| B', os.path.basename(tb)); print('   s   n | steer A / B (B-A) | speed A / B (B-A), p90 of B-A | recorded command, steer')
for a in np.arange(lo, hi, 1.):
    m = (R[:, 0] >= a) & (R[:, 0] < a + 1)
    if m.sum() > 3: print('  %3d %3d | %+.2f / %+.2f (%+.3f) | %.2f / %.2f (%+.2f), %+.2f | %.2f %+.2f' % (a, m.sum(), np.median(R[m, 1]), np.median(R[m, 3]), np.median(R[m, 3] - R[m, 1]), np.median(R[m, 2]), np.median(R[m, 4]), np.median(R[m, 4] - R[m, 2]), np.percentile(R[m, 4] - R[m, 2], 90), np.median(R[m, 5]), np.median(R[m, 6])))
print('  all: speed B-A median %+.2f, p10 %+.2f, p90 %+.2f; steer B-A median %+.3f, |diff| p90 %.3f' % (np.median(R[:, 4] - R[:, 2]), *np.percentile(R[:, 4] - R[:, 2], [10, 90]), np.median(R[:, 3] - R[:, 1]), np.percentile(abs(R[:, 3] - R[:, 1]), 90)))
