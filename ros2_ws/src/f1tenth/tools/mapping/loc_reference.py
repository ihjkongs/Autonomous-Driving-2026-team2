"""Offline reference trajectory for a bag, to measure the on-line localizer (loc_filter.py) against.

Batch smoothing over the whole run (uses past and future scans, which the on-line filter cannot):
  - one pose per scan; scan-to-map match per scan (search around the current estimate, then Gauss-Newton),
    weighted by the match's information matrix (a corridor pins the lateral position and heading, not the
    position along it)
  - odometry between consecutive scans: wheel speed x an unknown scale (one per second, prior 1 +- 0.15,
    smooth in time) and a loose yaw-rate prior from the steering command
  - robust (Cauchy, iteratively reweighted) on the matches only, so wrong matches are outvoted by odometry
    and the neighbouring scans
  - 3 rounds: match around the current solution, solve, repeat
Not ground truth: along a featureless corridor the position along it is interpolated with the wheel speed
between the corners that pin it. The script prints how well every scan fits the map at the reference pose.

  python loc_reference.py <MAP_DIR/NAME> <bag.npz> <bag_dir> <out_prefix> --init <filt.npy> [--t1 S]
Writes <out>_ref.npy: t_end, x, y, yaw, inlier, scale
"""
import argparse, os, sys, time
import numpy as np
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from loc_filter import RobustLocalizer, load_inputs, add_common_args, wrap


def smooth_yaw_rate(t, yaw, k=4):
    u = np.unwrap(yaw)
    w = np.gradient(u, t)
    return np.convolve(w, np.ones(2 * k + 1) / (2 * k + 1), 'same')


def match_all(L, scans, idx, t, v, pose0, dxy, dth):
    w = smooth_yaw_rate(t, pose0[:, 2])
    Z, W, inl = np.zeros((len(idx), 3)), np.zeros((len(idx), 3, 3)), np.zeros(len(idx))
    for j, i in enumerate(idx):
        pts = L.points(scans[i], v[j], w[j])
        g = L.M.search(pts, pose0[j], dxy, dth, max(dxy / 3, 0.03), max(dth / 3, np.radians(1)), levels=2)
        p, rms, f, info, n = L.M.refine(pts, g, iters=10)
        Z[j], inl[j] = p, f
        if f < 0.5:
            continue  # no usable match: odometry carries this scan
        R = L.sigma_d ** 2 * max(n / L.n_eff, 1.0) * np.linalg.inv(info + np.eye(3))
        W[j] = np.linalg.cholesky(np.linalg.inv(R)).T  # whitening: |W (pose - z)| ~ N(0, 1)
    return Z, W, inl


def solve(t, v, w_prior, Z, W, x0, seg, irls=3, c=3.0):
    n = len(t); ns = int(seg.max()) + 1
    dt = np.diff(t)
    sd_al = 0.03 * v[:-1] * dt + 0.005
    sd_la = 0.05 * v[:-1] * dt + 0.005
    sd_th = (0.3 + 0.3 * np.abs(w_prior[:-1])) * dt + 0.003
    has = np.any(W != 0, axis=(1, 2))
    mi = np.where(has)[0]

    def fun(x):
        P = x[:3 * n].reshape(n, 3); s = x[3 * n:]
        c, sn = np.cos(P[:-1, 2]), np.sin(P[:-1, 2])
        dx, dy = P[1:, 0] - P[:-1, 0], P[1:, 1] - P[:-1, 1]
        al = c * dx + sn * dy; la = -sn * dx + c * dy
        r_od = np.concatenate([(al - s[seg[:-1]] * v[:-1] * dt) / sd_al, la / sd_la,
                               wrap(P[1:, 2] - P[:-1, 2] - w_prior[:-1] * dt) / sd_th])
        e = P[mi] - Z[mi]; e[:, 2] = wrap(e[:, 2])
        r_m = (np.einsum('kij,kj->ki', W[mi], e) * wm[:, None]).ravel()
        r_s = np.concatenate([(s - 1.0) / 0.15, np.diff(s) / 0.05])
        return np.concatenate([r_od, r_m, r_s])

    m = 3 * (n - 1) + 3 * len(mi) + ns + ns - 1
    J = lil_matrix((m, 3 * n + ns), dtype=np.int8)
    r = 0
    for comp in range(3):
        for k in range(n - 1):
            J[r, 3 * k:3 * k + 6] = 1
            if comp == 0: J[r, 3 * n + seg[k]] = 1
            r += 1
    for k in mi:
        for _ in range(3):
            J[r, 3 * k:3 * k + 3] = 1; r += 1
    for k in range(ns):
        J[r, 3 * n + k] = 1; r += 1
    for k in range(ns - 1):
        J[r, 3 * n + k:3 * n + k + 2] = 1; r += 1
    # robust only on the matches (IRLS, Cauchy weights): a wrong match is outvoted, but odometry is never
    # thrown away (a robust loss on it would let the estimate keep a jump of the starting guess)
    x = np.array(x0, float); wm = np.ones(len(mi)); Js = J.tocsr()
    for it in range(irls):
        sol = least_squares(fun, x, jac_sparsity=Js, method='trf', x_scale='jac', max_nfev=100, verbose=0)
        x = sol.x
        P = x[:3 * n].reshape(n, 3); e = P[mi] - Z[mi]; e[:, 2] = wrap(e[:, 2])
        r = np.linalg.norm(np.einsum('kij,kj->ki', W[mi], e), axis=1)
        wm = np.sqrt(1.0 / (1.0 + (r / c) ** 2))
        print(f'    irls {it}: status {sol.status} nfev {sol.nfev} cost {sol.cost:.0f}, matches down-weighted (<0.5): {np.mean(wm < 0.5):.3f}', flush=True)
    return x


