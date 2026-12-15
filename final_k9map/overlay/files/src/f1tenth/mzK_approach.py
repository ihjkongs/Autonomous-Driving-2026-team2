"""Approach slow-down for a car-shaped object ahead (final_k9map, user 2026-12-16 07:3x KST: "노드에 차 모양 검출(폭·빔 수·여러 프레임
확인) 기반 사전 감속을 넣어 서 있는 차 앞에서 2m/s 이하로 낮춘 뒤 근접 정지가 세우게"). Pure numpy, no ROS / gym, the same frame
conventions as mzK_closestop.CloseStop, so the 2-car sim (mzK_slow.py), the laptop bag replay (tools/approach_bag_replay.py) and,
only after the user's approval, a node copy use one rule. NOT wired into deploy/ (2026-12-16: the user approves deploy changes separately).

Input per LiDAR frame: the newest 1080 ranges at linspace(-2.35, 2.35, 1080) rad (policy beams; metres; no-return = large value), the
ego speed (sim) or last limited command (node), and the policy steering. LiDAR frame x forward, y left; bumper BUMPER m ahead of the
LiDAR (sim 0.13, real car 0.22 as CloseStop).
  path      : arc of the averaged steering command (kappa = kappa_gain * tan(steer) / wheelbase about the rear axle, xr m behind the LiDAR)
  cluster   : consecutive beams inside +-FOV with |r_i - r_i-1| <= JUMP + JUMP_K * r (both valid: 0.05 < r < RMAX)
  car-like  : a cluster with at least one beam on the path (arc length from the bumper in (0, REACH], distance from the arc <= CORRIDOR),
              chord width WMIN..WMAX, at least MIN_BEAMS beams, and free space behind BOTH edges: of the ISO_N beams beyond each
              edge at least ISO_K are no-return or ISO m farther than the edge beam (a car stands apart; a wall, a wall bulge or the
              floor seen while braking is wide or attached)
  detection : the nearest car-like cluster, d = its smallest arc length from the bumper among its path beams
  engage    : detections on FRAMES consecutive frames whose d moves by <= DTOL (+ v * 2 frames)
  cap       : while engaged, speed command <= sqrt(V_FLOOR^2 + 2 * A_DEC * max(0, d - D_STOP)); after the detection is lost the last d
              (minus v * dt) is kept HOLD frames, then the cap is released. The cap never raises the command and never stops the car:
              the final stop stays the CloseStop rule (it engages at <= 2.0 m/s inside its gap).
Numbers (2026-12-16 07:5x laptop, before any sim): TA car rear face 0.18-0.32 m wide (tacar_scans), 0.44 x 0.19 m body (hj_tacar);
B closes in on standing cars at 2.7-4.5 m/s (W012) -> from 4.5 m/s with A_DEC 3: 3.0 m + D_STOP 1.0 m + 3 frames -> REACH 5.0 m.
"""
import math

import numpy as np

DEFAULT = dict(bumper=0.13, xr=0.32, wheelbase=0.33, kappa_gain=1., steer_avg=4, fov_deg=60., rmax=9.0,
               corridor=0.25, reach=5.0, jump=0.15, jump_k=0.03, iso=0.30, iso_n=3, iso_k=2,
               wmin=0.10, wmax=0.50, min_beams=4, frames=3, dtol=0.35, hold=8,
               v_floor=1.5, a_dec=3.0, d_stop=1.0, arcs_extra=(), corr_k=0.0, iso_sides=2)
ANG = np.linspace(-2.35, 2.35, 1080)
_COS = np.cos(ANG); _SIN = np.sin(ANG)


