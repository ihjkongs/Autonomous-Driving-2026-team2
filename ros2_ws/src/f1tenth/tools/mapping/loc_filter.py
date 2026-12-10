"""Robust LiDAR localization on a known map (numpy + scipy only, so the car node can import it).

Per scan:
  1. predict the pose from the last pose with the VESC speed and a yaw rate from the steering command
     (scaled to the real car's effective steering, 12/07 SLAM) blended with the yaw rate of recent matches
  2. de-skew the scan: each beam is moved into the pose at the end of the scan (constant v, yaw rate)
  3. match: small correlative search around the prediction, then Gauss-Newton on the wall distance field
  4. gate: a match far from the prediction, or with a poor fit, is rejected and the prediction is kept
     (dead reckoning). Accepted matches are blended into the prediction (less jitter).
  5. recovery: after 0.25 s of rejections a wider search (+-0.6 m, +-20 deg), after 1 s a global search every 0.25 s
  6. wrong-lock check (with a racing line, set_track): in the background, a few candidate poses along the whole
     line (+-0.45 m sideways, +-15 deg) are scored per scan (one sweep per 0.25 s). A candidate far from the estimate
     that fits the scan clearly better becomes a challenger, tracked in parallel for 1 s; the estimate moves there
     only if the challenger keeps fitting clearly better on average (inlier fraction +0.10 and >= 0.93: set on the
     12/07 bags, where wrong switches had a smaller margin or a worse fit). Recovery searches try the line first.
Outputs the pose and a quality value in [0, 1]: scan fit x recent corrections x along-track uncertainty
(low while dead reckoning, and low when the matches keep pulling the estimate around, e.g. a map that no
longer matches the course).

offline check on a bag:
  python loc_filter.py <MAP_DIR/NAME> <bag.npz> <bag_dir> <out_prefix> [--t1 S] [--hits SLAM_PREFIX]
"""
import argparse, copy, os, sys, time
import numpy as np
from scipy.ndimage import distance_transform_edt, map_coordinates

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)

EFF_V = np.array([0.0, 1.3, 2.1, 2.7, 3.5, 4.5, 6.0, 9.0])     # real effective full-lock steering (12/07)
EFF_S = np.array([0.48, 0.442, 0.338, 0.311, 0.293, 0.293, 0.293, 0.293])
FULL_LOCK = 0.48
WHEELBASE = 0.33
YAW_GAIN = 1.08   # actual / predicted yaw rate with the command delayed 0.15 s (12/07 SLAM, corr 0.98)


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


