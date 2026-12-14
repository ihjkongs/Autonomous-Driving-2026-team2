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
  --- added 12/09 (v8; policies trained on the 88 entries above read only those, see NumpyPolicy) ---
  [88:94]  racing-line points 6, 7, 8 m ahead, (x, y) in the car frame (m)
  [94:98]  planned speed 4, 5, 6, 8 m ahead / 8 (braking from 8 m/s starts ~6 m before a hairpin)
  [98:102] racing-line curvature 4, 5, 6, 8 m ahead (1/m)
  [102:110] the 4 actions before the previous one (t-2 .. t-5, normalized steer, speed)
  [110:114] wheel speed at the 4 steps before (t-1 .. t-4) / 8
  [114:119] yaw rate from the estimated pose, t .. t-4 (rad/s / 4, clipped to +-6 rad/s): the car has no IMU,
           so both the simulator and the car difference the localizer's yaw between steps
  The history lets the policy see how this car answers its commands (delay, steering and grip scale).
"""
from collections import deque

import numpy as np

N_SECTORS = 54
LIDAR_MAX = 10.0
V_SCALE = 8.0
AHEAD_PTS = np.arange(1, 11) * 0.5
AHEAD_V = np.array([0.0, 1.0, 2.0, 3.0])
AHEAD_PTS2 = np.array([6.0, 7.0, 8.0])
AHEAD_V2 = np.array([4.0, 5.0, 6.0, 8.0])
N_HIST = 4
OBS_DIM_V1 = N_SECTORS + 1 + 2 + 2 + 2 * len(AHEAD_PTS) + 2 * len(AHEAD_V) + 1
OBS_DIM = OBS_DIM_V1 + 2 * len(AHEAD_PTS2) + 2 * len(AHEAD_V2) + 2 * N_HIST + N_HIST + (N_HIST + 1)
W_MAX = 6.0


class History:
    """recent actions, wheel speeds and pose yaw rates for the observation. Per step, in this order:
    push_action(the action just commanded, = the next obs's previous action), then the obs is built with
    update(estimated yaw, wheel speed, dt) first."""

    def __init__(self, n=N_HIST):
        self.n = n
        self.reset()

    def reset(self):
        n = self.n
        self.acts = deque([np.zeros(2, np.float32)] * (n + 1), maxlen=n + 1)  # t-1 .. t-n-1, newest first
        self.speeds = deque([0.0] * (n + 1), maxlen=n + 1)                     # t .. t-n
        self.rates = deque([0.0] * (n + 1), maxlen=n + 1)                      # t .. t-n
        self.yaw = None

    def push_action(self, a):
        self.acts.appendleft(np.asarray(a, np.float32).copy())

    def update(self, yaw, speed, dt):
        w = 0.0
        if self.yaw is not None and dt > 1e-4:
            w = float(np.clip(((yaw - self.yaw + np.pi) % (2 * np.pi) - np.pi) / dt, -W_MAX, W_MAX))
        self.yaw = float(yaw)
        self.rates.appendleft(w); self.speeds.appendleft(float(speed))

    def features(self):
        acts = np.concatenate(list(self.acts)[1:self.n + 1])
        return np.concatenate([acts, np.array(list(self.speeds)[1:self.n + 1]) / V_SCALE, np.array(self.rates) / 4.0])


# --- LiDAR-only observation (12/12, no localizer): the student sees the scan, its own speed and actions only ---
N_FINE = 108      # current scan: min over 10 beams (2.5 deg)
N_LAG_SECT = 54   # the scan LIDAR_LAG steps ago, coarse: motion relative to the walls
LIDAR_LAG = 4     # steps (100 ms)
OBS_DIM_LIDAR = N_FINE + N_LAG_SECT + 1 + 2 + 2 * N_HIST + N_HIST


def lidar_fine(scan, n=N_FINE):
    scan = np.nan_to_num(np.asarray(scan, float)[:1080], nan=LIDAR_MAX, posinf=LIDAR_MAX)
    return np.clip(scan, 0.0, LIDAR_MAX).reshape(n, -1).min(1) / LIDAR_MAX


class LidarObs:
    """builds the LiDAR-only observation; call reset() at the start, build() once per step (after hist.update)."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.lag = deque(maxlen=LIDAR_LAG + 1)

    def build(self, scan, speed, prev_action, hist):
        coarse = lidar_sectors(scan)
        if not self.lag:
            self.lag.extend([coarse] * (LIDAR_LAG + 1))
        self.lag.append(coarse)
        acts = np.concatenate(list(hist.acts)[1:hist.n + 1])
        speeds = np.array(list(hist.speeds)[1:hist.n + 1]) / V_SCALE
        return np.concatenate([lidar_fine(scan), self.lag[0], [speed / V_SCALE], prev_action, acts, speeds]).astype(np.float32)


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


def make_obs(scan, x, y, yaw, speed, prev_action, line, i, quality=1.0, hist=None):
    """i: nearest line index for (x, y); quality: localization quality 0..1. hist: History, already updated for this
    step (None: the 88-entry v1 observation)."""
    e, epsi = line.frenet(x, y, yaw, i)
    k = lambda d: (i + int(round(d / line.ds))) % line.n
    c, s = np.cos(yaw), np.sin(yaw)
    pts = []
    for d in AHEAD_PTS:
        j = k(d); dx, dy = line.x[j] - x, line.y[j] - y
        pts += [c * dx + s * dy, -s * dx + c * dy]
    vs = [line.v[k(d)] / V_SCALE for d in AHEAD_V]
    ks = [line.kappa[k(d)] for d in AHEAD_V]
    o = [lidar_sectors(scan), [speed / V_SCALE], prev_action, [e, epsi], pts, vs, ks, [quality]]
    if hist is not None:
        pts2 = []
        for d in AHEAD_PTS2:
            j = k(d); dx, dy = line.x[j] - x, line.y[j] - y
            pts2 += [c * dx + s * dy, -s * dx + c * dy]
        o += [pts2, [line.v[k(d)] / V_SCALE for d in AHEAD_V2], [line.kappa[k(d)] for d in AHEAD_V2], hist.features()]
    return np.concatenate(o).astype(np.float32)