class ApproachSlow:
    def __init__(self, **over):
        bad = set(over) - set(DEFAULT)
        if bad: raise ValueError('unknown ApproachSlow keys %s' % sorted(bad))
        self.p = dict(DEFAULT, **over); self.sh = []; self.run = 0; self.lost = 0; self.dlast = None; self.active = False
        self.n_engage = 0; self.n_frames = 0; self.events = []; self.cur = None; self.last = None
        self.idx = np.nonzero(np.abs(ANG) <= math.radians(self.p['fov_deg']))[0]

    def arc(self, x, y, steer):
        """arc length from the LiDAR along the steering arc and distance from the arc (CloseStop.box geometry)."""
        p = self.p; kap = p['kappa_gain'] * math.tan(steer) / p['wheelbase']
        if abs(kap) < 1e-3: return x, np.abs(y)
        R = 1. / kap; X = x + p['xr']
        dev = np.abs(np.hypot(X, y - R) - abs(R))
        phi = np.arctan2(X, (R - y) * np.sign(R)); return abs(R) * phi - p['xr'], dev

    def detect(self, scan, steer=0.):
        """nearest car-like cluster on the path: (d from the bumper, info) or None."""
        p = self.p; r = np.asarray(scan, np.float64)[-1080:]
        valid = (r > .05) & (r < p['rmax'])
        ix = self.idx; rr = r[ix]; vv = valid[ix]; x = rr * _COS[ix]; y = rr * _SIN[ix]
        s, dev = self.arc(x, y, steer); sb = s - p['bumper']
        cand = vv & (sb > 0) & (sb <= p['reach']) & (dev <= p['corridor'] + p['corr_k'] * np.maximum(sb, 0.))
        for st2 in p['arcs_extra']:   # W014b: also the corridor of a fixed steering (e.g. 0 = straight ahead); distance along that arc
            s2, dev2 = self.arc(x, y, float(st2)); sb2 = s2 - p['bumper']
            c2 = vv & (sb2 > 0) & (sb2 <= p['reach']) & (dev2 <= p['corridor'] + p['corr_k'] * np.maximum(sb2, 0.))
            sb = np.where(cand, sb, np.where(c2, sb2, sb)); cand = cand | c2
        if not cand.any(): return None
        lo = np.minimum(rr[1:], rr[:-1])
        brk = (np.abs(np.diff(rr)) > p['jump'] + p['jump_k'] * lo) | ~vv[1:] | ~vv[:-1]
        st = np.r_[0, np.nonzero(brk)[0] + 1]; en = np.r_[st[1:] - 1, len(rr) - 1]
        best = None
        for a, b in zip(st, en):
            if not vv[a] or not cand[a:b + 1].any() or b - a + 1 < p['min_beams']: continue
            w = math.hypot(x[b] - x[a], y[b] - y[a])
            if w < p['wmin'] or w > p['wmax']: continue
            if self._free(r, valid, ix[a], -1) + self._free(r, valid, ix[b], 1) < p['iso_sides']: continue   # W014b: iso_sides 1 = either side
            d = float(sb[a:b + 1][cand[a:b + 1]].min())
            if best is None or d < best[0]:
                best = (d, dict(n=int(b - a + 1), w=round(w, 3), r=round(float(rr[a:b + 1].min()), 3),
                                ang=round(math.degrees(float(ANG[ix[(a + b) // 2]])), 1)))
        return best

    def _free(self, r, valid, i0, step):
        p = self.p; k = 0
        for j in range(1, int(p['iso_n']) + 1):
            q = i0 + step * j
            if q < 0 or q >= len(r) or not valid[q] or r[q] >= r[i0] + p['iso']: k += 1
        return k >= p['iso_k']

    def update(self, scan, v_prev, steer=0., t=None):
        """one frame -> speed cap (m/s; inf when not engaged)."""
        p = self.p; self.sh.append(float(steer)); del self.sh[:-int(p['steer_avg'])]
        det = self.detect(scan, float(np.mean(self.sh))); self.last = det; v = max(0., float(v_prev))
        if det is not None:
            d = det[0]
            self.run = self.run + 1 if (self.dlast is not None and self.lost == 0 and abs(d - self.dlast) <= p['dtol'] + 2 * .025 * v) else 1
            self.dlast = d; self.lost = 0
        else:
            self.run = 0; self.lost += 1
            if self.dlast is not None: self.dlast -= .025 * v
        if not self.active and self.run >= p['frames']:
            self.active = True; self.n_engage += 1
            self.cur = dict(t=None if t is None else round(t, 2), v=round(v, 2), d=round(det[0], 2), frames=0, cap_min=99., **det[1])
        if self.active and det is None and self.lost > p['hold']:
            self.active = False; self.dlast = None
            if self.cur is not None: self.events.append(self.cur); self.cur = None
        if not self.active: return math.inf
        cap = math.sqrt(p['v_floor'] ** 2 + 2. * p['a_dec'] * max(0., (self.dlast if self.dlast is not None else 0.) - p['d_stop']))
        self.n_frames += 1
        if self.cur is not None: self.cur['frames'] += 1; self.cur['cap_min'] = round(min(self.cur['cap_min'], cap), 2)
        return cap

    def close(self):
        if self.cur is not None: self.events.append(self.cur); self.cur = None
        return self.events
