"""Same place, two LiDARs (no driving sim): at each map-matched pose of a field bag, ray-cast the sim scan on the final map and run the policy on
(a) the recorded scan, (b) the ray-cast scan, (c) mixes; compare speed/steer output and the scans themselves.
usage: real_vs_sim_scan.py MODEL.ts TRACK.npz BAG [STRIDE]   (TRACK.npz from lap_profile.py OUT=)"""
import sys, os, math, numpy as np, torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); torch.set_num_threads(2)
import localize as Z
from scipy.ndimage import distance_transform_edt as edt
sys.path.insert(0, Z.R + '/../src/f1tenth_ros/f1tenth_stack'); from f1tenth_stack.standalone_policy import StandalonePolicy
import guard_bag_replay as GB
occ = np.asarray(Z.im) <= 128; DT = edt(~occ) * Z.RES; H, W = occ.shape; ANG = np.linspace(-2.35, 2.35, 1080)
def cast(p, rmax=30.):
    c, s = np.cos(p[2] + ANG), np.sin(p[2] + ANG); r = np.zeros(1080); live = np.ones(1080, bool)
    for _ in range(400):
        i = np.floor((p[1] + r * s - Z.OY) / Z.RES).astype(int); j = np.floor((p[0] + r * c - Z.OX) / Z.RES).astype(int); ok = (i >= 0) & (i < H) & (j >= 0) & (j < W)
        d = np.where(ok, DT[np.clip(i, 0, H - 1), np.clip(j, 0, W - 1)], 0.); r[~ok] = rmax; live &= ok & (d > 1e-4) & (r < rmax); r[live] += d[live]   # exactly the gym: step by the distance transform until it is 0
        if not live.any(): break
    return np.minimum(r, rmax)
if __name__ == '__main__':
    ts, npz, b = sys.argv[1:4]; K = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    P = StandalonePolicy(ts); print('policy frames', P.frames, 'recurrent', P.recurrent, {k: P.metadata[k] for k in ('max_steer', 'min_speed', 'max_speed')})
    d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); A = np.load(npz)['A']; t = d['scan_t'] - d['scan_t'][0]; rows = []; SC = []; n4 = P.frames
    Y = np.c_[A[:, 3:5], np.unwrap(A[:, 5])]; good = A[:, 6] < .035
    def pose(i, q):     # local quadratic fit of the map-matched poses over +-0.2 s (the policy reads speed from frame differences)
        m = good & (abs(A[:, 0] - A[i, 0]) < .2); x = A[m, 0] - A[i, 0]
        if m.sum() < 6: return None
        c = [np.polyfit(x, np.where(abs(v - np.median(v)) < 2.5, v, np.median(v)), 2) for v in Y[m].T]; e = np.hypot(*(np.polyval(c[k], x) - Y[m, k] for k in (0, 1)))
        return None if np.percentile(e, 90) > .05 else np.stack([np.polyval(k, q - A[i, 0]) for k in c], 1)
    def run(x):
        P.reset(); return [P.predict(np.asarray(f, np.float32), 1. + .025 * k) for k, f in enumerate(x)][-1]
    for ia in np.flatnonzero(good & (A[:, 10] > 1.))[::K]:
        a = A[ia]; i = np.argmin(abs(t - a[0])); q = np.arange(i - n4 + 1, i + 1); po = pose(ia, t[q]) if q[0] >= 0 else None
        if po is None: continue
        real = np.stack([np.nan_to_num(GB.to_obs(d['amin'], d['inc'], d['scan'][k]).astype(np.float64), nan=30., posinf=30.) for k in q]); sim = np.stack([cast(x) for x in po])
        simd = np.where(sim > 9.5, 30., sim); mix = np.where(real > 29., real, sim); rows.append([a[0], a[1], *run(real), *run(sim), *run(simd), *run(mix), np.interp(a[0] + d['scan_t'][0], d['drive_t'], d['drive'][:, 0])]); SC.append((real[-1], sim[-1]))
    R = np.array(rows); real, sim = [np.array([x[k] for x in SC]) for k in (0, 1)]
    print(b[:34], 'frames', len(R)); n = ('real scan', 'sim scan', 'sim, no return > 9.5 m', 'sim + real no-returns')
    for k in range(4): v = R[:, 3 + 2 * k]; print('  %-24s speed p50 %.2f p95 %.2f max %.2f  >6.0 %4.1f%% | minus real-scan output: speed %+.2f, |steer diff| p50 %.3f' % (n[k], *np.percentile(v, [50, 95, 100]), 100 * (v > 6).mean(), np.median(v - R[:, 3]), np.median(abs(R[:, 2 + 2 * k] - R[:, 2]))))
    print('  scans: no-return(>29 m) share real %.1f%% sim %.1f%% | sim range >9.5 m share %.1f%%' % (100 * (real > 29).mean(), 100 * (sim > 29).mean(), 100 * (sim > 9.5).mean()))
    for lo, hi in ((0, 1), (1, 2), (2, 4), (4, 7), (7, 12)):
        m = (sim >= lo) & (sim < hi); h = m & (real < 29); e = (real - sim)[h]; print('   sim range %2d-%2d m: no-return %.1f%%, real-sim p10/p50/p90 %+.3f/%+.3f/%+.3f m, real shorter by >0.3 m %.1f%%, longer by >0.3 m %.1f%%' % (lo, hi, 100 * (real[m] > 29).mean(), *np.percentile(e, [10, 50, 90]), 100 * (e < -.3).mean(), 100 * (e > .3).mean()))
    print('  by s: real-scan speed / sim-scan speed (median)'); print('   ', '  '.join('%d:%.1f/%.1f' % (q, np.median(R[m, 3]), np.median(R[m, 5])) for q in range(0, 51, 3) for m in [(R[:, 1] >= q) & (R[:, 1] < q + 3)] if m.sum() > 3))
    if os.environ.get('OUT'): np.savez_compressed(os.environ['OUT'], R=R, real=real.astype(np.float32), sim=sim.astype(np.float32), A=A)
