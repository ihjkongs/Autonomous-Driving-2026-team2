"""Everything the car does per LiDAR scan, without ROS: localize on the map, build the policy observation, run the
policy, turn its action into a drive command. The ROS node (f1tenth_stack/race_node.py) only moves messages in
and out, so this class can be checked offline on bags and closed-loop in the simulator (racing/car_sim_test.py).

Inputs                                      Output per scan
  on_core(t, erpm)      VESC /sensors/core     steering angle (rad) and VESC speed command for /drive
  on_steer(t, steer)    /ackermann_cmd         (+ pose, localization quality, real target speed, compute time)
  on_scan(stamp, ranges, amin, ainc)  /scan

Speeds: the policy was trained on real speed (m/s). The VESC turns a speed command c into c * cmd_erpm_gain ERPM,
and the car moves erpm_per_mps ERPM per m/s (2950, measured), so command = real speed * 2950 / 3350.
The wheel speed fed to the localizer and the observation is ERPM / 2950.
Pure numpy + scipy (+ cv2 for the map image).
"""
import os
import sys
import time
from collections import deque

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'mapping'))
from racing.obs import Raceline, make_obs, LIDAR_MAX, History  # noqa: E402
from racing.numpy_policy import NumpyPolicy  # noqa: E402
from loc_filter import RobustLocalizer, load_walls  # noqa: E402

N_OBS_BEAMS = 1080  # the simulator's scan (the car's has 1081 beams over the same 270 deg)


