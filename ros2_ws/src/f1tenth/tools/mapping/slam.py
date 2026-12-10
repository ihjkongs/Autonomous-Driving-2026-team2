"""Offline 2D LiDAR SLAM for one closed course, from an extracted bag (.npz from extract_bag.py).

1. Front end: each scan is matched against a local submap of the last scans
   (likelihood field, correlative search coarse -> fine). Odometry supplies only the
   travelled distance: this car's VESC odom has no yaw (use_servo_cmd_to_calc_angular_velocity: false).
2. Loop closure: when the car is back at the start after ~one lap, the scan is matched
   against the start submap with a wide search; a pose graph (relative poses + closure)
   is solved with scipy least_squares to spread the drift over the lap.
3. Map: all beams of the corrected lap. Later laps are localized against that map
   to check it (score = mean likelihood with a tight field).

usage: python slam.py <in.npz> <out_prefix> --lap_len 55.5 [--t0 S]
writes <out_prefix>_poses.npy (t, x, y, yaw), <out_prefix>_hits.npz, <out_prefix>_check.npz
"""
import argparse
from collections import deque
import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix

RES = 0.05
BEAM_STEP = 2
R_MIN, R_MAX = 0.15, 12.0


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def transform(pts, pose):
    c, s = np.cos(pose[2]), np.sin(pose[2])
    return np.stack([c * pts[:, 0] - s * pts[:, 1] + pose[0], s * pts[:, 0] + c * pts[:, 1] + pose[1]], 1)


class Field:
    """Likelihood field over a window built from world points."""

    def __init__(self, pts_world, center, half=10.0, sigma=0.07):
        self.org = np.asarray(center) - half
        n = int(2 * half / RES)
        occ = np.zeros((n, n), bool)
        c = np.floor((pts_world - self.org) / RES).astype(int)
        ok = (c >= 0).all(1) & (c < n).all(1)
        occ[c[ok, 1], c[ok, 0]] = True
        d = distance_transform_edt(~occ) * RES
        self.f = np.exp(-0.5 * (d / sigma) ** 2).astype(np.float32)
        self.n = n

    def score(self, pts, poses):
        c, s = np.cos(poses[:, 2])[:, None], np.sin(poses[:, 2])[:, None]
        wx = c * pts[None, :, 0] - s * pts[None, :, 1] + poses[:, 0:1]
        wy = s * pts[None, :, 0] + c * pts[None, :, 1] + poses[:, 1:2]
        ix = np.floor((wx - self.org[0]) / RES).astype(np.int32)
        iy = np.floor((wy - self.org[1]) / RES).astype(np.int32)
        inside = (ix >= 0) & (ix < self.n) & (iy >= 0) & (iy < self.n)
        np.clip(ix, 0, self.n - 1, out=ix); np.clip(iy, 0, self.n - 1, out=iy)
        return (self.f[iy, ix] * inside).mean(1)

    def match(self, pts, guess, dxy, dth, sxy, sth, levels=3):
        best = np.asarray(guess, float)
        for _ in range(levels):
            xs = np.arange(-dxy, dxy + 1e-9, sxy); ths = np.arange(-dth, dth + 1e-9, sth)
            g = np.stack(np.meshgrid(xs, xs, ths, indexing='ij'), -1).reshape(-1, 3) + best
            sc = self.score(pts, g)
            j = int(np.argmax(sc)); best = g[j]
            dxy, dth, sxy, sth = sxy, sth, sxy / 3, sth / 3
        return best, float(sc[j])


def scan_points(r, ang, lidar_x):
    ok = np.isfinite(r) & (r > R_MIN) & (r < R_MAX)
    return np.stack([r[ok] * np.cos(ang[ok]) + lidar_x, r[ok] * np.sin(ang[ok])], 1)


