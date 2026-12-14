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

obs_mode 'lidar' (12/13): LiDAR-only policies (racing/obs.py LidarObs, trained with racing/env.py obs_mode='lidar'):
no map, no localizer, no racing line. Per scan: scan + wheel speed + own previous actions -> policy -> command.
gate (12/14, LiDAR path only): racing/opp_gate.py; while a moving car is seen ahead the head-to-head policy
(gate_policy) drives instead, with a speed cap from the car's range and a stop closer than gate_d_stop.
"""
import os
import sys
import threading
import time
from collections import deque

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'mapping'))
from racing.obs import Raceline, make_obs, LIDAR_MAX, History, LidarObs, OBS_DIM_LIDAR  # noqa: E402
from racing.numpy_policy import NumpyPolicy  # noqa: E402
from racing.opp_gate import OppGate  # noqa: E402
from loc_filter import RobustLocalizer, load_walls  # noqa: E402

N_OBS_BEAMS = 1080  # the simulator's scan (the car's has 1081 beams over the same 270 deg)


class CarDriver:
    def __init__(self, map_path, policy_path, raceline_path=None, hits=None, start_pose=None, start_s=None,
                 init_win=(1.0, 0.5), max_steer=0.48, v_min=1.0, v_max=8.5, v_limit=None,
                 erpm_per_mps=2950.0, cmd_erpm_gain=3350.0, steer_lag=0.15, lidar_x=0.13, tinc=1.7e-5, beam_step=3, reloc=True,
                 lost_stop_time=0.0, log=print, loc_opts=None, res_q_off=None, res_hold=1.0,
                 alt_hits=None, sel_tau=0.25, sel_margin=0.05, sel_hold=0.1, obs_mode='pose', gate_policy=None,
                 gate_opts=None):
        """map_path: <MAP_DIR>/<NAME>. hits: see loc_filter.load_walls (None = <NAME>_hits.npz if present).
        start_pose (x, y, yaw) or start_s (m along the racing line): rough start, the first scan is searched within
        init_win (m, rad) around it; neither = search the whole map (can flip 180 deg in a straight corridor).
        v_limit: cap on the real target speed (m/s) for first tests; None = the policy's full range.
        lost_stop_time: stop when the localization quality stays below 0.1 this long (s); 0 = never.
        res_q_off: drive the BC part alone (residual off) while the localization quality is below this and for res_hold s
        after it is back (12/10 W1207c: the PPO residual steers harder on a wrong pose); None = residual always on.
        alt_hits: other wall sets (SLAM prefixes, or 'image' = the cleaned map image) for map selection: one localizer
        per wall set runs on every scan, the output follows the one whose quality (EMA, sel_tau s) is higher by
        sel_margin for sel_hold s (the quality drops on walls that do not match the course). None = one localizer.
        obs_mode: 'pose' (map + localizer + racing line) or 'lidar' (LidarObs policy; map_path, raceline, hits and
        the localizer settings are not used).
        gate_policy (LiDAR path only): path of the head-to-head policy; given = the other-car gate is on
        (racing/opp_gate.py, gate_opts: OppGate arguments, e.g. d_stop=0 to switch the stop off)."""
        if obs_mode not in ('pose', 'lidar'):
            raise ValueError(f'obs_mode must be pose or lidar, not {obs_mode}')
        self.obs_mode = obs_mode
        self._init_args = (map_path, policy_path)  # to build the same localizer in a separate process (start_loc_process)
        self._init_kw = dict(raceline_path=raceline_path, hits=hits, start_pose=start_pose, start_s=start_s, init_win=init_win,
                             max_steer=max_steer, v_min=v_min, v_max=v_max, v_limit=v_limit, erpm_per_mps=erpm_per_mps,
                             cmd_erpm_gain=cmd_erpm_gain, steer_lag=steer_lag, lidar_x=lidar_x, tinc=tinc, beam_step=beam_step,
                             reloc=reloc, lost_stop_time=lost_stop_time, loc_opts=loc_opts, res_q_off=res_q_off, res_hold=res_hold,
                             alt_hits=alt_hits, sel_tau=sel_tau, sel_margin=sel_margin, sel_hold=sel_hold, obs_mode=obs_mode,
                             gate_policy=gate_policy, gate_opts=gate_opts)
        self.policy = NumpyPolicy(policy_path)
        self.lidar_obs = LidarObs() if obs_mode == 'lidar' else None
        if obs_mode == 'lidar':
            want = OBS_DIM_LIDAR
            if len(self.policy.mean) != want:
                raise ValueError(f'{policy_path} takes {len(self.policy.mean)} inputs, a LiDAR-only policy takes {want}')
            self.line, self.walls, self.free, self.hits, alt_hits = None, None, None, None, None
        self.gate = self.gate_pol = None
        if gate_policy:
            if obs_mode != 'lidar':
                raise ValueError('the other-car gate needs obs_mode lidar')
            self.gate_pol = NumpyPolicy(gate_policy)
            if len(self.gate_pol.mean) != OBS_DIM_LIDAR:
                raise ValueError(f'{gate_policy} takes {len(self.gate_pol.mean)} inputs, a LiDAR-only policy takes {OBS_DIM_LIDAR}')
            self.gate = OppGate(v_min=v_min, v_max=v_max, **dict(gate_opts or {}))
        if obs_mode != 'lidar':  # 12/14: was `else:` of `if gate_policy:`, so lidar without the gate loaded the map
            name = os.path.basename(os.path.normpath(map_path))
            self.line = Raceline(raceline_path or os.path.join(map_path, f'{name}_raceline.csv'))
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
        if start_pose is None and start_s is not None and self.line is not None:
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
        # localize() / act() split (12/12, Jetson): the localizer may run in its own thread; act() then uses the newest
        # localizer pose, carried forward to this scan with the wheel speed and the filter's yaw rate
        self.loc_state = None   # (time of the pose, x, y, yaw, quality, yaw rate, mode, compute s)
        self.t_loc_prev = None
        self.loc_lock = threading.Lock()
        self.loc_T = None       # scan duration of the localizer (pose time = scan start + loc_T)
        self.loc_conn = self.loc_proc = None   # localizer process (start_loc_process)

    # --- inputs ---
    def on_core(self, t, erpm):
        self.v = float(erpm) / self.erpm_per_mps

    def on_steer(self, t, steer):
        self.steer_hist.append((float(t), float(steer)))

    def steer_at(self, t):
        h = list(self.steer_hist)  # one C-level copy: safe while the other thread appends
        if not h:
            return 0.0
        h = np.array(h)
        return float(np.interp(t, h[:, 0], h[:, 1]))

    def set_enabled(self, on):
        """start / stop driving. Starting resets the policy's previous action as at the start of a sim episode."""
        if on and not self.enabled:
            self.prev_action = np.zeros(2, np.float32); self.low_q_since = None
            self.hist.reset()
            if self.lidar_obs is not None:  # as at the start of a sim episode: the lagged scan starts as the current one
                self.lidar_obs.reset()
            if self.gate is not None:
                self.gate.reset()
        self.enabled = bool(on)

    def init_near(self, pose, win=None):
        """re-localize around a rough pose (e.g. RViz 2D Pose Estimate)."""
        self.start_pose = tuple(pose)
        if self.loc_conn is not None:
            self.loc_conn.send(('init', tuple(pose), win))
        with self.loc_lock:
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
        """stamp: scan start time (header stamp). Returns (steering angle rad, VESC speed command).
        Localizes on this scan, then acts on it (one thread)."""
        t0 = time.perf_counter()
        if self.obs_mode == 'lidar':
            return self.act(stamp, ranges, t0=t0)
        self.localize(stamp, ranges, amin, ainc)
        return self.act(stamp, ranges, t0=t0)

    def localize(self, stamp, ranges, amin, ainc):
        """localizer step on one scan (the heavy part); sets self.loc_state. Thread-safe against act()."""
        t0 = time.perf_counter()
        ranges = np.asarray(ranges, np.float32)
        with self.loc_lock:
            self._localize(stamp, ranges, amin, ainc, t0)

    def _localize(self, stamp, ranges, amin, ainc, t0):
        if self.loc is None:
            self._make_localizer(amin, ainc, len(ranges))
        steer_prev = self.steer_at(stamp - self.steer_lag)  # as in loc_filter's bag runs (12/07 fit)
        out = [L.step_scan(stamp, ranges, self.v, steer_prev) for L in self.locs]
        if len(out) > 1:  # map selection: follow the wall set whose localizer keeps a clearly higher quality
            dt_s = stamp - self.t_loc_prev if self.t_loc_prev is not None else 0.025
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
        self.t_loc_prev = stamp
        L = self.locs[self.sel]
        self.loc_T = L.T
        self.loc_state = (stamp + L.T, x, y, yaw, q, L.w, L.last.get('mode', ''), time.perf_counter() - t0)

    # --- localizer in its own process (no GIL contention with act(); Jetson) ---
    def start_loc_process(self):
        """run the localizer in a child process; then call submit_scan() per scan and act() reads its newest result."""
        import multiprocessing as mp
        ctx = mp.get_context('spawn')
        self.loc_conn, child = ctx.Pipe()
        self.loc_proc = ctx.Process(target=_loc_process_main, args=(child, self._init_args, self._init_kw), daemon=True)
        self.loc_proc.start()
        self.loc_n, self.loc_tsum, self.loc_tmax = 0, 0.0, 0.0
        # one scan in flight at a time (a full pipe would block the scan callback); the newest scan that came in
        # meanwhile goes out as soon as the result is back (receiver thread: mostly waiting in recv, without the GIL)
        self._tx_lock, self._in_flight, self._pending = threading.Lock(), False, None
        threading.Thread(target=self._loc_rx, daemon=True).start()

    def submit_scan(self, stamp, ranges, amin, ainc):
        """hand a scan to the localizer process (it works on the newest one; older waiting ones are dropped)."""
        m = ('scan', float(stamp), np.asarray(ranges, np.float32), float(amin), float(ainc), self.v, list(self.steer_hist)[-60:])
        with self._tx_lock:
            if self._in_flight:
                self._pending = m
                return
            self._in_flight = True
        self.loc_conn.send(m)

    def _loc_rx(self):
        while True:
            try:
                m = self.loc_conn.recv()
            except (EOFError, OSError):
                self.log('[race] localizer process ended')
                return
            if m[0] == 'state':
                self.loc_state, self.loc_T, self.sel = m[1], m[2], m[3]
                self.loc_n += 1; self.loc_tsum += m[1][7]; self.loc_tmax = max(self.loc_tmax, m[1][7])
            elif m[0] == 'log':
                self.log(m[1])
                continue
            elif m[0] == 'error':
                self.log('[race] localizer process: ' + m[1])
            with self._tx_lock:  # 'state' or 'error' ends the scan in flight
                nxt, self._pending = self._pending, None
                self._in_flight = nxt is not None
            if nxt is not None:
                self.loc_conn.send(nxt)

    def poll_loc(self):
        """results arrive through the receiver thread; kept for callers that poll."""
        return self.loc_state

    def act(self, stamp, ranges, t0=None):
        """observation + policy + command for this scan, from the newest localizer pose (carried forward to the end
        of this scan when it comes from an earlier one). Returns (steering angle rad, VESC speed command)."""
        t0 = time.perf_counter() if t0 is None else t0
        if self.obs_mode == 'lidar':
            return self._act_lidar(stamp, ranges, t0)
        st = self.loc_state
        if st is None or self.loc_T is None:  # not localized yet (async start-up): stand still
            self.last = dict(x=0.0, y=0.0, yaw=0.0, quality=0.0, s=0.0, lat_err=0.0, v_wheel=self.v, v_target=0.0, steer=0.0,
                             cmd=0.0, mode='wait', stop_lost=False, res_on=False, map_sel=self.sel, t_loc=0.0, loc_age=0.0,
                             t_total=time.perf_counter() - t0)
            return 0.0, 0.0
        t_pose, x, y, yaw, q, w_loc, mode, t_loc = st
        age = stamp + self.loc_T - t_pose
        if age > 1e-4:  # dead-reckon from the localizer pose to the end of this scan
            th = yaw + 0.5 * w_loc * age
            x, y, yaw = x + self.v * age * np.cos(th), y + self.v * age * np.sin(th), yaw + w_loc * age
        ranges = np.asarray(ranges, np.float32)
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
                         v_target=v_real, steer=steer, cmd=cmd, mode=mode, stop_lost=stop_lost, res_on=res_on, map_sel=self.sel,
                         t_loc=t_loc, loc_age=max(age, 0.0), t_total=time.perf_counter() - t0)
        return steer, cmd


    def _act_lidar(self, stamp, ranges, t0):
        """LiDAR-only policy step, in the order of racing/env.py (obs_mode='lidar'): the history gets this step's wheel
        speed, the observation is built from this scan, the action goes out and into the history."""
        ranges = np.asarray(ranges, np.float32)
        scan = ranges[:N_OBS_BEAMS].copy()
        scan[~np.isfinite(scan) | (scan < 0.02)] = LIDAR_MAX  # as in the pose path
        dt = stamp - self.t_scan if self.t_scan is not None else 0.025
        self.t_scan = stamp
        self.hist.update(0.0, self.v, dt)  # yaw unused: LidarObs reads only the actions and wheel speeds
        obs = self.lidar_obs.build(scan, self.v, self.prev_action, self.hist)
        use, dcap, stop = False, None, False
        if self.gate is not None:  # detection on the raw scan (no return = nan), as in the bag checks
            raw = ranges[:N_OBS_BEAMS].astype(float)
            raw[~np.isfinite(raw) | (raw < 0.02)] = np.nan
            use, dcap = self.gate.decide(raw, self.v, stamp)
        a_bc, a_full = (self.gate_pol if use else self.policy).parts(obs)  # one policy per scan
        a = np.clip(a_full, -1, 1).astype(np.float32)
        if self.gate is not None:
            a, stop = self.gate.limit(a, dcap)
        steer = float(a[0]) * self.max_steer
        v_real = (float(a[1]) + 1) / 2 * (self.v_max - self.v_min) + self.v_min
        if self.v_limit is not None and v_real > self.v_limit:
            v_real = self.v_limit
            a[1] = 2 * (v_real - self.v_min) / (self.v_max - self.v_min) - 1
        if stop:
            v_real = 0.0  # below the policy's 1 m/s floor; the action (and the next previous action) shows -1
        if not self.enabled:
            steer, v_real = 0.0, 0.0
        else:
            self.prev_action = a  # what was commanded, as in the simulator
        self.hist.push_action(self.prev_action)
        cmd = v_real * self.erpm_per_mps / self.cmd_erpm_gain
        self.last = dict(x=0.0, y=0.0, yaw=0.0, quality=1.0, s=0.0, lat_err=0.0, v_wheel=self.v, v_target=v_real, steer=steer,
                         cmd=cmd, mode='lidar', stop_lost=False, res_on=True, map_sel=0, t_loc=0.0, loc_age=0.0,
                         t_total=time.perf_counter() - t0, obs=obs, action=a,
                         gate_use=use, gate_d=dcap, gate_stop=stop, gate=dict(self.gate.last) if self.gate is not None else None)
        return steer, cmd


