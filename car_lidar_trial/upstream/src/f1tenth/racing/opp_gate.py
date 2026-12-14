"""Other-car gate for the LiDAR-only car path (12/14, P1; sim study: runs/h2h/gate/, docs/xcheck/2026-12-13_h2h-opponent-improve).

Per scan:
  1. detect a car ahead in the scan: in the forward cone (+-half_deg), the scan is cut where the range jumps by more
     than `jump`; a segment closer than d, 0.08-0.75 m wide, with both neighbours farther by more than `jump`, is a
     candidate (the nearest one is kept).
  2. accept it only after P scans in a row, and only when it moves forward on its own: v_obj = mean(own speed x
     cos(bearing)) - (range drop over `win` scans) / time > vthr. Real bags (no other car on the track) showed wall
     variants as candidates, all closing at our own speed; this check removes them (383 -> 20 frames in 214k scans).
     Once accepted, the same object (range step < 0.5 m) stays accepted while it is seen.
  3. while a car is accepted, and for `hold` s after, the head-to-head policy drives instead of the solo one.
  4. speed cap from the range: v <= sqrt(2 a_cap (range - d0)); after the car drops out of view the cap stays for
     `mem` s on range - distance driven (mem_rel: - (own speed - the car's measured speed) x time); a car seen in
     this scan closer than d_stop: command 0 m/s (stop). 12/14 (real bags): the remembered range alone never stops
     the car (stop_seen; a wall edge accepted for 4 scans had stopped it at 3.5 m/s through the memory), and
     candidates closer than dmin are ignored (0.1-0.2 m returns at ~1 m/s). Sim (192 races): the three changes cost
     4 (stop_seen), 7 (mem_rel), 3 (dmin 0.5) wins; the car uses stop_seen and dmin 0.3, not mem_rel.
  5. ramp (m/s^2, 0 = off): the cap never asks for more than `ramp` of braking below the current speed per scan
     (meant against hard braking mid-corner on the car; sim: neutral, ramp 8 = 157 vs 152 and held-out 132 vs 132).

Pure numpy. The simulator study's reference implementation is runs/h2h/gate/gate_exp.py (Gate, spec
'acc:6:40:it0650>r850_2100:3.0:1.0:3:30:0.08:1.2:20:0.02:1.0:4:v2bd'); runs/h2h/p1/gate_parity.py checks this file against it.
Differences on the car: hold and mem are in seconds (the sim counts 25 ms steps), the detector sees the real scan
(the sim added 0.02 m noise to its clean scan), own speed is the wheel speed.
"""
from collections import deque

import numpy as np

BEAM = np.radians(270) / 1080   # rad per beam (the car: 0.25 deg; beam 540 points straight ahead)


