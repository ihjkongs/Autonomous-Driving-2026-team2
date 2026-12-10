"""Localization error model for the sim, fitted to the on-car localizer (tools/mapping/loc_filter.py) on the
12/07 bags (limit6 6 min, limit8 2.4 min), measured against offline references (loc_reference.py, loc_eval.py).

Two kinds of episodes:
  good map  (the map matches the course; 12/07 bags with a map that includes the 12/07 walls)
    - wobble: along 0.05 m (correlated ~0.2 s), lateral 0.025 m (~0.5 s), heading 0.02 rad (~0.1 s)
    - glitches: 1-3 per minute, 0.1-0.45 s, 0.4-0.8 m mostly along the track
    - quality ~0.75 normally (0.66-0.82), ~0.5 during a glitch
  stale map (part of the course changed since the map was made: 12/07 bags with the 12/01 map)
    - the same 2-3 places every lap: the estimate slides 0.7-3 m (along the track, then also sideways, up to
      0.6 rad) for 0.3-4.5 s, then snaps back. Quality 0.15-0.55 there (max ~0.7)
    - about once per 5 minutes it is lost completely (10-18 m, up to ~20 s) with quality ~0.1
Per episode: 15 % no localization error, otherwise good (50 %) or stale (50 %), with a level in U(0.5, 1.5).
The error is (along, lateral, heading) in the car frame. Pure numpy.
"""
import numpy as np


class LocError:
    WOBBLE = ((0.05, 0.2), (0.025, 0.5), (0.02, 0.1))   # (sd, correlation time s): along, lateral, heading
    WHITE = (0.01, 0.005, 0.005)
    Q_NORMAL = (0.76, 0.06)                              # mean, sd
    GLITCH_RATE = 3.0 / 60                               # 1/s
    GLITCH_DUR = (0.12, 0.6, 0.5)                        # lognormal median, sigma, cap (s)
    GLITCH_OFF = (0.45, 0.12, 0.05)                      # along, lateral (m), heading (rad) sd
    STALE_ZONES = (1, 3)                                 # zones per lap (same every lap)
    STALE_LEN = (1.5, 8.0)                               # m of track
    STALE_MAG = (0.6, 3.0)                               # m
    STALE_TAIL = (0.3, 2.0)                              # s after leaving the zone
    STALE_Q = (0.15, 0.6)                                # per-zone mean quality
    LOST_RATE = {'good': 1 / 900, 'stale': 1 / 300}      # 1/s
    LOST_DUR = (1.0, 8.0)

    def __init__(self, rng, level=1.0, kind='good', track_length=None):
        self.rng, self.L_track = rng, track_length
        self.reset(level, kind)

    def reset(self, level=None, kind=None):
        r = self.rng
        if level is not None:
            self.level = level
        if kind is not None:
            self.kind = kind
        self.e = np.zeros(3)
        self.mode, self.t_left, self.t_in = 'track', 0.0, 0.0
        self.off = np.zeros(3); self.q_ev = 0.5; self.cur = np.zeros(3)
        self.zones = []
        if self.kind == 'stale' and self.level > 0 and self.L_track:
            for _ in range(int(r.integers(self.STALE_ZONES[0], self.STALE_ZONES[1] + 1))):
                m = r.uniform(*self.STALE_MAG) * min(self.level, 1.2)
                self.zones.append(dict(s0=r.uniform(0, self.L_track), len=r.uniform(*self.STALE_LEN),
                                       off=np.array([r.choice([-1, 1]) * m * r.uniform(0.7, 1.0), r.choice([-1, 1]) * m * r.uniform(0, 1),
                                                     r.choice([-1, 1]) * 0.2 * m * r.uniform(0, 1)]),
                                       tail=r.uniform(*self.STALE_TAIL), q=r.uniform(*self.STALE_Q)))
        self.quality = 1.0

    def force(self, mode, dur, off, q):
        """start a fault now (videos / tests): mode 'glitch' | 'stale' | 'lost'."""
        self.mode, self.t_left, self.t_in, self.off, self.q_ev = mode, dur, 0.0, np.array(off, float), q

    def _in_zone(self, s):
        for z in self.zones:
            if (s - z['s0']) % self.L_track < z['len']:
                return z
        return None

    def step(self, v, yaw_rate, dt, s=0.0):
        """advance one scan (s: track position, m); returns error (along, lateral, heading) and quality."""
        r, L = self.rng, self.level
        if L <= 0 and self.mode == 'track':  # no localization error, but the quality still reads like the real localizer's
            return np.zeros(3), float(np.clip(r.normal(*self.Q_NORMAL), 0.3, 0.95))
        for j, (sd, tau) in enumerate(self.WOBBLE):
            a = np.exp(-dt / tau)
            self.e[j] = a * self.e[j] + np.sqrt(1 - a * a) * L * sd * r.standard_normal()
        z = self._in_zone(s) if self.zones else None
        if self.mode == 'track':
            if r.random() < self.LOST_RATE[self.kind] * L * dt:
                self.force('lost', r.uniform(*self.LOST_DUR),
                           [r.choice([-1, 1]) * r.uniform(3, 12), 3 * r.standard_normal(), r.uniform(-np.pi, np.pi)],
                           float(np.clip(0.12 + 0.06 * r.standard_normal(), 0.02, 0.3)))
            elif z is not None:
                self.force('stale', z['tail'], z['off'] * r.uniform(0.8, 1.2), z['q']); self.zone = z
            elif r.random() < self.GLITCH_RATE * L * dt:
                med, sig, cap = self.GLITCH_DUR
                self.force('glitch', min(cap, med * np.exp(sig * r.standard_normal())),
                           np.array(self.GLITCH_OFF) * L * r.standard_normal(3), float(np.clip(r.normal(0.5, 0.15), 0.1, 0.9)))
        target = np.zeros(3)
        if self.mode != 'track':
            self.t_in += dt
            target = self.off
            if self.mode == 'stale' and z is not None:
                self.t_left = max(self.t_left, self.zone['tail'])  # stays wrong while inside the zone, then the tail
            else:
                self.t_left -= dt
            q = float(np.clip(self.q_ev + 0.08 * r.standard_normal(), 0.02, 0.95))
            if self.t_left <= 0:
                self.mode = 'track'
        if self.mode == 'track':
            q = float(np.clip(r.normal(*self.Q_NORMAL), 0.3, 0.95))
            target = np.zeros(3)
        # the estimate slides into a stale/lost error (~0.3 s) and snaps back when matching recovers
        tau = {'stale': 0.3, 'lost': 0.05, 'glitch': 0.03}.get(self.mode, 0.0)
        self.cur = target if tau == 0.0 else self.cur + (target - self.cur) * min(1.0, dt / tau)
        self.quality = q
        err = self.e + self.cur + L * np.array(self.WHITE) * r.standard_normal(3)
        return err, q