class CarDriver:
    def __init__(self, map_path, policy_path, raceline_path=None, hits=None, start_pose=None, start_s=None,
                 init_win=(1.0, 0.5), max_steer=0.48, v_min=1.0, v_max=8.5, v_limit=None,
                 erpm_per_mps=2950.0, cmd_erpm_gain=3350.0, steer_lag=0.15, lidar_x=0.13, tinc=1.7e-5, beam_step=3, reloc=True,
                 lost_stop_time=0.0, log=print, loc_opts=None, res_q_off=None, res_hold=1.0,
                 alt_hits=None, sel_tau=0.25, sel_margin=0.05, sel_hold=0.1):
        """map_path: <MAP_DIR>/<NAME>. hits: see loc_filter.load_walls (None = <NAME>_hits.npz if present).
        start_pose (x, y, yaw) or start_s (m along the racing line): rough start, the first scan is searched within
        init_win (m, rad) around it; neither = search the whole map (can flip 180 deg in a straight corridor).
        v_limit: cap on the real target speed (m/s) for first tests; None = the policy's full range.
        lost_stop_time: stop when the localization quality stays below 0.1 this long (s); 0 = never.
        res_q_off: drive the BC part alone (residual off) while the localization quality is below this and for res_hold s
        after it is back (12/10 W1207c: the PPO residual steers harder on a wrong pose); None = residual always on.
        alt_hits: other wall sets (SLAM prefixes, or 'image' = the cleaned map image) for map selection: one localizer
        per wall set runs on every scan, the output follows the one whose quality (EMA, sel_tau s) is higher by
        sel_margin for sel_hold s (the quality drops on walls that do not match the course). None = one localizer."""
        name = os.path.basename(os.path.normpath(map_path))
        self.line = Raceline(raceline_path or os.path.join(map_path, f'{name}_raceline.csv'))
        self.policy = NumpyPolicy(policy_path)
        self.walls, self.free, self.hits = load_walls(map_path, hits)
        self.wall_sets = [(self.walls, self.hits)]
        for h in alt_hits or []:
            w, _, hp = load_walls(map_path, False if h == 'image' else h)
            self.wall_sets.append((w, hp or 'image'))
        self.sel_tau, self.sel_margin, self.sel_hold = sel_tau, sel_margin, sel_hold
        self.locs, self.sel, self.q_ema, self.sel_since, self.n_switch = [], 0, None, None, 0
        self.max_steer, self.v_min, self.v_max, self.v_limit = max_steer, v_min, v_max, v_limit
        self.erpm_per_mps, self.cmd_erpm_gain, self.steer_lag = erpm_per_mps, cmd_erpm_gain, steer_lag
        self.lidar_x, self.tinc, self.lost_stop_time, self.log = lidar_x, tinc, lost_stop_time, log
        self.reloc = reloc
        self.loc_opts = dict(loc_opts or {})  # extra RobustLocalizer arguments (e.g. fast_track=False)
        self.beam_step = beam_step  # localizer uses every beam_step-th beam (3: 360 of 1081); larger = faster
        if start_pose is None and start_s is not None:
            j = int(np.argmin(np.abs((self.line.s - start_s + self.line.length / 2) % self.line.length - self.line.length / 2)))
            start_pose = (self.line.x[j], self.line.y[j], self.line.psi[j])
        self.start_pose, self.init_win = start_pose, init_win
        self.loc = None
        self.v = 0.0                              # wheel speed, m/s
        self.steer_hist = deque(maxlen=400)       # (t, steering command actually sent to the car)
        self.prev_action = np.zeros(2, np.float32)
        self.hist = History()  # recent actions, wheel speeds, pose yaw rates (v8 observation; older policies ignore it)
        self.t_scan = None
        self.i_line = None
        self.enabled = False
        self.low_q_since = None
        self.res_q_off, self.res_hold, self.res_off_until = res_q_off, res_hold, -np.inf
        self.last = {}

    # --- inputs ---
    def on_core(self, t, erpm):
        self.v = float(erpm) / self.erpm_per_mps

    def on_steer(self, t, steer):
        self.steer_hist.append((float(t), float(steer)))

    def steer_at(self, t):
        if not self.steer_hist:
            return 0.0
        h = np.array(self.steer_hist)
        return float(np.interp(t, h[:, 0], h[:, 1]))

    def set_enabled(self, on):
        """start / stop driving. Starting resets the policy's previous action as at the start of a sim episode."""
        if on and not self.enabled:
            self.prev_action = np.zeros(2, np.float32); self.low_q_since = None
            self.hist.reset()
        self.enabled = bool(on)

    def init_near(self, pose, win=None):
        """re-localize around a rough pose (e.g. RViz 2D Pose Estimate)."""
        self.start_pose = tuple(pose)
        for L in self.locs:
            L.init_near(pose, *(win or self.init_win))
        self.i_line = None

    def _make_localizer(self, amin, ainc, n):
        for walls, _ in self.wall_sets:
            self.locs.append(self._new_localizer(walls, amin, ainc, n))
        self.loc = self.locs[self.sel]
        self.q_ema = np.zeros(len(self.locs))

    def _new_localizer(self, walls, amin, ainc, n):
        loc = RobustLocalizer(walls, amin, ainc, n, free=self.free, lidar_x=self.lidar_x, tinc=self.tinc,
                              beam_step=self.beam_step, **self.loc_opts)
        if self.reloc:  # wrong-lock check and re-localization along the racing line
            loc.set_track(self.line.x, self.line.y, self.line.psi)
        if self.start_pose is not None:
            loc.init_near(self.start_pose, *self.init_win)
        return loc

    # --- per scan ---
    def on_scan(self, stamp, ranges, amin, ainc):
        """stamp: scan start time (header stamp). Returns (steering angle rad, VESC speed command)."""
        t0 = time.perf_counter()
        ranges = np.asarray(ranges, np.float32)
        if self.loc is None:
            self._make_localizer(amin, ainc, len(ranges))
        steer_prev = self.steer_at(stamp - self.steer_lag)  # as in loc_filter's bag runs (12/07 fit)
        out = [L.step_scan(stamp, ranges, self.v, steer_prev) for L in self.locs]
        if len(out) > 1:  # map selection: follow the wall set whose localizer keeps a clearly higher quality
            dt_s = stamp - self.t_scan if self.t_scan is not None else 0.025
            a = min(1.0, dt_s / self.sel_tau)
            self.q_ema = (1 - a) * self.q_ema + a * np.array([q_ for _, q_ in out])
            j = int(np.argmax(self.q_ema))
            if j != self.sel and self.q_ema[j] > self.q_ema[self.sel] + self.sel_margin:
                self.sel_since = stamp if self.sel_since is None else self.sel_since
                if stamp - self.sel_since >= self.sel_hold:
                    self.sel, self.sel_since, self.n_switch = j, None, self.n_switch + 1
                    self.loc = self.locs[j]
                    self.log(f'[race] map -> {self.wall_sets[j][1]} (quality {self.q_ema.round(2).tolist()})')
            else:
                self.sel_since = None
        (x, y, yaw), q = out[self.sel]
        t_loc = time.perf_counter() - t0
        self.i_line = self.line.nearest(x, y, self.i_line)
        scan = ranges[:N_OBS_BEAMS].copy()
        scan[~np.isfinite(scan) | (scan < 0.02)] = LIDAR_MAX  # no return / error codes read as far, like the sim's max range
        dt = stamp - self.t_scan if self.t_scan is not None else 0.025
        self.t_scan = stamp
        self.hist.update(yaw, self.v, dt)
        obs = make_obs(scan, x, y, yaw, self.v, self.prev_action, self.line, self.i_line, q, hist=self.hist)
        a_bc, a_full = self.policy.parts(obs)
        if self.res_q_off is not None and q < self.res_q_off:
            self.res_off_until = stamp + self.res_hold
        res_on = stamp >= self.res_off_until
        a = np.clip(a_full if res_on else a_bc, -1, 1).astype(np.float32)
        steer = float(a[0]) * self.max_steer
        v_real = (float(a[1]) + 1) / 2 * (self.v_max - self.v_min) + self.v_min
        if self.v_limit is not None and v_real > self.v_limit:
            v_real = self.v_limit
            a[1] = 2 * (v_real - self.v_min) / (self.v_max - self.v_min) - 1
        # long loss of localization: stop (optional)
        stop_lost = False
        if self.lost_stop_time > 0:
            if q < 0.1:
                self.low_q_since = stamp if self.low_q_since is None else self.low_q_since
                stop_lost = stamp - self.low_q_since > self.lost_stop_time
            else:
                self.low_q_since = None
        if not self.enabled or stop_lost:
            steer, v_real = 0.0, 0.0
        else:
            self.prev_action = a  # what was commanded, as in the simulator
        self.hist.push_action(self.prev_action)
        cmd = v_real * self.erpm_per_mps / self.cmd_erpm_gain
        e, epsi = self.line.frenet(x, y, yaw, self.i_line)
        self.last = dict(x=x, y=y, yaw=yaw, quality=q, s=float(self.line.s[self.i_line]), lat_err=e, v_wheel=self.v,
                         v_target=v_real, steer=steer, cmd=cmd, mode=self.loc.last.get('mode', ''), stop_lost=stop_lost, res_on=res_on, map_sel=self.sel,
                         t_loc=t_loc, t_total=time.perf_counter() - t0)
        return steer, cmd
