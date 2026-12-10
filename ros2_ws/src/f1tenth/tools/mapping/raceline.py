"""Minimum-curvature racing line + speed profile from a map's centerline.

Line: lateral offsets a_i along the centerline normals, minimizing the summed squared
second differences of the line points (a curvature proxy) inside the corridor minus a
safety margin. Solved as bounded linear least squares, re-linearized a few times.

Speed: v <= sqrt(a_lat_max / |kappa|), then forward (accel) and backward (brake) passes
with a friction-ellipse limit and a top speed. This ignores the real car's speed-dependent
steering limit: use raceline_ocp.py for the line the car should drive (minimum lap time under
the measured limits). Kept for comparison and as the corridor/geometry helpers it shares.

usage: python raceline.py <maps_dir> <NAME> [--margin 0.30] [--a_lat 6.0] [--a_acc 3.0] [--a_brk 4.0] [--v_max 6.0]
writes <maps_dir>/<NAME>/<NAME>_raceline.csv  (s; x; y; psi; kappa; vx; ax)
"""
import argparse, os
import numpy as np
import cv2, yaml
from scipy.ndimage import distance_transform_edt
from scipy.optimize import lsq_linear
from scipy.sparse import lil_matrix, csr_matrix


def closed_resample(xy, ds):
    p = np.vstack([xy, xy[:1]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    n = max(int(round(s[-1] / ds)), 3)
    t = np.linspace(0, s[-1], n, endpoint=False)  # uniform spacing, no short closing segment
    return np.stack([np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])], 1), s[-1]


def geometry(xy):
    """heading, curvature, normals of a closed polyline (central differences)."""
    n = len(xy)
    d1 = (np.roll(xy, -1, 0) - np.roll(xy, 1, 0)) / 2
    d2 = np.roll(xy, -1, 0) - 2 * xy + np.roll(xy, 1, 0)
    ds = np.hypot(*d1.T)
    psi = np.arctan2(d1[:, 1], d1[:, 0])
    kappa = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / ds ** 3
    left = np.stack([-np.sin(psi), np.cos(psi)], 1)
    return psi, kappa, left


class MapGeo:
    """free-space lookups on the map image (white = track)."""

    def __init__(self, d, name):
        m = yaml.safe_load(open(os.path.join(d, f'{name}_map.yaml')))
        img = cv2.imread(os.path.join(d, m['image']), cv2.IMREAD_GRAYSCALE)[::-1]
        self.free = img > 128
        self.res = float(m['resolution']); self.org = np.array(m['origin'][:2], float)
        self.edt = distance_transform_edt(self.free) * self.res

    def _ij(self, q):
        ij = np.floor((q - self.org) / self.res).astype(int)
        ij[..., 0] = np.clip(ij[..., 0], 0, self.free.shape[1] - 1)
        ij[..., 1] = np.clip(ij[..., 1], 0, self.free.shape[0] - 1)
        return ij

    def clearance(self, xy):
        ij = self._ij(xy); return self.edt[ij[:, 1], ij[:, 0]]

    def widths(self, xy, nrm, max_d=3.0):
        """distance to the first wall along -nrm (right) and +nrm (left)."""
        d = np.arange(0, max_d, self.res / 2)
        out = []
        for sgn in (-1, 1):
            q = xy[:, None, :] + sgn * d[None, :, None] * nrm[:, None, :]
            ij = self._ij(q)
            inside = self.free[ij[..., 1], ij[..., 0]]
            first = np.argmax(~inside, axis=1)
            first[inside.all(1)] = len(d) - 1
            out.append(d[first])
        return np.stack(out, 1)


def width_at(ref_xy, ref_w, xy):
    """interpolate (w_right, w_left) of the nearest centerline points."""
    d = np.hypot(xy[:, None, 0] - ref_xy[None, :, 0], xy[:, None, 1] - ref_xy[None, :, 1])
    return ref_w[np.argmin(d, 1)]


def min_curvature(c, geo, margin, iters=6, ds=0.1, step=1.0, lam=10.0):
    xy = c.copy()
    for it in range(iters):
        _, _, nrm = geometry(xy)
        w = geo.widths(xy, nrm)
        wr, wl = w[:, 0], w[:, 1]
        n = len(xy)
        # second difference operator on a closed loop: D p, p = xy + a * nrm
        # rows 0..2n: second differences (curvature); rows 2n..4n: lam * third differences
        # (curvature change), which keeps the line from following the map's pixel steps
        A = lil_matrix((4 * n, n))
        b = np.zeros(4 * n)
        stencils = ((0, ((-1, 1.0), (0, -2.0), (1, 1.0)), 1.0), (2 * n, ((-1, -1.0), (0, 3.0), (1, -3.0), (2, 1.0)), lam))
        for base, st, wgt in stencils:
            for i in range(n):
                for off, w in st:
                    k = (i + off) % n
                    A[base + i, k] += wgt * w * nrm[k, 0]
                    A[base + n + i, k] += wgt * w * nrm[k, 1]
                    b[base + i] -= wgt * w * xy[k, 0]
                    b[base + n + i] -= wgt * w * xy[k, 1]
        lo = -(wr - margin); hi = wl - margin
        mid = 0.5 * (lo + hi)
        bad = lo > hi
        lo[bad] = hi[bad] = mid[bad]
        hi[bad] += 1e-6
        sol = lsq_linear(csr_matrix(A), b, bounds=(lo, hi), method='trf', lsmr_tol='auto', max_iter=500)
        xy = xy + step * sol.x[:, None] * nrm
        xy, _ = closed_resample(xy, ds)
        print(f'  iter {it}: max |shift| {np.abs(sol.x).max():.2f} m, min clearance {geo.clearance(xy).min():.2f} m')
    return xy


