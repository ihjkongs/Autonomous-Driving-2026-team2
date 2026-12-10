"""Localize a bag's scans on an existing map (offline): global search for the first pose,
then scan-to-map tracking with ERPM speed (/ 2950) as the motion prior.

usage: localize.py <MAP_DIR/NAME> <bag.npz> <bag_dir> <out_prefix> [--t0 S] [--t1 S]
writes <out_prefix>_poses.npy (t, x, y, yaw), <out_prefix>_scores.npy (match score per scan) and prints match quality.
"""
import argparse, os, sys
import numpy as np
import cv2, yaml
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bagdec
from slam import Field, scan_points, wrap

ERPM_PER_MPS = 2950.0


def map_wall_points(map_dir, name):
    m = yaml.safe_load(open(os.path.join(map_dir, name, f'{name}_map.yaml')))
    img = cv2.imread(os.path.join(map_dir, name, m['image']), cv2.IMREAD_GRAYSCALE)[::-1]
    free = img > 128
    edge = free & ~cv2.erode(free.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)  # free cells on the boundary
    border = cv2.dilate(edge.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & ~free  # wall cells touching free
    iy, ix = np.where(border)
    res, org = float(m['resolution']), np.array(m['origin'][:2])
    return np.stack([org[0] + (ix + 0.5) * res, org[1] + (iy + 0.5) * res], 1), free, res, org


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('map'); ap.add_argument('npz'); ap.add_argument('bag'); ap.add_argument('out')
    ap.add_argument('--t0', type=float, default=0.0); ap.add_argument('--t1', type=float, default=1e9)
    ap.add_argument('--every', type=int, default=1)
    ap.add_argument('--lidar_x', type=float, default=0.13)
    ap.add_argument('--hits', default=None, help='SLAM prefix: match against its raw wall hits instead of the cleaned map')
    ap.add_argument('--min_hits', type=int, default=8)
    a = ap.parse_args()
    map_dir, name = os.path.split(os.path.normpath(a.map))
    walls, free, res, org = map_wall_points(map_dir, name)
    if a.hits:
        h = np.load(a.hits + '_hits.npz')
        iy, ix = np.where(h['hits'] >= a.min_hits)
        walls = np.stack([h['origin'][0] + (ix + 0.5) * float(h['res']), h['origin'][1] + (iy + 0.5) * float(h['res'])], 1)
    c0 = walls.mean(0); half = np.abs(walls - c0).max() + 2.0
    F = Field(walls, c0, half=half, sigma=0.06)

    d = np.load(a.npz); st, scans = d['scan_t'], d['scans']
    ang = float(d['amin']) + float(d['ainc']) * np.arange(scans.shape[1])
    core = np.array([(m['stamp'], m['speed']) for _, m in bagdec.read(a.bag, '/sensors/core')])
    v_of = lambda tt: np.interp(tt, core[:, 0], core[:, 1]) / ERPM_PER_MPS
    t_rel = st - st[0]
    idx = np.where((t_rel >= a.t0) & (t_rel <= a.t1))[0][::a.every]
    idx = idx[v_of(st[idx]) > 0.3]
    if not len(idx):
        raise SystemExit('car never moves in this window')

    # global search for the first pose: every free cell (0.2 m grid) x 72 headings
    p0 = scan_points(scans[idx[0]], ang, a.lidar_x)[::6]
    fy, fx = np.where(free[::4, ::4])
    cand_xy = np.stack([org[0] + (fx * 4 + 2) * res, org[1] + (fy * 4 + 2) * res], 1)
    ths = np.radians(np.arange(0, 360, 5))
    best = (-1, None)
    for th in ths:
        g = np.column_stack([cand_xy, np.full(len(cand_xy), th)])
        sc = F.score(p0, g)
        j = int(np.argmax(sc))
        if sc[j] > best[0]:
            best = (sc[j], g[j])
    pose, sc = F.match(scan_points(scans[idx[0]], ang, a.lidar_x)[::2], best[1], 0.3, np.radians(6), 0.1, np.radians(2))
    print(f'initial pose ({pose[0]:.2f}, {pose[1]:.2f}, {np.degrees(pose[2]):.0f} deg), score {sc:.3f}')

    poses, scores = [(st[idx[0]], *pose)], [sc]
    prev_t, dth = st[idx[0]], 0.0
    for i in idx[1:]:
        dt = st[i] - prev_t; prev_t = st[i]
        ds = v_of(st[i]) * dt
        g = pose.copy(); g[2] += dth; g[0] += ds * np.cos(g[2]); g[1] += ds * np.sin(g[2])
        new, sc = F.match(scan_points(scans[i], ang, a.lidar_x)[::2], g, 0.25, np.radians(10), 0.05, np.radians(2.5))
        if sc < 0.35:  # lost: wider search
            new, sc = F.match(scan_points(scans[i], ang, a.lidar_x)[::2], g, 0.8, np.radians(25), 0.2, np.radians(5))
        dth = 0.8 * wrap(new[2] - pose[2]); pose = new
        poses.append((st[i], *pose)); scores.append(sc)
    scores = np.array(scores)
    np.save(a.out + '_poses.npy', np.array(poses))
    np.save(a.out + '_scores.npy', scores)
    print(f'{len(poses)} scans: score median {np.median(scores):.3f}, p5 {np.percentile(scores, 5):.3f}, '
          f'below 0.5: {100 * (scores < 0.5).mean():.1f}%')


if __name__ == '__main__':
    main()
