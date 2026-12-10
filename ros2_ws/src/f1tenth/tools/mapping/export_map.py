"""Turn SLAM output into a simulator / map_server map + centerline.

- walls: cells hit by at least --min_hits scans, closed by a small morphological closing
- track: flood fill from the driven path inside the walls (everything else becomes wall)
- centerline: the driven lap, pushed to the middle between the two walls (normal ray casts),
  smoothed, in the driving direction; widths to each wall are written too.

usage: python export_map.py <slam_prefix> <maps_dir> <NAME> [--min_hits 8]
writes <maps_dir>/<NAME>/<NAME>_map.png, _map.pgm, _map.yaml, _centerline.csv
The png/pgm + yaml pair follows the ROS map_server convention (top row = max y, origin = lower-left).
"""
import argparse, os
import numpy as np
import cv2
from scipy.ndimage import distance_transform_edt, binary_closing, binary_fill_holes, label


def resample(xy, ds):
    seg = np.hypot(*np.diff(xy, axis=0).T)
    s = np.r_[0, np.cumsum(seg)]
    t = np.arange(0, s[-1], ds)
    return np.stack([np.interp(t, s, xy[:, 0]), np.interp(t, s, xy[:, 1])], 1)


def smooth_closed(xy, win):
    k = np.ones(win) / win
    ext = np.concatenate([xy[-win:], xy, xy[:win]])
    return np.stack([np.convolve(ext[:, i], k, 'same')[win:-win] for i in range(2)], 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('prefix'); ap.add_argument('maps_dir'); ap.add_argument('name')
    ap.add_argument('--min_hits', type=int, default=8)
    ap.add_argument('--close', type=int, default=5, help='closing radius in cells for wall gaps')
    ap.add_argument('--ridge', type=float, default=0.8, help='max centerline shift search (m)')
    a = ap.parse_args()

    h = np.load(a.prefix + '_hits.npz')
    hits, org, res, lap_end = h['hits'], h['origin'], float(h['res']), int(h['lap_end'])
    P = np.load(a.prefix + '_poses.npy')[:, 1:]
    walls = hits >= a.min_hits
    st = np.ones((2 * a.close + 1, 2 * a.close + 1), bool)
    walls = binary_closing(walls, structure=st, iterations=1) | walls

    # flood fill the free space that contains the driven path
    free = ~walls
    lab, _ = label(free)
    lap = P[:lap_end + 1]
    c = np.floor((lap[:, :2] - org) / res).astype(int)
    ids, cnt = np.unique(lab[c[:, 1], c[:, 0]], return_counts=True)
    keep = ids[ids > 0][np.argmax(cnt[ids > 0])]
    track = lab == keep
    on = (lab[c[:, 1], c[:, 0]] == keep).mean()
    touches_border = track[0].any() or track[-1].any() or track[:, 0].any() or track[:, -1].any()
    print(f'track cells {track.sum()} ({track.sum() * res * res:.1f} m^2), path inside {100 * on:.1f}%, leaks to border: {touches_border}')
    if touches_border:
        raise SystemExit('free space leaks outside the course: raise --close or --min_hits')
    # fill tiny unreachable holes inside the corridor (single noisy hits)
    track = binary_fill_holes(track) & ~(walls & (hits >= 3 * a.min_hits))

    # centerline: the driven lap trimmed where it rejoins its start, then each point moved to the
    # EDT ridge (farthest from both walls) within a short normal search, then smoothed
    edt = distance_transform_edt(track) * res
    s_lap = np.r_[0, np.cumsum(np.hypot(*np.diff(lap[:, :2], axis=0).T))]
    far = np.where(s_lap > 0.6 * s_lap[-1])[0]
    j_end = far[np.argmin(np.hypot(*(lap[far, :2] - lap[0, :2]).T))]
    print(f'lap trimmed at path {s_lap[j_end]:.1f} m of {s_lap[-1]:.1f} m (gap {np.hypot(*(lap[j_end, :2] - lap[0, :2])):.2f} m)')
    xy = smooth_closed(resample(lap[:j_end + 1, :2], 0.1), 15)

    def edt_at(q):
        ij = np.floor((q - org) / res).astype(int)
        ij[:, 0] = np.clip(ij[:, 0], 0, track.shape[1] - 1); ij[:, 1] = np.clip(ij[:, 1], 0, track.shape[0] - 1)
        return edt[ij[:, 1], ij[:, 0]]

    offs = np.arange(-a.ridge, a.ridge + 1e-9, res / 2)
    for it in range(3):
        tan = np.gradient(xy, axis=0); tan /= np.linalg.norm(tan, axis=1, keepdims=True)
        left = np.stack([-tan[:, 1], tan[:, 0]], 1)
        for i in range(len(xy)):
            q = xy[i][None] + offs[:, None] * left[i][None]
            e = edt_at(q)
            # stay on the connected stretch of corridor around the current point
            k0 = len(offs) // 2
            ok = e > 0
            lo = k0
            while lo > 0 and ok[lo - 1]: lo -= 1
            hi = k0
            while hi < len(offs) - 1 and ok[hi + 1]: hi += 1
            k = lo + int(np.argmax(e[lo:hi + 1]))
            xy[i] = q[k]
        xy = smooth_closed(resample(np.vstack([xy, xy[:1]]), 0.1), 11)

    def cast(p, nrm):
        d = np.arange(0.0, 3.0, res / 2)
        q = p[None] + d[:, None] * nrm[None]
        inside = edt_at(q) > 0
        out = np.where(~inside)[0]
        return d[out[0]] if len(out) else d[-1]

    # keep only free cells that see their nearest centerline point without crossing a wall:
    # this drops the course interior and strips behind the inner barrier reached through gaps
    mask = np.ones_like(track)
    cc = np.floor((xy - org) / res).astype(int); mask[cc[:, 1], cc[:, 0]] = False
    _, (ni, nj) = distance_transform_edt(mask, return_indices=True)
    fy, fx = np.where(track)
    ty, tx = ni[fy, fx], nj[fy, fx]
    wall = walls | ~track
    visible = np.ones(len(fy), bool)
    n_s = int(np.ceil(np.hypot(ty - fy, tx - fx).max() * 3)) + 1
    for u in np.linspace(0, 1, n_s):
        sy = np.rint(fy + u * (ty - fy)).astype(int); sx = np.rint(fx + u * (tx - fx)).astype(int)
        visible &= ~wall[sy, sx]
    removed = (~visible).sum()
    track[fy[~visible], fx[~visible]] = False
    lab2, _ = label(track)  # keep only the corridor component
    track = lab2 == np.bincount(lab2[cc[:, 1], cc[:, 0]]).argmax()
    print(f'removed {removed * res * res:.1f} m^2 of free space hidden from the centerline')
    edt = distance_transform_edt(track) * res

    tan = np.gradient(xy, axis=0); tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    left = np.stack([-tan[:, 1], tan[:, 0]], 1)
    wl = np.array([cast(p, n) for p, n in zip(xy, left)])
    wr = np.array([cast(p, -n) for p, n in zip(xy, left)])
    L = np.hypot(*np.diff(np.vstack([xy, xy[:1]]), axis=0).T).sum()
    print(f'centerline {len(xy)} pts, length {L:.1f} m, width median {np.median(wl + wr):.2f} m (min {np.min(wl + wr):.2f})')

    # crop around the track, write files
    ys, xs = np.where(track)
    pad = 20
    y0, y1 = max(ys.min() - pad, 0), min(ys.max() + pad, track.shape[0])
    x0, x1 = max(xs.min() - pad, 0), min(xs.max() + pad, track.shape[1])
    img = np.where(track[y0:y1, x0:x1], 255, 0).astype(np.uint8)[::-1]
    origin = (org[0] + x0 * res, org[1] + y0 * res)
    out = os.path.join(a.maps_dir, a.name); os.makedirs(out, exist_ok=True)
    cv2.imwrite(os.path.join(out, f'{a.name}_map.png'), img)
    cv2.imwrite(os.path.join(out, f'{a.name}_map.pgm'), img)
    with open(os.path.join(out, f'{a.name}_map.yaml'), 'w') as f:
        f.write(f'image: {a.name}_map.png\nresolution: {res:.6f}\norigin: [{origin[0]:.4f}, {origin[1]:.4f}, 0.000000]\n'
                f'negate: 0\noccupied_thresh: 0.45\nfree_thresh: 0.196\nwidth: {np.median(wl + wr):.2f}\n')
    with open(os.path.join(out, f'{a.name}_centerline.csv'), 'w') as f:
        f.write('# x_m, y_m, w_tr_right_m, w_tr_left_m\n')
        for (x, y), r, l in zip(xy, wr, wl):
            f.write(f'{x:.4f}, {y:.4f}, {r:.3f}, {l:.3f}\n')
    print('wrote', out, img.shape, 'origin', np.round(origin, 3))


if __name__ == '__main__':
    main()