class WallMap:
    """distance-to-wall field (m) with gradients; likelihood exp(-d^2 / 2 sigma^2) for scoring."""

    def __init__(self, walls, res=0.05, pad=3.0, sigma=0.08):
        self.res = res
        self.org = walls.min(0) - pad
        n = np.ceil((walls.max(0) + pad - self.org) / res).astype(int) + 1
        occ = np.zeros((n[1], n[0]), bool)
        c = np.floor((walls - self.org) / res).astype(int)
        occ[c[:, 1], c[:, 0]] = True
        self.d = (distance_transform_edt(~occ) * res).astype(np.float32)
        self.gy, self.gx = np.gradient(self.d, res)
        self.sigma = sigma
        self.lik = np.exp(-0.5 * (self.d / sigma) ** 2).astype(np.float32)
        self.shape = occ.shape
        # fast paths: flat likelihood for nearest-cell scoring, (H, W, 3) distance + gradient for bilinear lookups
        self.lik_flat = self.lik.ravel()
        self.dg = np.stack([self.d, self.gx, self.gy], -1).astype(np.float32)
        self.dg_flat = self.dg.reshape(-1, 3)

    def _idx(self, wx, wy):
        return (wy - self.org[1]) / self.res - 0.5, (wx - self.org[0]) / self.res - 0.5

    def score(self, pts, poses):
        """mean likelihood of the points for each pose (nearest cell), poses (k, 3). float32, in cell units."""
        poses = np.asarray(poses, float)
        inv = 1.0 / self.res
        c = np.cos(poses[:, 2]).astype(np.float32)[:, None]; s = np.sin(poses[:, 2]).astype(np.float32)[:, None]
        ox = ((poses[:, 0] - self.org[0]) * inv - 0.5).astype(np.float32)[:, None]
        oy = ((poses[:, 1] - self.org[1]) * inv - 0.5).astype(np.float32)[:, None]
        px = (pts[:, 0] * inv).astype(np.float32)[None, :]; py = (pts[:, 1] * inv).astype(np.float32)[None, :]
        H, W = self.shape
        ix = np.clip(np.rint(c * px - s * py + ox), 0, W - 1).astype(np.int32)
        iy = np.clip(np.rint(s * px + c * py + oy), 0, H - 1).astype(np.int32)
        return self.lik_flat[iy * W + ix].mean(1)

    def search(self, pts, guess, dxy, dth, sxy, sth, levels=2, coarse_pts=None):
        """coarse-to-fine grid search; coarse_pts (optional, fewer points) scores the first level."""
        best = np.asarray(guess, float)
        for lv in range(levels):
            xs = np.arange(-dxy, dxy + 1e-9, sxy); ths = np.arange(-dth, dth + 1e-9, sth)
            g = np.stack(np.meshgrid(xs, xs, ths, indexing='ij'), -1).reshape(-1, 3) + best
            sc = self.score(coarse_pts if (lv == 0 and coarse_pts is not None) else pts, g)
            best = g[int(np.argmax(sc))]
            dxy, dth, sxy, sth = sxy, sth, sxy / 3, sth / 3
        return best

    def lookup(self, wx, wy):
        """bilinear distance and gradient at world points: (n, 3) [d, dd/dx, dd/dy] (clamped at the border)."""
        H, W = self.shape
        fy, fx = self._idx(wx, wy)
        x0 = np.clip(np.floor(fx), 0, W - 2).astype(np.int32); y0 = np.clip(np.floor(fy), 0, H - 2).astype(np.int32)
        ax = np.clip(fx - x0, 0.0, 1.0).astype(np.float32)[:, None]; ay = np.clip(fy - y0, 0.0, 1.0).astype(np.float32)[:, None]
        k = y0 * W + x0
        D = self.dg_flat
        return ((D[k] * (1 - ax) + D[k + 1] * ax) * (1 - ay) + (D[k + W] * (1 - ax) + D[k + W + 1] * ax) * ay)

    def inlier_frac(self, pts, pose, tol=0.15):
        c, s = np.cos(pose[2]), np.sin(pose[2])
        d = self.lookup(c * pts[:, 0] - s * pts[:, 1] + pose[0], s * pts[:, 0] + c * pts[:, 1] + pose[1])[:, 0]
        return float((d < tol).mean())

    def refine(self, pts, pose, iters=6, huber=0.10):
        """Gauss-Newton on point-to-wall distance (Huber); returns pose, rms distance of inliers, inlier fraction."""
        p = np.array(pose, float)
        for _ in range(iters):
            c, s = np.cos(p[2]), np.sin(p[2])
            wx = c * pts[:, 0] - s * pts[:, 1] + p[0]; wy = s * pts[:, 0] + c * pts[:, 1] + p[1]
            dg = self.lookup(wx, wy).astype(float)
            d, gx, gy = dg[:, 0], dg[:, 1], dg[:, 2]
            dwx_dth = -s * pts[:, 0] - c * pts[:, 1]; dwy_dth = c * pts[:, 0] - s * pts[:, 1]
            J = np.stack([gx, gy, gx * dwx_dth + gy * dwy_dth], 1)
            w = np.where(d < huber, 1.0, huber / np.maximum(d, 1e-6))
            H = (J * w[:, None]).T @ J + np.diag([1e-3, 1e-3, 1e-3])
            step = -np.linalg.solve(H, (J * w[:, None]).T @ d)
            step[:2] = np.clip(step[:2], -0.1, 0.1); step[2] = np.clip(step[2], -0.05, 0.05)
            p += step
            if np.abs(step).max() < 1e-4:
                break
        inl = d < 0.15
        Ji = J[inl]
        info = Ji.T @ Ji  # information of the inlier points (per unit distance variance)
        rms = float(np.sqrt(np.mean(d[inl] ** 2))) if inl.any() else 1.0
        return p, rms, float(inl.mean()), info, int(inl.sum())