def _loc_process_main(conn, args, kw):
    """localizer process: a CarDriver of its own (same settings) that only localizes. Each loop takes every message
    waiting, keeps the newest scan, localizes on it and sends the result back."""
    for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
        os.environ.setdefault(k, '1')
    drv = CarDriver(*args, log=lambda s: conn.send(('log', s)), **kw)
    slow = float(os.environ.get('LOC_SLOW_TEST', 1.0))
    while True:
        try:
            m = conn.recv()
        except EOFError:
            return
        latest = None
        while True:
            if m[0] == 'stop':
                return
            if m[0] == 'init':
                drv.init_near(m[1], m[2])
            elif m[0] == 'scan':
                latest = m
            if not conn.poll():
                break
            m = conn.recv()
        if latest is None:
            continue
        _, stamp, ranges, amin, ainc, v, steer_hist = latest
        drv.v = v
        drv.steer_hist.clear(); drv.steer_hist.extend(steer_hist)
        try:
            t0 = time.perf_counter()
            drv.localize(stamp, ranges, amin, ainc)
            if slow > 1:  # racing/async_bench.py --slow: pretend to be a slower computer
                t1 = time.perf_counter() + (slow - 1) * (time.perf_counter() - t0)
                while time.perf_counter() < t1:
                    pass
                drv.loc_state = drv.loc_state[:7] + (time.perf_counter() - t0,)
        except Exception as e:  # keep going on the next scan; the driver keeps the last pose
            conn.send(('error', repr(e)))
            continue
        conn.send(('state', drv.loc_state, float(drv.loc_T), drv.sel))
