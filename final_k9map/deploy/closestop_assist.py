"""Close-range stop for the real-car agent node (final_k9map L-D). No ROS import: preflight tests this file without ROS.

The rule is final_k9map/overlay/files/src/f1tenth/mzK_closestop.CloseStop, loaded from that file so the car and the 2-car sim
(mzK_opp stop='lidar') run the same code. Only the bumper differs: real car 0.22 m ahead of the LiDAR (tacar_scans README),
sim 0.13 m (gym), so GAP is the same bumper-to-object distance on both.

CloseStopAssist has the LeftTurnAssist interface the unchanged agent_node already calls right after
target_speed = min(speed, speed_limit):  update(obs, steer, target_speed, now) -> (steer, target_speed), .blocked, .state, .reset().
While .blocked the node resets the speed limiter and commands 0 m/s; on release the limiter ramps up again (max_acceleration).
Inputs: obs = the node's 1080-beam scan_to_observation of the newest scan, steer = the model steering, speed for the engage gate =
the speed limiter's last command (the node has no odometry), as in the bag replay.
"""
import importlib.util
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RULE_FILE = ROOT / 'final_k9map/overlay/files/src/f1tenth/mzK_closestop.py'
REAL_CAR = dict(bumper=0.22, fov_deg=50.)   # 60 -> 50 deg: hairpin side wall at 51-60 deg (review/field_20261216/FALSE_STOP.md)


SCAN_FIX_MAX = 60   # of 1081 rays. With more invalid rays the scan is left as it is and the node rejects it as before


def repair_ranges(ranges, range_min, limit=SCAN_FIX_MAX):
    """Rays below range_min are LiDAR error codes, not distances: 0.004 m on 1-33 rays per scan next to another car (two-car bag
    2026-12-16 17:51, review/field_20261216/R17F_2CAR.md). The unchanged node rejects such a scan and disarms the drive until l is
    pressed again. Up to `limit` of them are replaced by the nearest valid ray in angle (the shorter range on a tie).
    Returns (ranges as float64 array, number of invalid rays, repaired?). NaN is not touched (the node still rejects it)."""
    r = np.array(ranges, dtype=np.float64)
    bad = r < float(range_min)
    n = int(bad.sum())
    if n == 0 or n > limit:
        return r, n, False
    good = np.flatnonzero(~bad & ~np.isnan(r))
    if len(good) == 0:
        return r, n, False
    idx = np.flatnonzero(bad); pos = np.searchsorted(good, idx)
    left = good[np.clip(pos - 1, 0, len(good) - 1)]; right = good[np.clip(pos, 0, len(good) - 1)]
    dl = np.where(pos > 0, idx - left, np.inf); dr = np.where(pos < len(good), right - idx, np.inf)
    r[idx] = np.where(dl < dr, r[left], np.where(dr < dl, r[right], np.minimum(r[left], r[right])))
    return r, n, True


def load_rule():
    spec = importlib.util.spec_from_file_location('mzK_closestop_deploy', str(RULE_FILE))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


class CloseStopAssist:
    steer = 0.
    speed = 0.

    def __init__(self, speed_source, **over):
        self.CS = load_rule(); self.over = dict(REAL_CAR, **over); self.speed_source = speed_source
        self.cs = self.CS.CloseStop(**self.over); self.state = 'idle'; self.n_engage = 0; self.last_event = None

    @property
    def params(self):
        return dict(self.cs.p)

    @property
    def blocked(self):
        return self.state == 'blocked_close'

    def reset(self):
        self.n_engage += self.cs.n_engage
        self.cs = self.CS.CloseStop(**self.over); self.state = 'idle'

    def update(self, observation, steer, speed, now):
        v_prev = float(self.speed_source())
        was = self.cs.active
        active = self.cs.update(observation, v_prev, float(steer))
        if active and not was: self.last_event = dict(t=now, v_prev=v_prev, steer=float(steer), hits=self.cs.hits(observation, float(steer)))
        self.state = 'blocked_close' if active else 'idle'
        return steer, speed

    def engagements(self):
        return self.n_engage + self.cs.n_engage