def solve_loop(poses, close_idx, close_pose):
    """Pose graph: consecutive relative poses (as measured) + closure poses[close_idx] == close_pose."""
    N = close_idx + 1
    P = poses[:N].copy()
    rel = []
    for i in range(N - 1):
        c, s = np.cos(P[i, 2]), np.sin(P[i, 2])
        dx, dy = P[i + 1, 0] - P[i, 0], P[i + 1, 1] - P[i, 1]
        rel.append((c * dx + s * dy, -s * dx + c * dy, wrap(P[i + 1, 2] - P[i, 2])))
    rel = np.array(rel)
    W_CLOSE, W_ANCHOR, W_ROT = 50.0, 100.0, 3.0

    def res(v):
        X = v.reshape(N, 3)
        c, s = np.cos(X[:-1, 2]), np.sin(X[:-1, 2])
        dx, dy = X[1:, 0] - X[:-1, 0], X[1:, 1] - X[:-1, 1]
        r1 = np.stack([c * dx + s * dy - rel[:, 0], -s * dx + c * dy - rel[:, 1],
                       W_ROT * wrap(X[1:, 2] - X[:-1, 2] - rel[:, 2])], 1).ravel()
        r2 = W_CLOSE * np.array([X[-1, 0] - close_pose[0], X[-1, 1] - close_pose[1], wrap(X[-1, 2] - close_pose[2])])
        r3 = W_ANCHOR * (X[0] - P[0])
        return np.concatenate([r1, r2, r3])

    J = lil_matrix((3 * (N - 1) + 6, 3 * N), dtype=int)
    for i in range(N - 1):
        J[3 * i:3 * i + 3, 3 * i:3 * i + 6] = 1
    J[3 * (N - 1):3 * (N - 1) + 3, 3 * (N - 1):] = 1
    J[3 * (N - 1) + 3:, 0:3] = 1
    sol = least_squares(res, P.ravel(), jac_sparsity=J, method='trf', x_scale='jac', max_nfev=50)
    return sol.x.reshape(N, 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('npz'); ap.add_argument('out')
    ap.add_argument('--lap_len', type=float, default=55.5, help='approximate course length (m)')
    ap.add_argument('--t0', type=float, default=0.0)
    ap.add_argument('--every', type=int, default=2)
    ap.add_argument('--laps', type=float, default=3.2, help='laps to process (1 for the map, rest to check)')
    ap.add_argument('--lidar_x', type=float, default=0.13)
    a = ap.parse_args()

    d = np.load(a.npz)
    st, scans = d['scan_t'], d['scans']
    ang = float(d['amin']) + float(d['ainc']) * np.arange(scans.shape[1])
    od = d['odom']
    step = np.r_[0, np.hypot(np.diff(od[:, 1]), np.diff(od[:, 2]))] * np.sign(np.r_[od[0, 4], od[1:, 4]])
    dist = np.interp(st, od[:, 0], np.cumsum(step))
    t_rel = st - st[0]
    idx = np.where(t_rel >= a.t0)[0][::a.every]
    mv = idx[np.abs(dist[idx] - dist[idx[0]]) > 0.05]
    idx = idx[idx >= mv[0] - a.every]
    d0 = dist[idx[0]]
    idx = idx[dist[idx] - d0 <= a.laps * a.lap_len * 1.15]

    # ---- 1. front end ----
    recent = deque(maxlen=30)
    pose = np.zeros(3); prev_d = dist[idx[0]]; prev_dth = 0.0
    fe, fsc, PTS = [], [], []
    for k, i in enumerate(idx):
        pa = scan_points(scans[i], ang, a.lidar_x); PTS.append(pa)
        pts = pa[::BEAM_STEP]
        ds = dist[i] - prev_d; prev_d = dist[i]
        g = pose.copy(); g[2] += prev_dth; g[0] += ds * np.cos(g[2]); g[1] += ds * np.sin(g[2])
        if k == 0:
            new, sc = g, 1.0
        else:
            F = Field(np.concatenate(list(recent)), g[:2])
            new, sc = F.match(pts, g, 0.2, np.radians(8), 0.05, np.radians(2))
        prev_dth = 0.8 * wrap(new[2] - pose[2])
        pose = new; fe.append(pose.copy()); fsc.append(sc)
        recent.append(transform(pa[::2], pose))
    fe = np.array(fe); fsc = np.array(fsc)
    s = np.r_[0, np.cumsum(np.hypot(np.diff(fe[:, 0]), np.diff(fe[:, 1])))]
    print(f'front end: {len(fe)} scans, path {s[-1]:.1f} m, score median {np.median(fsc):.3f} p5 {np.percentile(fsc, 5):.3f}')

    # ---- 2. loop closure ----
    start = s < 4.0
    Fs = Field(np.concatenate([transform(PTS[j][::2], fe[j]) for j in np.where(start)[0]]), fe[0, :2], half=12.0)
    cand = np.where((s > 0.75 * a.lap_len) & (s < 1.3 * a.lap_len))[0]
    best = (-1, None, None)
    for j in cand[::2]:
        m, sc = Fs.match(PTS[j][::BEAM_STEP], fe[j], 1.2, np.radians(20), 0.2, np.radians(4))
        if sc > best[0]:
            best = (sc, j, m)
    sc_c, jc, mc = best
    # tie the closure to the start scan nearest to the matched pose
    print(f'closure at scan {jc} (path {s[jc]:.1f} m): score {sc_c:.3f}, drift {np.hypot(*(mc[:2]-fe[jc,:2])):.2f} m, {np.degrees(wrap(mc[2]-fe[jc,2])):.1f} deg')
    lap = solve_loop(fe, jc, mc)
    # map scans: the corrected lap (stop where it rejoins the start)
    lap_pts = np.concatenate([transform(PTS[j], lap[j]) for j in range(jc + 1)])

    # ---- 3. relocalize the remaining laps against the lap map ----
    xy0 = lap_pts.mean(0)
    half = np.abs(lap_pts - xy0).max() + 3.0
    Fm = Field(lap_pts, xy0, half=half, sigma=0.05)
    poses = list(lap)
    chk = []
    pose = lap[-1].copy(); prev_d = dist[idx[jc]]
    for k in range(jc + 1, len(idx)):
        i = idx[k]; ds = dist[i] - prev_d; prev_d = dist[i]
        dth = wrap(poses[-1][2] - poses[-2][2])
        g = pose.copy(); g[2] += 0.8 * dth; g[0] += ds * np.cos(g[2]); g[1] += ds * np.sin(g[2])
        pose, sc = Fm.match(PTS[k][::BEAM_STEP], g, 0.2, np.radians(8), 0.05, np.radians(2))
        poses.append(pose.copy()); chk.append(sc)
    chk = np.array(chk)
    lap_sc = Fm.score(np.concatenate([PTS[j][::4] for j in range(0, jc + 1, 10)]), lap[0:1])  # sanity only
    print(f'check laps: {len(chk)} scans, score median {np.median(chk):.3f} p5 {np.percentile(chk, 5):.3f} min {chk.min():.3f}')

    poses = np.array(poses)
    out_t = st[idx[:len(poses)]]
    np.save(a.out + '_poses.npy', np.column_stack([out_t, poses]))
    # occupancy votes from all processed scans at final poses
    allp = np.concatenate([transform(PTS[k], poses[k]) for k in range(len(poses))])
    org = allp.min(0) - 2.0
    n = np.ceil((allp.max(0) + 2.0 - org) / RES).astype(int)
    hits = np.zeros((n[1], n[0]), np.uint16)
    for k in range(len(poses)):
        c = np.unique(np.floor((transform(PTS[k], poses[k]) - org) / RES).astype(int), axis=0)
        hits[c[:, 1], c[:, 0]] += 1
    np.savez_compressed(a.out + '_hits.npz', hits=hits, origin=org, res=RES, n_scans=len(poses), lap_end=jc)
    np.savez_compressed(a.out + '_check.npz', front_scores=fsc, check_scores=chk, s=s, closure=[sc_c, jc])


if __name__ == '__main__':
    main()