def walls_from_map(map_dir, name):
    import cv2, yaml
    m = yaml.safe_load(open(os.path.join(map_dir, name, f'{name}_map.yaml')))
    img = cv2.imread(os.path.join(map_dir, name, m['image']), cv2.IMREAD_GRAYSCALE)[::-1]
    free = img > 128
    border = cv2.dilate(free.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & ~free
    iy, ix = np.where(border)
    res, org = float(m['resolution']), np.array(m['origin'][:2])
    return np.stack([org[0] + (ix + 0.5) * res, org[1] + (iy + 0.5) * res], 1), free, res, org


class RobustLocalizer:
    def __init__(self, walls, amin, ainc, n_beams, tinc=1.7e-5, lidar_x=0.13, beam_step=3,
                 r_min=0.15, r_max=12.0, min_inlier=0.55, free=None, sigma_d=0.05, n_eff=20, chi2=16.0,
                 q_speed=0.15, q_slip=0.05, q_yaw=0.5, q_slip_acc=1.0,
                 use_k=False, k_tau=5.0, k_q=0.3, k_sd0=0.1, k_min=0.3, k_max=1.3,
                 reloc_chunks=10, reloc_margin=0.10, reloc_min_inl=0.93, reloc_scans=40, reloc_cooldown=40,
                 fast_track=True, fast_every=2, fast_dxy=0.08, twin_tol=0.03, twin_win=20, twin_max=1200):
        self.M = WallMap(walls)
        self.ang = amin + ainc * np.arange(n_beams)
        self.tb = tinc * np.arange(n_beams)          # beam time from scan start
        self.T = self.tb[-1]
        self.lidar_x, self.step, self.r_min, self.r_max = lidar_x, beam_step, r_min, r_max
        self.min_inlier, self.sigma_d, self.n_eff, self.chi2 = min_inlier, sigma_d, n_eff, chi2
        self.q_speed, self.q_slip, self.q_yaw, self.q_slip_acc = q_speed, q_slip, q_yaw, q_slip_acc
        self.v_prev, self.slip = None, 0.0
        self.P = np.eye(4)
        # speed scale k = true speed / wheel speed: mean-reverting to 1 (time constant k_tau s), random walk k_q / sqrt(s)
        self.use_k, self.k_tau, self.k_q, self.k_sd0, self.k_min, self.k_max = use_k, k_tau, k_q, k_sd0, k_min, k_max
        self.k = 1.0
        self.q_tau, self.q_dxy, self.q_sd, self.dxy_ema = 1.0, 0.2, 0.1, 0.0
        self.free = free                              # (mask, res, org) for global search candidates
        self.pose = None; self.t = None; self.w = 0.0; self.n_rej = 0; self.quality = 0.0
        self.init_guess = None                        # (pose, dxy, dth) from init_near
        # wrong-lock check (set_track): candidate grid along the racing line, sweep state, challenger
        self.cand = None; self.is_child = False
        self.reloc_chunks, self.reloc_margin, self.reloc_min_inl = reloc_chunks, reloc_margin, reloc_min_inl
        self.reloc_scans, self.reloc_cooldown = reloc_scans, reloc_cooldown
        self.sw_k, self.sw_best, self.chal, self.cool, self.n_reloc = 0, [], None, 0, 0
        self.pending = []                             # sweep winners (relative to the estimate), refined one per scan
        # fast_track: while tracking well, skip the correlative search and refine straight from the prediction
        self.fast_track = fast_track
        self.fast_every, self.fast_dxy, self.n_fast = int(fast_every), float(fast_dxy), 0  # full search every Nth scan
        # twin: a far pose that fits the first scan as well as the chosen one (QUAL1201: the look-alike straight),
        # tracked from the start; the estimate moves there as soon as it fits clearly better over twin_win scans
        self.twin, self.twin_tol, self.twin_win, self.twin_max = None, twin_tol, int(twin_win), int(twin_max)
        self.ok_prev = False
        self._pts = None
        self.last = {}

    def points(self, ranges, v, w):
        r = np.asarray(ranges, float)
        k = np.arange(0, len(r), self.step)
        r, ang, tb = r[k], self.ang[k], self.tb[k]
        ok = np.isfinite(r) & (r > self.r_min) & (r < self.r_max)
        r, ang, tb = r[ok], ang[ok], tb[ok]
        px, py = r * np.cos(ang) + self.lidar_x, r * np.sin(ang)
        # de-skew into the frame at the end of the scan: the beam was taken dt_b = T - tb earlier
        dt = self.T - tb
        th = -w * dt; c, s = np.cos(th), np.sin(th)
        dx, dy = -v * dt, 0.0 * dt
        return np.stack([c * px - s * py + dx, s * px + c * py + dy], 1)

    def yaw_rate_prior(self, v, steer):
        eff = np.interp(abs(v), EFF_V, EFF_S) / FULL_LOCK
        return YAW_GAIN * v * np.tan(steer * eff) / WHEELBASE

    def global_search(self, pts):
        mask, res, org = self.free
        fy, fx = np.where(mask[::4, ::4])
        xy = np.stack([org[0] + (fx * 4 + 2) * res, org[1] + (fy * 4 + 2) * res], 1)
        best, bs = None, -1
        sub = pts[::3]
        for th in np.radians(np.arange(0, 360, 5)):
            g = np.column_stack([xy, np.full(len(xy), th)])
            sc = self.M.score(sub, g); j = int(np.argmax(sc))
            if sc[j] > bs: bs, best = sc[j], g[j]
        return self.M.search(pts, best, 0.2, np.radians(5), 0.05, np.radians(1.5))

    def set_track(self, x, y, psi, stride=0.25, lat=0.3, dlat=0.3, dth=np.radians(15), sth=np.radians(7.5)):
        """racing line (closed): candidate poses every `stride` m along it, +-lat sideways, line heading +-dth
        (a coarse grid: each candidate is refined within +-0.15 m / +-4 deg, so it covers +-0.45 m / +-19 deg).
        Used by the wrong-lock check and, before the free-space global search, to (re)find the car."""
        x, y, psi = (np.asarray(a, float) for a in (x, y, psi))
        seg = np.hypot(np.diff(np.r_[x, x[0]]), np.diff(np.r_[y, y[0]]))
        s = np.r_[0.0, np.cumsum(seg)[:-1]]
        idx = np.unique(np.searchsorted(s, np.arange(0, s[-1] + seg[-1], stride)).clip(0, len(x) - 1))
        lats = np.arange(-lat, lat + 1e-9, dlat); ths = np.arange(-dth, dth + 1e-9, sth)
        I, La, Th = np.meshgrid(idx, lats, ths, indexing='ij')
        ps = psi[I]
        self.cand = np.stack([x[I] - np.sin(ps) * La, y[I] + np.cos(ps) * La, ps + Th], -1).reshape(-1, 3)

    def _refine_cands(self, pts, cands):
        """small search (every 2nd point) + Gauss-Newton around each candidate; [(pose, inlier, rms)] best first."""
        out = []
        for c in cands:
            g = self.M.search(pts[::2], c, 0.15, np.radians(4), 0.05, np.radians(1.5), levels=2)
            p, rms, inl, _, _ = self.M.refine(pts, g)
            out.append((p, inl, rms))
        return sorted(out, key=lambda r: -r[1])

    @staticmethod
    def _top_distinct(poses, scores, k, min_d=1.0):
        order = np.argsort(-scores); keep = []
        for j in order:
            if all(np.hypot(*(poses[j, :2] - poses[i, :2])) > min_d or abs(wrap(poses[j, 2] - poses[i, 2])) > 0.5 for i in keep):
                keep.append(j)
            if len(keep) >= k:
                break
        return poses[keep], scores[keep]

    def track_search(self, pts, k=3):
        """whole-line search: best refined candidate (pose, inlier, rms), or None without a track."""
        if self.cand is None:
            return None
        sc = self.M.score(pts[::6], self.cand)
        top, _ = self._top_distinct(self.cand, sc, k)
        return self._refine_cands(pts, top)[0]

    def _find(self, pts):
        """(re)find the car: along the racing line first, then the whole free space."""
        r = self.track_search(pts)
        if r is not None and r[1] >= self.min_inlier + 0.2 and r[2] < 0.08:
            return r[0]
        return self.global_search(pts)

    @staticmethod
    def _rel(a, b):  # pose b in the frame of pose a
        c, s = np.cos(a[2]), np.sin(a[2]); dx, dy = b[0] - a[0], b[1] - a[1]
        return np.array([c * dx + s * dy, -s * dx + c * dy, wrap(b[2] - a[2])])

    @staticmethod
    def _abs(a, r):  # inverse of _rel
        c, s = np.cos(a[2]), np.sin(a[2])
        return np.array([a[0] + c * r[0] - s * r[1], a[1] + s * r[0] + c * r[1], wrap(a[2] + r[2])])

    def step_scan(self, stamp, ranges, v, steer):
        """stamp: scan start time. Returns pose (x, y, yaw) at the end of the scan, quality. See _step and _reloc."""
        fresh = self.pose is None
        out = self._step(stamp, ranges, v, steer)
        if self.twin is not None and not self.is_child:
            if not fresh:
                self._twin_step(stamp, ranges, v, steer)
            if self.last.get('mode') == 'reloc':
                out = (self.pose.copy(), self.quality)
        elif self.cand is not None and not self.is_child and self.last.get('mode') == 'track':
            self._reloc(stamp, ranges, v, steer)
            if self.last.get('mode') == 'reloc':
                out = (self.pose.copy(), self.quality)
        return out

    def _reloc(self, stamp, ranges, v, steer):
        """wrong-lock check: sweep the line candidates a chunk per scan; track a better-fitting challenger for
        reloc_scans scans and move there if it keeps fitting better on average."""
        pts = self._pts
        inl_main = self.M.inlier_frac(pts, self.pose)
        if self.chal is not None:
            c = self.chal; ch = c['obj']
            ch.step_scan(stamp, ranges, v, steer)
            c['m'] += inl_main; c['c'] += ch.M.inlier_frac(ch._pts, ch.pose); c['n'] += 1
            if c['n'] >= self.reloc_scans:
                mm, mc = c['m'] / c['n'], c['c'] / c['n']
                self.last.update(reloc_main=mm, reloc_chal=mc)
                if mc >= mm + self.reloc_margin and mc >= self.reloc_min_inl:
                    for k in ('pose', 'P', 't', 'w', 'n_rej', 'v_prev', 'slip', 'k'):
                        setattr(self, k, copy.deepcopy(getattr(ch, k)))
                    self.dxy_ema = max(self.dxy_ema, 0.1)
                    self.n_reloc += 1; self.last['mode'] = 'reloc'
                self.chal = None; self.cool = self.reloc_cooldown
            return
        if self.cool > 0:
            self.cool -= 1
            return
        if self.pending:  # refine one sweep winner on this scan (spreads the cost over scans)
            self._try_challenger(pts, self._abs(self.pose, self.pending.pop(0)), inl_main)
            return
        # one chunk of the sweep: score against this scan, keep the best two relative to the current estimate
        ch_c = self.cand[self.sw_k::self.reloc_chunks]
        sc = self.M.score(pts[::6], ch_c)
        for j in np.argsort(-sc)[:2]:
            self.sw_best.append((sc[j], self._rel(self.pose, ch_c[j])))
        self.sw_k += 1
        if self.sw_k < self.reloc_chunks:
            return
        self.sw_k = 0
        poses = np.array([self._abs(self.pose, r) for _, r in self.sw_best]); scores = np.array([s_ for s_, _ in self.sw_best])
        self.sw_best = []
        far = np.array([np.hypot(*(p[:2] - self.pose[:2])) > 0.8 or abs(wrap(p[2] - self.pose[2])) > 0.3 for p in poses])
        if not far.any():
            return
        top, _ = self._top_distinct(poses[far], scores[far], 2)
        self.pending = [self._rel(self.pose, t) for t in top]

    def _child(self, pose):
        ch = copy.copy(self); ch.is_child = True; ch.chal = None; ch.cand = None; ch.last = {}; ch.pending = []; ch.twin = None
        ch.pose = np.array(pose, float).copy(); ch.P = np.diag([0.05 ** 2, 0.05 ** 2, 0.02 ** 2, self.k_sd0 ** 2])
        ch.n_rej = 0; ch.dxy_ema = 0.0; ch.ok_prev = False
        return ch

    def _make_twin(self, pts, p0, inl0):
        """after the first fix: is there a far pose along the line that fits this scan as well? Track it as a twin."""
        sc = self.M.score(pts[::3], self.cand)
        far = np.hypot(self.cand[:, 0] - p0[0], self.cand[:, 1] - p0[1]) > 2.0
        if not far.any():
            return
        top, _ = self._top_distinct(self.cand[far], sc[far], 3)
        p, inl, rms = self._refine_cands(pts, top)[0]
        if inl >= inl0 - self.twin_tol and rms < 0.08 and np.hypot(p[0] - p0[0], p[1] - p0[1]) > 2.0:
            if inl >= inl0 + self.reloc_margin and inl >= self.reloc_min_inl:  # the line pose fits clearly better:
                self.twin = dict(obj=self._child(p0), hist=[], n=0)    # start there, keep the window pose as the twin
                self.pose = p.copy(); self.quality = float(inl > self.min_inlier)
                self.last.update(mode='near_swap', rms=rms, inlier=inl, twin_pose=p0.copy(), twin_inl=inl0)
            else:
                self.twin = dict(obj=self._child(p), hist=[], n=0)
                self.last.update(twin_pose=p.copy(), twin_inl=inl)

    def _twin_step(self, stamp, ranges, v, steer):
        tw = self.twin; ch = tw['obj']
        ch.step_scan(stamp, ranges, v, steer)
        im = self.M.inlier_frac(self._pts, self.pose); ic = self.M.inlier_frac(ch._pts, ch.pose)
        tw['hist'].append((im, ic)); tw['n'] += abs(v) > 0.3  # twin_max counts moving scans: standing still resolves nothing
        tw['hist'] = tw['hist'][-self.twin_win:]
        h = np.array(tw['hist']); mm, mc = h[:, 0].mean(), h[:, 1].mean()
        self.last.update(twin_main=mm, twin_chal=mc, ambiguous=bool(abs(mm - mc) < 0.05))
        if len(h) < self.twin_win:
            return
        if mc >= mm + self.reloc_margin and mc >= self.reloc_min_inl:  # the twin is the right one: move there
            for k in ('pose', 'P', 't', 'w', 'n_rej', 'v_prev', 'slip', 'k'):
                setattr(self, k, copy.deepcopy(getattr(ch, k)))
            self.dxy_ema = max(self.dxy_ema, 0.1); self.ok_prev = False
            self.n_reloc += 1; self.last['mode'] = 'reloc'
            self.twin = None; self.cool = self.reloc_cooldown
        elif mm >= mc + self.reloc_margin or tw['n'] >= self.twin_max:  # the twin is wrong (or never resolved)
            self.twin = None

    def _try_challenger(self, pts, cand, inl_main):
        """refine a far candidate on this scan; if it fits clearly better than the estimate, track it as a challenger."""
        p, inl, rms = self._refine_cands(pts, [cand])[0]
        far = np.hypot(*(p[:2] - self.pose[:2])) > 0.5 or abs(wrap(p[2] - self.pose[2])) > 0.2
        if inl >= inl_main + self.reloc_margin and inl >= self.reloc_min_inl and rms < 0.08 and far:
            self.chal = dict(obj=self._child(p), m=0.0, c=0.0, n=0); self.pending = []

    def init_near(self, pose, dxy=1.0, dth=0.5):
        """start near a rough pose (car put down by hand near the start line): the first scan is matched in a
        window of +-dxy m / +-dth rad around it; if nothing in the window fits well, fall back to the global search."""
        self.pose = None; self.t = None; self.n_rej = 0; self.k = 1.0; self.chal = None; self.sw_k, self.sw_best, self.pending = 0, [], []
        self.twin = None; self.ok_prev = False
        self.init_guess = (np.array(pose, float), float(dxy), float(dth))

    def reset(self, pose, sd=(0.1, 0.1, 0.05)):
        """start from a known pose (e.g. the start line) instead of a global search."""
        self.pose = np.array(pose, float); self.t = None; self.n_rej = 0; self.k = 1.0; self.chal = None; self.sw_k, self.sw_best, self.pending = 0, [], []
        self.twin = None; self.ok_prev = False
        self.P = np.diag([sd[0] ** 2, sd[1] ** 2, sd[2] ** 2, self.k_sd0 ** 2])

    def _step(self, stamp, ranges, v, steer):
        """one filter step (without the wrong-lock check). Returns pose (x, y, yaw) at the end of the scan, quality.

        Kalman filter on (x, y, yaw, k): prediction from k x wheel speed + yaw rate, measurement = scan match with
        a covariance from the match's information matrix. Along a straight corridor the match has little
        information along the walls, so that direction follows the odometry and the match corrects mainly the
        lateral position and heading. k (true speed / wheel speed) is learnt from the matches wherever they pin
        the position along the track; it catches wheel spin and a wrong ERPM factor, and drifts back to 1."""
        t_end = stamp + self.T
        w_prior = self.yaw_rate_prior(v, steer)
        w = 0.5 * w_prior + 0.5 * self.w if self.pose is not None else w_prior
        vk = v * self.k if self.use_k else v
        pts = self.points(ranges, vk, w)
        self._pts = pts
        if self.pose is None:
            mode = 'global'
            if self.init_guess is not None:  # local search around the rough start pose
                g0, dxy, dth = self.init_guess
                g = self.M.search(pts, g0, dxy, dth, 0.1, np.radians(3), levels=3, coarse_pts=pts[::3])
                p, rms, inl, info, n = self.M.refine(pts, g)
                mode = 'near' if inl >= self.min_inlier + 0.15 and rms < 0.10 else 'global'
            if mode == 'global':  # no start pose: whole free space (the line search is no better at a symmetric start)
                g = self.global_search(pts)
                p, rms, inl, info, n = self.M.refine(pts, g)
            self.init_guess = None
            self.pose, self.t, self.quality = p, t_end, float(inl > self.min_inlier)
            self.P = np.diag([0.05 ** 2, 0.05 ** 2, 0.03 ** 2, self.k_sd0 ** 2])
            self.ok_prev = False
            self.last = dict(accepted=True, mode=mode, rms=rms, inlier=inl)
            if self.cand is not None and not self.is_child:
                self._make_twin(pts, p, inl)
            return self.pose.copy(), self.quality
        if self.t is None:
            self.t = t_end - 0.025
        dt = t_end - self.t
        th_mid = self.pose[2] + 0.5 * w * dt
        c, s = np.cos(th_mid), np.sin(th_mid)
        pred = np.array([self.pose[0] + vk * dt * c, self.pose[1] + vk * dt * s, self.pose[2] + w * dt])
        # process noise: speed error (along track), slip (lateral), yaw-rate error; car frame -> world
        # wheel speed is unreliable while it changes fast (wheel slip when braking or launching hard)
        dv = abs(v - self.v_prev) if self.v_prev is not None else 0.0
        self.slip = max(0.9 * self.slip, dv / max(dt, 1e-3))  # recent |wheel acceleration|, m/s^2
        q_al = (self.q_speed * vk * dt) ** 2 + (self.q_slip_acc * self.slip * dt * dt * 10) ** 2 + 0.005 ** 2
        q_la = (self.q_slip * vk * dt) ** 2 + 0.005 ** 2
        q_th = (self.q_yaw * abs(w) * dt) ** 2 + 0.01 ** 2
        Rw = np.array([[c, -s], [s, c]])
        Q = np.zeros((4, 4)); Q[:2, :2] = Rw @ np.diag([q_al, q_la]) @ Rw.T; Q[2, 2] = q_th
        a_k = np.exp(-dt / self.k_tau)
        F = np.eye(4)
        F[0, 2], F[1, 2] = -vk * dt * s, vk * dt * c
        if self.use_k:
            F[0, 3], F[1, 3] = v * dt * c, v * dt * s
            F[3, 3] = a_k
            Q[3, 3] = self.k_q ** 2 * dt
        P = F @ self.P @ F.T + Q
        k_pred = 1.0 + a_k * (self.k - 1.0) if self.use_k else 1.0
        mode = 'track'
        if self.n_rej >= 40 and self.n_rej % 10 == 0 and (self.free is not None or self.cand is not None):
            g = self._find(pts); mode = 'global'
        elif self.n_rej >= 10:
            g = self.M.search(pts, pred, 0.6, np.radians(20), 0.15, np.radians(5), levels=3); mode = 'wide'
        else:
            g = None
            self.n_fast += 1
            if self.fast_track and self.ok_prev and self.n_rej == 0 and not (self.fast_every and self.n_fast % self.fast_every == 0):
                p, rms, inl, info, n = self.M.refine(pts, pred)
                if inl >= 0.8 and rms < 0.06 and np.hypot(p[0] - pred[0], p[1] - pred[1]) < self.fast_dxy and abs(wrap(p[2] - pred[2])) < 0.05:
                    g = 'fast'
            if g is None:
                g = self.M.search(pts, pred, 0.12, np.radians(6), 0.04, np.radians(2), levels=2)
        if not (isinstance(g, str) and g == 'fast'):
            p, rms, inl, info, n = self.M.refine(pts, g)
        # match covariance: sigma_d^2 inv(info), inflated because neighbouring beams are not independent
        Rm = self.sigma_d ** 2 * max(n / self.n_eff, 1.0) * np.linalg.inv(info + np.eye(3))
        innov = np.array([p[0] - pred[0], p[1] - pred[1], wrap(p[2] - pred[2])])
        S = P[:3, :3] + Rm
        d2 = float(innov @ np.linalg.solve(S, innov))
        dxy = float(np.hypot(innov[0], innov[1])); dth = float(abs(innov[2]))
        inl_pred = self.M.inlier_frac(pts, pred)
        if mode == 'track':
            near = dxy < 0.08 + 0.03 * v and dth < 0.06  # small corrections always pass (wheel slip, P too small)
            # a match far from the prediction is still taken when the scan clearly fits it better than the
            # prediction and the geometry is not a featureless corridor (both directions constrained)
            ev = np.linalg.eigvalsh(info[:2, :2] / max(n, 1))
            well = ev[0] > 0.08 * ev[1]
            better = inl - inl_pred > 0.12 and inl >= 0.7 and well and dxy < 1.0 and dth < 0.35
            ok = inl >= self.min_inlier and (d2 < self.chi2 or near or better)
            if better and not (d2 < self.chi2 or near):
                P = P + np.diag([dxy ** 2, dxy ** 2, dth ** 2, 0.0])  # jump: let the update follow the match
                S = P[:3, :3] + Rm
        else:  # re-acquire: take a match that fits well, or clearly better than the dead-reckoned pose
            ok = rms < 0.10 and (inl >= self.min_inlier + 0.15 or (inl >= self.min_inlier + 0.05 and inl - inl_pred > 0.2))
        x = np.r_[pred, k_pred]
        if ok:
            if mode == 'track':
                K = P[:, :3] @ np.linalg.inv(S)
                x = x + K @ innov
                P = P - K @ P[:3, :]
            else:
                x[:3] = p
                P = np.diag([0.0, 0.0, 0.0, P[3, 3]]); P[:3, :3] = Rm + np.diag([0.02 ** 2, 0.02 ** 2, 0.01 ** 2])
            self.w = 0.7 * self.w + 0.3 * wrap(x[2] - self.pose[2]) / max(dt, 1e-3)
            self.n_rej = 0
            self.ok_prev = mode == 'track'
            q_fit = float(np.clip((inl - self.min_inlier) / (0.85 - self.min_inlier), 0.3, 1.0))
        else:
            self.n_rej += 1
            self.ok_prev = False
            self.w = 0.7 * self.w + 0.3 * w_prior
            q_fit = float(np.exp(-self.n_rej / 20.0)) * 0.3
        self.pose = x[:3].copy()
        self.k = float(np.clip(x[3], self.k_min, self.k_max)) if self.use_k else 1.0
        P = 0.5 * (P + P.T)
        # floor on the uncertainty: keeps the filter willing to follow the matches
        fl = np.array([0.02, 0.02, 0.01, 0.02]) ** 2
        for j in range(4):
            P[j, j] = max(P[j, j], fl[j])
        self.P = P
        self.pose[2] = wrap(self.pose[2]); self.t = t_end; self.v_prev = v
        u = np.array([np.cos(self.pose[2]), np.sin(self.pose[2])])
        sd_along = float(np.sqrt(max(u @ self.P[:2, :2] @ u, 0.0)))
        # quality: how well the scan fits, times how much the matches had to correct the prediction over the last
        # second, times the filter's own uncertainty along the track. Checked against offline references of the
        # 12/07 bags (loc_reference.py, loc_eval.py): with a stale map the error was > 0.5 m for 27-37 % of the
        # time and the fit-only quality still read > 0.6 for half of it; with this one 0-16 %.
        a = min(1.0, dt / self.q_tau)
        self.dxy_ema = (1 - a) * self.dxy_ema + a * dxy
        self.quality = q_fit * float(np.exp(-self.dxy_ema / self.q_dxy)) * float(np.exp(-max(sd_along - 0.05, 0.0) / self.q_sd))
        self.last = dict(accepted=ok, mode=mode, rms=rms, inlier=inl, inlier_pred=inl_pred, dxy=dxy, dth=dth, d2=d2, k=self.k,
                         sd_xy=float(np.sqrt(max(self.P[0, 0], self.P[1, 1]))), sd_th=float(np.sqrt(self.P[2, 2])),
                         sd_along=sd_along, q_fit=q_fit, dxy_ema=self.dxy_ema)
        return self.pose.copy(), self.quality


def load_walls(map_path, hits=None, min_hits=8):
    """wall points and free space of map <MAP_DIR>/<NAME>. hits: SLAM prefix whose raw wall hits replace the cleaned
    map image's walls; None = <MAP_DIR>/<NAME>/<NAME>_hits.npz if it exists, False = always the image.
    Returns walls (n, 2), (free mask, res, origin), the hits prefix used (or None)."""
    map_dir, name = os.path.split(os.path.normpath(map_path))
    walls, free, res, org = walls_from_map(map_dir, name)
    if hits is None and os.path.exists(os.path.join(map_dir, name, name + '_hits.npz')):
        hits = os.path.join(map_dir, name, name)  # raw SLAM wall hits saved next to the map: fit better than the cleaned image
    if hits:
        h = np.load(hits + '_hits.npz')
        iy, ix = np.where(h['hits'] >= min_hits)
        walls = np.stack([h['origin'][0] + (ix + 0.5) * float(h['res']), h['origin'][1] + (iy + 0.5) * float(h['res'])], 1)
    return walls, (free, res, org), (hits or None)


def load_inputs(a):
    """map walls (raw SLAM hits if available), scans, wheel speed and steering from a bag; shared with loc_reference.py."""
    import bagdec
    walls, (free, res, org), a.hits = load_walls(a.map, a.hits, a.min_hits)
    d = np.load(a.npz); st, scans = d['scan_t'], d['scans']
    core = np.array([(m['stamp'], m['speed']) for _, m in bagdec.read(a.bag, '/sensors/core')])
    ack = np.array([(m['stamp'], m['steer']) for _, m in bagdec.read(a.bag, '/ackermann_cmd')])
    t_rel = st - st[0]
    idx = np.where((t_rel >= a.t0) & (t_rel <= a.t1))[0]
    v_all = np.interp(st, core[:, 0], core[:, 1]) * a.speed_scale
    moving = np.where(v_all[idx] > 0.3)[0]
    idx = idx[moving[0]:] if len(moving) else idx
    return dict(walls=walls, free=(free, res, org), st=st, scans=scans, idx=idx, v=v_all,
                amin=float(d['amin']), ainc=float(d['ainc']),
                steer_at=lambda tt: float(np.interp(tt - a.steer_lag, ack[:, 0], ack[:, 1])))


def add_common_args(ap):
    ap.add_argument('map'); ap.add_argument('npz'); ap.add_argument('bag'); ap.add_argument('out')
    ap.add_argument('--t0', type=float, default=0.0); ap.add_argument('--t1', type=float, default=1e9)
    ap.add_argument('--hits', default=None, help='SLAM prefix: use its raw wall hits as the map (default <MAP_DIR>/<NAME>/<NAME>_hits.npz if present)')
    ap.add_argument('--min_hits', type=int, default=8)
    ap.add_argument('--steer_lag', type=float, default=0.15, help='steering command -> yaw rate delay (s), 12/07 SLAM fit')
    ap.add_argument('--speed_scale', type=float, default=1 / 2950, help='ERPM -> real m/s (12/07 SLAM: 2953 ERPM per m/s)')


def main():
    ap = argparse.ArgumentParser()
    add_common_args(ap)
    ap.add_argument("--use_k", action="store_true", help="estimate a speed scale (true / wheel speed); made the 12/07 bags worse")
    ap.add_argument('--init_pose', type=float, nargs=3, default=None, metavar=('X', 'Y', 'YAW'),
                    help='rough start pose (map frame); the first scan is searched around it instead of the whole map')
    ap.add_argument('--init_win', type=float, nargs=2, default=(1.0, 0.5), metavar=('DXY', 'DTH'), help='search window around --init_pose (m, rad)')
    ap.add_argument('--raceline', default=None, help='racing line csv for the wrong-lock check (default <MAP>/<NAME>_raceline.csv)')
    ap.add_argument('--no_reloc', action='store_true', help='no racing-line wrong-lock check / line search')
    a = ap.parse_args()
    D = load_inputs(a)
    st, scans = D['st'], D['scans']
    L = RobustLocalizer(D['walls'], D['amin'], D['ainc'], scans.shape[1], free=D['free'], use_k=a.use_k)
    if a.init_pose is not None:
        L.init_near(a.init_pose, *a.init_win)
    name = os.path.basename(os.path.normpath(a.map))
    rl = a.raceline or os.path.join(a.map, f'{name}_raceline.csv')
    if not a.no_reloc and os.path.exists(rl):
        r = np.loadtxt(rl, delimiter=';', comments='#')
        L.set_track(r[:, 1], r[:, 2], r[:, 3])
    out, tt = [], []
    for i in D['idx']:
        v = float(D['v'][i]); steer = D['steer_at'](st[i])
        t0 = time.perf_counter()
        pose, q = L.step_scan(st[i], scans[i], v, steer)
        tt.append(time.perf_counter() - t0)
        lg = L.last
        out.append([st[i] + L.T, *pose, q, float(lg['accepted']), lg['inlier'], lg['rms'], v, {'track': 0, 'wide': 1, 'global': 2, 'near': 3, 'reloc': 4}[lg['mode']],
                    lg.get('dxy', 0.0), lg.get('dth', 0.0), lg.get('sd_xy', 0.0), lg.get('sd_th', 0.0),
                    lg.get('k', 1.0), lg.get('inlier_pred', lg['inlier']), lg.get('sd_along', 0.0)])
    out = np.array(out)
    np.save(a.out + '_filt.npy', out)
    acc = out[:, 5] > 0
    print(f'{len(out)} scans, accepted {100 * acc.mean():.1f}%, inlier median {np.median(out[:, 6]):.2f}, '
          f'time per scan median {1e3 * np.median(tt):.1f} ms p99 {1e3 * np.percentile(tt, 99):.1f} ms, re-localized {L.n_reloc}x')


if __name__ == '__main__':
    main()
