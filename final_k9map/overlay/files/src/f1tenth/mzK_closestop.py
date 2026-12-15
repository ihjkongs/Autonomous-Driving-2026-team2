"""Close-range stop rule (final_k9map PLAN 1.2; pure numpy, no ROS / gym). The SAME class is used by the 2-car sim harness
(mzK_opp.drive_opp stop='lidar') and by the node copy in final_k9map/deploy/ (L-D), so sim and car apply one rule.

Input per LiDAR frame: the newest 1080 ranges at the policy's beam angles (linspace(-2.35, 2.35, 1080) rad = gym fov 4.7 and the
node's scan_to_observation; metres; no-return = large value) and the speed command of the previous
step (m/s, the node's limited command; the sim passes the ego speed, which the gym ramps like the node's limiter). LiDAR frame x forward, y left; front bumper BUMPER m ahead
of the LiDAR: sim 0.13 m (default; hj_lidar_following_guard_v2: gym lidar_pos_offset 0.155, half length 0.285), real car about
0.22 m (tacar_scans README) -> the node copy passes bumper=0.22 so GAP means the same bumper-to-object distance on both.
  box    = beams with |angle| <= FOV whose arc length along the averaged steering arc (kappa = tan(steer)/wheelbase about the rear
           axle, xr m behind the LiDAR; straight when kappa_gain 0) is within BUMPER + GAP and whose distance from the arc <= HALF_W
  hit    = at least MIN_BEAMS beams in the box (range > 0.02 m)
  engage = hit on FRAMES consecutive frames AND speed <= VMAX
  while engaged: output stop (command 0); release after RELEASE consecutive frames without a hit.
Defaults (2026-12-16 00:05 KST, laptop bag replay tools/closestop_bag_replay.py, review/closestop_replay_20261216.md; no driving sim):
  straight box 0.8 m / 0.20 / 5 beams (PLAN draft) and straight 0.5 m / 0.15 / 8 beams both stopped the K9 car in Q-track corners
  (straight 0.5 m: 43 short stops in the 12/14 220304 solo drive at 1.4-2.7 m/s, wall 0.33-0.48 m ahead of the bumper);
  the box bent along the steering arc with VMAX 2.0: 0 short stops while moving in 6 K9 bags (12/14-12/15, 948 s recorded); only long stops with the wall
  0.03-0.11 m away remain (they look like the car resting on a wall after a crash). TA car (tacar_scans, parked): back at 0.5 m
  bumper gap -> stop; back 1 m, +-0.3 m, 45 deg, side, front 1 m -> no stop.
  The student speed output floor is 1.1 m/s, so behind a stopped car it creeps; this rule is what stops it (from <= 2 m/s:
  braking 0.25 m + 3 frames 0.15 m < GAP). It does not prevent contact when the car closes in at speed.
"""
import math

import numpy as np

DEFAULT = dict(gap=0.5, half_w=0.15, bumper=0.13, min_beams=8, frames=3, release=8, vmax=2.0, fov_deg=60., kappa_gain=1., xr=0.32,
               wheelbase=0.33, steer_avg=4)
ANG = np.linspace(-2.35, 2.35, 1080)
_COS = np.cos(ANG); _SIN = np.sin(ANG)


class CloseStop:
    def __init__(self, **over):
        self.p = dict(DEFAULT, **over); self.run = 0; self.clear = 0; self.active = False; self.n_engage = 0; self.n_frames = 0
        self.fov = np.abs(ANG) <= math.radians(self.p['fov_deg']); self.sh = []

    def box(self, scan, steer=0.):
        """beams inside the stop box. kappa_gain 0: straight box ahead. kappa_gain > 0: the box bends along the arc of the (averaged)
        steering command, kappa = kappa_gain * tan(steer) / wheelbase about the rear axle (xr m behind the LiDAR); arc length from the
        LiDAR <= bumper + gap, distance from the arc <= half_w."""
        r = np.asarray(scan, np.float64)[-1080:]; x = r * _COS; y = r * _SIN; p = self.p
        ok = self.fov & (r > .02)
        kap = p['kappa_gain'] * math.tan(steer) / p['wheelbase']
        if abs(kap) < 1e-3: return ok & (x > 0) & (x <= p['bumper'] + p['gap']) & (np.abs(y) <= p['half_w'])
        R = 1. / kap; X = x + p['xr']
        dev = np.abs(np.hypot(X, y - R) - abs(R))
        phi = np.arctan2(X, (R - y) * np.sign(R)); s = abs(R) * phi - p['xr']
        return ok & (s > 0) & (s <= p['bumper'] + p['gap']) & (dev <= p['half_w'])

    def hits(self, scan, steer=0.):
        return int(self.box(scan, steer).sum())

    def update(self, scan, v_prev, steer=0.):
        p = self.p; self.sh.append(float(steer)); del self.sh[:-int(p['steer_avg'])]
        hit = self.hits(scan, float(np.mean(self.sh))) >= p['min_beams']
        self.run = self.run + 1 if hit else 0
        if self.active:
            self.clear = 0 if hit else self.clear + 1
            if self.clear >= p['release']: self.active = False
        elif self.run >= p['frames'] and v_prev <= p['vmax']:
            self.active = True; self.clear = 0; self.n_engage += 1
        self.n_frames += int(self.active)
        return self.active
