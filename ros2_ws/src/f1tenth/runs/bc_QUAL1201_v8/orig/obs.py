"""Observation for the racing policy: LiDAR + speed + previous action + racing-line features
from the (estimated) pose. Pure numpy, so the car node can import the same code.

Layout (OBS_DIM = 88):
  [0:54]   LiDAR, 1080 beams min-pooled into 54 sectors, clipped to 10 m, / 10
  [54]     speed / 8
  [55:57]  previous action (normalized steer, normalized speed)
  [57]     lateral error to the racing line (m, left +)
  [58]     heading error (rad, line heading - car heading)
  [59:79]  10 racing-line points 0.5..5.0 m ahead, (x, y) in the car frame (m)
  [79:83]  planned speed 0, 1, 2, 3 m ahead / 8
  [83:87]  racing-line curvature 0, 1, 2, 3 m ahead (1/m)
  [87]     localization quality 0..1 (the localizer's; 1 = good match, ~0 = dead-reckoning or lost)
"""
import numpy as np

N_SECTORS = 54
LIDAR_MAX = 10.0
V_SCALE = 8.0
AHEAD_PTS = np.arange(1, 11) * 0.5
AHEAD_V = np.array([0.0, 1.0, 2.0, 3.0])
OBS_DIM = N_SECTORS + 1 + 2 + 2 + 2 * len(AHEAD_PTS) + 2 * len(AHEAD_V) + 1


class Raceline:
    """closed racing line in simulator csv format (s; x; y; psi; kappa; vx; ax)."""

    def __init__(self, path):
        r = np.loadtxt(path, delimiter=';', comments='#')
        self.s, self.x, self.y, self.psi, self.kappa, self.v = r[:, 0], r[:, 1], r[:, 2], r[:, 3], r[:, 4], r[:, 5]
        seg = np.hypot(np.diff(np.r_[self.x, self.x[0]]), np.diff(np.r_[self.y, self.y[0]]))
        self.length = float(self.s[-1] + seg[-1])
        self.ds = float(np.mean(seg))
        self.n = len(self.s)
        self.xy = np.stack([self.x, self.y], 1)

    def nearest(self, x, y, hint=None, window=60):
        """index of the closest line point; searches near hint when given (fast, avoids jumps)."""
        if hint is None:
            return int(np.argmin((self.x - x) ** 2 + (self.y - y) ** 2))
        idx = (hint + np.arange(-window, window + 1)) % self.n
        d2 = (self.x[idx] - x) ** 2 + (self.y[idx] - y) ** 2
        j = int(np.argmin(d2))
        if d2[j] > 1.5 ** 2:  # far from the line near the hint (the pose jumped): search the whole line
            return int(np.argmin((self.x - x) ** 2 + (self.y - y) ** 2))
        return int(idx[j])

    def frenet(self, x, y, yaw, i):
        """lateral error (left +) and heading error at line index i."""
        e = -np.sin(self.psi[i]) * (x - self.x[i]) + np.cos(self.psi[i]) * (y - self.y[i])
        epsi = (self.psi[i] - yaw + np.pi) % (2 * np.pi) - np.pi
        return float(e), float(epsi)


def lidar_sectors(scan):
    scan = np.nan_to_num(np.asarray(scan, float)[:1080], nan=LIDAR_MAX, posinf=LIDAR_MAX)
    scan = np.clip(scan, 0.0, LIDAR_MAX)
    return scan.reshape(N_SECTORS, -1).min(1) / LIDAR_MAX


def make_obs(scan, x, y, yaw, speed, prev_action, line, i, quality=1.0):
    """i: nearest line index for (x, y); quality: localization quality 0..1."""
    e, epsi = line.frenet(x, y, yaw, i)
    k = lambda d: (i + int(round(d / line.ds))) % line.n
    c, s = np.cos(yaw), np.sin(yaw)
    pts = []
    for d in AHEAD_PTS:
        j = k(d); dx, dy = line.x[j] - x, line.y[j] - y
        pts += [c * dx + s * dy, -s * dx + c * dy]
    vs = [line.v[k(d)] / V_SCALE for d in AHEAD_V]
    ks = [line.kappa[k(d)] for d in AHEAD_V]
    return np.concatenate([lidar_sectors(scan), [speed / V_SCALE], prev_action, [e, epsi], pts, vs, ks, [quality]]).astype(np.float32)