def car_ahead(scan, dmax=6.0, half_deg=30.0, jump=0.35, wmin=0.08, wmax=0.75, dmin=0.5):
    """(range m, bearing deg, width m) of the nearest car-like segment in the forward cone, or None.
    scan: 1080 ranges, beam 540 straight ahead; no return = nan/inf."""
    c = 540
    h = int(half_deg / 0.25)
    r = np.nan_to_num(np.asarray(scan, float)[c - h - 40:c + h + 40], nan=30.0, posinf=30.0)
    cut = np.flatnonzero(np.abs(np.diff(r)) > jump) + 1
    seg = np.split(np.arange(len(r)), cut)
    best = None
    for j in range(1, len(seg) - 1):
        s = seg[j]
        mid = s[len(s) // 2]
        if abs(mid - (h + 40)) > h:
            continue
        rm = float(np.median(r[s]))
        if rm > dmax or rm < dmin:
            continue
        w = len(s) * BEAM * rm
        if not (wmin <= w <= wmax):
            continue
        if r[seg[j - 1][-1]] > rm + jump and r[seg[j + 1][0]] > rm + jump:
            if best is None or rm < best[0]:
                best = (rm, (mid - (h + 40)) * 0.25, w)
    return best


class MoveCheck:
    """accept a candidate only when it moves forward on its own (see the module text)."""

    def __init__(self, win=4, vthr=1.0):
        self.h = deque(maxlen=win + 1)
        self.vthr = vthr
        self.ok = False
        self.vobj = None

    def reset(self):
        self.h.clear(); self.ok = False; self.vobj = None

    def update(self, det, v, t):
        """det: (range, bearing deg) or None; v: own speed m/s (>= 0); t: time s. True = an accepted moving object."""
        if det is None:
            self.h.clear(); self.ok = False
            return False
        if self.h and abs(det[0] - self.h[-1][1]) > 0.5:  # another object
            self.h.clear(); self.ok = False
        self.h.append((t, det[0], det[1], v))
        if not self.ok and len(self.h) == self.h.maxlen:
            T = self.h[-1][0] - self.h[0][0]
            vown = float(np.mean([x[3] * np.cos(np.radians(x[2])) for x in self.h]))
            self.vobj = vown - (self.h[0][1] - self.h[-1][1]) / max(T, 1e-3)
            self.ok = self.vobj > self.vthr
        return self.ok


class OppGate:
    """decide() once per scan, then limit() on the chosen policy's action."""

    def __init__(self, d=6.0, hold=1.0, a_cap=3.0, d0=1.0, P=3, half_deg=30.0, wmin=0.08, d_stop=1.2, mem=0.5,
                 vthr=1.0, win=4, v_min=1.0, v_max=8.5, dmin=0.3, stop_seen=True, mem_rel=False,
                 ramp=0.0):
        self.d, self.hold, self.a_cap, self.d0, self.P = d, hold, a_cap, d0, P
        self.half, self.wmin, self.d_stop, self.mem = half_deg, wmin, d_stop, mem
        self.v_min, self.v_max, self.dmin = v_min, v_max, dmin
        self.stop_seen, self.mem_rel, self.ramp = stop_seen, mem_rel, ramp
        self.mc = MoveCheck(win, vthr)
        self.reset()

    def reset(self):
        self.mc.reset()
        self.run = 0             # scans in a row with a candidate
        self.hold_left = 0.0     # s the head-to-head policy stays on
        self.d_last = None       # range used by the cap memory (m)
        self.mem_left = 0.0      # s the cap memory lasts
        self.vobj_last = 0.0     # measured speed of the remembered car (m/s)
        self.seen = False        # a car accepted in this scan
        self.t_prev = None
        self.v_now, self.dt = 0.0, 0.025
        self.last = dict(cand=None, moving=False, accepted=False, use=False, dcap=None, vobj=None, stop=False, vcap=None)

    def decide(self, scan, v, t):
        """scan: 1080 ranges (beam 540 ahead, no return = nan); v: own speed m/s; t: scan time s.
        Returns (use the head-to-head policy, range for the speed cap or None)."""
        v = max(float(v), 0.0)
        dt = t - self.t_prev if self.t_prev is not None else 0.025
        self.t_prev = t
        self.v_now, self.dt = v, dt
        di = car_ahead(scan, self.d, half_deg=self.half, wmin=self.wmin, dmin=self.dmin)
        self.run = self.run + 1 if di is not None else 0
        moving = self.mc.update(None if di is None else (di[0], di[1]), v, t)
        dd = di[0] if (di is not None and moving and self.run >= self.P) else None
        if dd is not None:
            self.hold_left = self.hold
        else:
            self.hold_left = max(0.0, self.hold_left - dt)
        use = dd is not None or self.hold_left > 1e-6
        self.seen = dd is not None
        if dd is not None:
            dcap, self.d_last, self.mem_left = dd, dd, self.mem
            self.vobj_last = self.mc.vobj if (self.mem_rel and self.mc.vobj is not None) else 0.0
        elif self.mem_left > 1e-6 and self.d_last is not None:
            self.d_last -= (v - self.vobj_last) * dt
            self.mem_left -= dt
            dcap = self.d_last
        else:
            dcap = None
        self.last = dict(cand=di, moving=moving, accepted=dd is not None, use=use, dcap=dcap, vobj=self.mc.vobj,
                         stop=False, vcap=None)
        return use, dcap

    def limit(self, a, dcap):
        """a: normalized action [steer, speed] in [-1, 1] (speed -1 = v_min). Returns (action, stop): stop = command
        0 m/s (closer than d_stop); the action then shows speed -1, as the simulator's previous action did."""
        a = np.array(a, np.float32)
        if dcap is None:
            return a, False
        if self.d_stop > 0 and dcap < self.d_stop and (self.seen or not self.stop_seen):
            a[1] = -1.0
            self.last['stop'] = True
            return a, True
        vcap = float(np.sqrt(2 * self.a_cap * max(dcap - self.d0, 0.0)))
        if self.ramp > 0:
            vcap = max(vcap, self.v_now - self.ramp * self.dt)
        acap = 2 * (vcap - self.v_min) / (self.v_max - self.v_min) - 1
        a[1] = max(-1.0, min(float(a[1]), acap))
        self.last['vcap'] = vcap
        return a, False