def speed_profile(kappa, ds, a_lat, a_acc, a_brk, v_max, v_min=0.8):
    n = len(kappa)
    v = np.minimum(v_max, np.sqrt(a_lat / np.maximum(np.abs(kappa), 1e-6)))
    v = np.maximum(v, v_min)
    for _ in range(2):  # two laps of passes so the loop closes consistently
        for i in range(1, 2 * n):  # forward: acceleration
            j, k = i % n, (i - 1) % n
            ay = min(v[k] ** 2 * abs(kappa[k]) / a_lat, 1.0)
            ax = a_acc * np.sqrt(1 - ay ** 2)
            v[j] = min(v[j], np.sqrt(v[k] ** 2 + 2 * ax * ds))
        for i in range(2 * n - 2, -1, -1):  # backward: braking
            j, k = i % n, (i + 1) % n
            ay = min(v[k] ** 2 * abs(kappa[k]) / a_lat, 1.0)
            ax = a_brk * np.sqrt(1 - ay ** 2)
            v[j] = min(v[j], np.sqrt(v[k] ** 2 + 2 * ax * ds))
    ax = (np.roll(v, -1) ** 2 - v ** 2) / (2 * ds)
    return v, ax


def smooth_closed_xy(xy, win):
    k = np.ones(win) / win
    ext = np.concatenate([xy[-win:], xy, xy[:win]])
    return np.stack([np.convolve(ext[:, i], k, 'same')[win:-win] for i in range(2)], 1)


def smooth_kappa(kappa, win=5):
    k = np.ones(win) / win
    ext = np.concatenate([kappa[-win:], kappa, kappa[:win]])
    return np.convolve(ext, k, 'same')[win:-win]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('maps_dir'); ap.add_argument('name')
    ap.add_argument('--margin', type=float, default=0.30, help='distance kept from walls (m), car half width 0.15 + safety')
    ap.add_argument('--a_lat', type=float, default=6.0, help='max lateral acceleration (m/s^2); real car at full lock: ~5.5 (2 m/s) to ~6-9 (3-4 m/s), SLAM 12/07')
    ap.add_argument('--a_acc', type=float, default=3.0, help='max acceleration (m/s^2)')
    ap.add_argument('--a_brk', type=float, default=4.0, help='max braking (m/s^2)')
    ap.add_argument('--v_max', type=float, default=6.0, help='top speed (m/s)')
    ap.add_argument('--ds', type=float, default=0.1)
    ap.add_argument('--lam', type=float, default=10.0, help='weight of the curvature-change penalty (smoothness)')
    a = ap.parse_args()

    d = os.path.join(a.maps_dir, a.name)
    cl = np.loadtxt(os.path.join(d, f'{a.name}_centerline.csv'), delimiter=',')
    c, Lc = closed_resample(cl[:, :2], a.ds)
    geo = MapGeo(d, a.name)
    xy = min_curvature(c, geo, a.margin, ds=a.ds, lam=a.lam)
    _, k_line, _ = geometry(xy)
    print(f'curvature roughness (std of change per 0.1 m): {np.std(np.diff(k_line)):.3f}')
    # start the line at the point nearest the centerline start
    j0 = int(np.argmin(np.hypot(*(xy - c[0]).T))); xy = np.roll(xy, -j0, 0)
    psi, kappa, _ = geometry(xy)
    kappa = smooth_kappa(kappa)
    seg = np.hypot(*np.diff(np.vstack([xy, xy[:1]]), axis=0).T)
    s = np.r_[0, np.cumsum(seg)[:-1]]
    v, ax = speed_profile(kappa, float(np.mean(seg)), a.a_lat, a.a_acc, a.a_brk, a.v_max)
    lap = float(np.sum(seg / v))
    clear = geo.clearance(xy)  # distance from the line to the nearest wall
    _, kc, _ = geometry(c)
    vc, _ = speed_profile(smooth_kappa(kc), a.ds, a.a_lat, a.a_acc, a.a_brk, a.v_max)
    print(f'centerline: {Lc:.1f} m, max |kappa| {np.abs(smooth_kappa(kc)).max():.2f} 1/m, lap estimate {np.sum(a.ds / vc):.2f} s')
    print(f'raceline:   {s[-1] + seg[-1]:.1f} m, max |kappa| {np.abs(kappa).max():.2f} 1/m, lap estimate {lap:.2f} s, '
          f'speed {v.min():.2f}-{v.max():.2f} m/s, wall clearance min {clear.min():.2f} m (centerline {geo.clearance(c).min():.2f} m)')
    with open(os.path.join(d, f'{a.name}_raceline.csv'), 'w') as f:
        f.write(f'# min-curvature line, margin {a.margin} m, a_lat {a.a_lat}, a_acc {a.a_acc}, a_brk {a.a_brk}, v_max {a.v_max}\n')
        f.write('# s_m; x_m; y_m; psi_rad; kappa_radpm; vx_mps; ax_mps2\n')
        for row in zip(s, xy[:, 0], xy[:, 1], psi, kappa, v, ax):
            f.write(';'.join(f'{x:.5f}' for x in row) + '\n')
    print('wrote', os.path.join(d, f'{a.name}_raceline.csv'))


if __name__ == '__main__':
    main()