def main():
    ap = argparse.ArgumentParser()
    add_common_args(ap)
    ap.add_argument('--init', required=True, help='loc_filter output (_filt.npy) as the starting guess')
    ap.add_argument('--rounds', type=int, default=3)
    a = ap.parse_args()
    t_start = time.time()
    D = load_inputs(a)
    st, scans, idx, v_all, steer_at = D['st'], D['scans'], D['idx'], D['v'], D['steer_at']
    L = RobustLocalizer(D['walls'], D['amin'], D['ainc'], scans.shape[1], free=D['free'])
    f = np.load(a.init)
    t = st[idx] + L.T
    k = np.clip(np.searchsorted(f[:, 0], t - 1e-4), 0, len(f) - 1)
    keep = np.abs(f[k, 0] - t) < 1e-3
    idx, t, k = idx[keep], t[keep], k[keep]
    v = v_all[idx]
    w_prior = np.array([L.yaw_rate_prior(v[j], steer_at(st[i])) for j, i in enumerate(idx)])
    pose = f[k, 1:4].copy()
    seg = ((t - t[0]) // 1.0).astype(int)
    scale = np.ones(int(seg.max()) + 1)
    for rnd, (dxy, dth) in enumerate([(0.6, np.radians(15)), (0.25, np.radians(6)), (0.1, np.radians(3))][:a.rounds]):
        Z, W, inl = match_all(L, scans, idx, t, v, pose, dxy, dth)
        x = solve(t, v, w_prior, Z, W, np.concatenate([pose.ravel(), scale]), seg)
        pose = x[:3 * len(t)].reshape(-1, 3); pose[:, 2] = wrap(pose[:, 2]); scale = x[3 * len(t):]
        print(f'round {rnd}: match inlier median {np.median(inl):.3f}, used {np.mean(inl >= 0.5):.3f}  ({time.time() - t_start:.0f}s)', flush=True)
    # fit of every scan at the reference pose
    w = smooth_yaw_rate(t, pose[:, 2])
    fit = np.array([L.M.inlier_frac(L.points(scans[i], v[j], w[j]), pose[j]) for j, i in enumerate(idx)])
    np.save(a.out + '_ref.npy', np.column_stack([t, pose, fit, scale[seg]]))
    print(f'{len(t)} scans; scan fit at reference pose: median {np.median(fit):.3f}, 5% {np.percentile(fit, 5):.3f}, '
          f'<0.6: {100 * np.mean(fit < 0.6):.1f}%; speed scale median {np.median(scale):.3f} '
          f'(5-95% {np.percentile(scale, 5):.3f}-{np.percentile(scale, 95):.3f})  ({time.time() - t_start:.0f}s)')


if __name__ == '__main__':
    main()
