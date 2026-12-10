"""Racing environment around utils/env.py (F1Wrapper): racing-line observation from a noisy pose
estimate, progress reward, privileged expert labels, and per-episode randomization.

Randomized per episode (all switchable through `rand`):
  - steering limit and acceleration limits (F1Wrapper, configs/task/f1tenth.yaml, +-10%)
  - extra action delay 0..max_delay control steps (25 ms each) on top of the gym's 50 ms
  - pose estimate error: constant bias + white noise, and the localizer's failure modes (racing/locnoise.py:
    wobble, dead-reckoning drift with a jump back, rare wrong matches) with its quality value in the observation
  - LiDAR range noise
  - (RAND_V3) wider start pose, a wrong start (the localizer locked onto another part of the track, e.g. the
    look-alike straight of QUAL1201, for 1-8 s until its wrong-lock check moves it) and wrong locks during the run
    (same, 0.5-5 s, mostly with a map that no longer matches the course)
"""
import os, sys
import numpy as np
from collections import deque
from easydict import EasyDict
from ruamel.yaml import YAML

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from utils.env import F1Wrapper
from racing.obs import Raceline, make_obs, OBS_DIM, History
from racing.expert import StanleyExpert
from racing.locnoise import LocError

DEFAULT_RAND = dict(
    max_delay=2,          # extra action delay, control steps (0..2 -> 0..50 ms)
    pose_bias_xy=0.03,    # m, per-episode constant
    pose_bias_yaw=0.01,   # rad
    pose_noise_xy=0.01,   # m, per step (the localization model adds its own wobble)
    pose_noise_yaw=0.005, # rad
    lidar_noise=0.02,     # m
    start_offset=0.15,    # m lateral start offset
    start_yaw=0.10,       # rad
    loc_level=1.0,        # localization failure model scale; per episode 0 (15 %) or U(0.5, 1.5) x this, good or stale map
    wrong_start=0.0,      # probability that the episode starts with the estimate locked onto another part of the track
    wrong_lock_rate=0.0,  # 1/s, wrong locks during the run with a stale map (x 0.15 with a good map)
    start_clear=0.0,      # m, re-draw (smaller) start offsets that put the LiDAR closer than this to a wall
    wrong_map_frame=0.0,  # 1: a wrong lock is a map-frame transform (like the real localizer); 0: a car-frame offset (v3 training)
)
NO_RAND = {k: 0.0 for k in DEFAULT_RAND}
# 12/08 car tests: starts are placed by hand (+-0.4 m, +-20 deg), the start straight of QUAL1201 has a look-alike
# (the localizer can start on it and needs 1-12 s to move), and the localizer's wrong-lock check re-localizes
# with a jump (8 times in 6 min with a stale map, never with a good one)
RAND_V3 = {**DEFAULT_RAND, 'start_offset': 0.4, 'start_yaw': 0.35, 'start_clear': 0.25, 'wrong_start': 0.1,
           'wrong_lock_rate': 1 / 90}
RAND_PRESETS = {'default': DEFAULT_RAND, 'v3': RAND_V3}
RAND_V3B = {**RAND_V3, 'wrong_map_frame': 1.0}  # same, with the realistic wrong-lock model (12/09, see _force_wrong)
RAND_PRESETS['v3b'] = RAND_V3B
# 12/09 localizer (twin hypothesis at the first fix): a look-alike start is fixed at once in 50 of 72 sim starts,
# the rest within 0.3-6 s (one 12 s); the 12/07 limit8 bag 2.2 s after moving off. Wrong starts last 0.5-4 s.
RAND_V4 = {**RAND_V3B, 'wrong_start_lo': 0.5, 'wrong_start_hi': 4.0}
RAND_PRESETS['v4'] = RAND_V4
MIRROR_DS = {'QUAL1201': 31.1}  # m along the line between look-alike straights (only right for s 14-23 <-> 45-54)
# point symmetry: the track looks the same rotated 180 deg about c, for line positions in these ranges (m)
MIRROR = {'QUAL1201': dict(c=(6.51, -1.4208), s=((14.0, 23.0), (45.0, 54.0)))}
PRIV_DIM = 26

# real car's effective full-lock steering vs speed (12/07 SLAM, same table as tools/mapping/raceline_ocp.py).
# The sim's single-track model turns tighter than this while braking in a corner (load transfer), which the
# measurements cannot confirm; the turn penalty keeps the policy inside the measured envelope.
EFF_V = np.array([0.0, 1.3, 2.1, 2.7, 3.5, 4.5, 6.0, 9.0])
EFF_S = np.array([0.48, 0.442, 0.338, 0.311, 0.293, 0.293, 0.293, 0.293])
REAL_WHEELBASE = 0.33


def load_steer_table(name):
    """configs/task/steer_<name>.yaml (e.g. 'v10'): eff_v / eff_s (real effective full-lock steering, for the turn
    penalty) and real_steer_v / real_steer_rad (sim steering command limits)."""
    return dict(YAML().load(open(os.path.join(ROOT, 'configs', 'task', f'steer_{name}.yaml'))))


def real_kappa_max(v, scale=1.0):
    """scale: this episode's steering-limit factor (real_steer_rand), the car being simulated."""
    return np.tan(np.interp(abs(v), EFF_V, EFF_S) * scale) / REAL_WHEELBASE


def parse_pool(spec):
    """'QUAL1201:0.4,QUAL1201S*:0.4,QUAL1201L*:0.2' -> (map names, probabilities): each group's weight is split
    evenly over the installation/maps folders its pattern matches."""
    import fnmatch
    if not spec:
        return None, None
    have = sorted(os.listdir(os.path.join(ROOT, 'installation', 'maps')))
    names, p = [], []
    for part in spec.split(','):
        pat, w = part.rsplit(':', 1)
        hit = [m for m in have if fnmatch.fnmatchcase(m, pat)]
        assert hit, f'no map matches {pat}'
        names += hit; p += [float(w) / len(hit)] * len(hit)
    p = np.array(p); return names, p / p.sum()


def load_args(overrides=None):
    args = EasyDict()
    for f in ('configs/task/f1tenth.yaml', 'configs/task/dynamic.yaml'):
        args.update(EasyDict(YAML().load(open(os.path.join(ROOT, f)))))
    args.seed = 1
    args.update(overrides or {})
    return args


class RaceEnv:
    def __init__(self, map_name='QUAL1201', raceline=None, rand=None, max_steps=2000, sim_rand=True, seed=None,
                 random_start=True, crash_penalty=10.0, turn_penalty=10.0, expert='stanley', expert_kw=None, alat_penalty=0.0,
                 turn_margin=0.0, alat_margin=0.0, map_pool=None, steer_table=None):
        """map_pool: parse_pool() spec; each episode then runs on a map drawn from it (v9: deformed walls). The line,
        the localization model and the look-alike data stay those of map_name; the MPC teacher gets the walls of the
        episode's map (privileged)."""
        self.map = map_name
        self.pool, self.pool_p = parse_pool(map_pool)
        self.cur_map = map_name
        self.line = Raceline(raceline or os.path.join(ROOT, 'installation', 'maps', map_name, f'{map_name}_raceline.csv'))
        over = {'max_episode_steps': max_steps + 10}
        if not sim_rand:
            over.update(real_steer_rand=0.0, real_accel_rand=0.0, real_grip_rand=0.0)
        self.eff_v, self.eff_s = EFF_V, EFF_S  # real steering envelope for the turn penalty
        if steer_table:  # v10: another measured steering table (sim limits, teacher, turn penalty)
            st = load_steer_table(steer_table)
            over.update(real_steer_v=list(st['real_steer_v']), real_steer_rad=list(st['real_steer_rad']))
            self.eff_v, self.eff_s = np.array(st['eff_v'], float), np.array(st['eff_s'], float)
        self.args = load_args(over)
        self.env = F1Wrapper(args=self.args, maps=[map_name] + [m for m in (self.pool or []) if m != map_name])
        self.rand = dict(DEFAULT_RAND if rand is None else rand)
        self.max_steps, self.random_start, self.crash_penalty = max_steps, random_start, crash_penalty
        self.turn_penalty = turn_penalty
        # alat_penalty: per step, x (true |v r| / this episode's grip limit - 1). The sim's tyres are linear: the grip
        # limit only caps the steering angle, and fast steering made yaw-rate overshoots the real tyres would not
        # give (residual PPO v7: lateral accel p99 10.3-11.7, max 15.6 vs a 9.5 +-7% limit)
        self.alat_penalty = alat_penalty
        # margins: the penalties start at ratio 1 + margin (the over_* step counts still use ratio 1)
        self.turn_margin, self.alat_margin = turn_margin, alat_margin
        self.hist = History()
        self.rng = np.random.default_rng(seed)
        self.env._rng = np.random.default_rng(None if seed is None else seed + 7919)  # steering/accel limit scales
        self.expert_kind = expert
        if expert in ('mpc', 'mpcc', 'mppi'):
            # mpc: racing/mpc_expert.py, tracks the line and its speed under the steering/accel limits with the delay
            # mpcc: same model and limits, maximizes progress inside the walls (objective='progress')
            # mppi: racing/mppi_expert.py, sampling-based on the same model
            md = os.path.join(ROOT, 'installation', 'maps', map_name)
            kw = dict(a_acc=self.args.real_a_acc, a_brk=self.args.real_a_brk,
                      v_max=float(self.args.get('real_v_max', self.args.max_speed)))
            if expert == 'mpcc':
                kw.update(objective='progress', wall_margin=0.30, w_e_prog=0.5, a_lat=12.0)
            if expert == 'mppi':
                from racing.mppi_expert import MPPIExpert as Cls
                kw['seed'] = 0 if seed is None else seed
            else:
                from racing.mpc_expert import MPCExpert as Cls
            kw.update(expert_kw or {})
            self.expert = Cls(self.line, os.path.join(md, f'{map_name}_map.png'), os.path.join(md, f'{map_name}_map.yaml'),
                              self.args.real_steer_v, self.args.real_steer_rad, self.args, **kw)
        else:
            self.expert = StanleyExpert(self.line)
        self.loc = LocError(self.rng, 0.0, 'good', track_length=self.line.length)
        self.obs_dim, self.act_dim = OBS_DIM, 2
        self.max_steer, self.vmin, self.vmax = self.args.max_steer, self.args.min_speed, self.args.max_speed

    # --- action scaling ---
    def to_action(self, steer, v):
        return np.array([np.clip(steer / self.max_steer, -1, 1),
                         np.clip((2 * v - self.vmax - self.vmin) / (self.vmax - self.vmin), -1, 1)], np.float32)

    def expert_action(self):
        if self.expert_kind in ('mpc', 'mpcc', 'mppi'):
            ag = self.env._env.unwrapped.sim.agents[0]
            st = ag.state  # [x, y, steer, v, yaw, yaw rate, slip]
            # commands on their way, oldest first: the one in the sim's steering buffer, then the extra-delay queue
            buf = ag.steer_buffer
            first = float(buf[-1]) if len(buf) else float(self.prev_action[0]) * self.max_steer
            pending = [first] + [float(q[0]) * self.max_steer for q in self.queue] if self.expert_kind == 'mpc' else None
            kw = {}
            if pending is not None:
                kw = dict(pending=pending, pending_v=[float((q[1] + 1) / 2 * (self.vmax - self.vmin) + self.vmin) for q in self.queue])
            return self.to_action(*self.expert(self.x, self.y, self.yaw, self.speed, float(self.prev_action[0]) * self.max_steer,
                                               steer_now=float(st[2]), yaw_rate=float(st[5]), slip=float(st[6]), **kw))
        return self.to_action(*self.expert(self.x, self.y, self.yaw, self.speed))

    # --- state ---
    def _read(self, od):
        self.x, self.y, self.yaw = float(od['poses_x'][0]), float(od['poses_y'][0]), float(od['poses_theta'][0])
        self.speed = float(od['linear_vels_x'][0])
        self.yaw_rate = float(od['ang_vels_z'][0])
        self.scan = np.asarray(od['scans'][0])
        self.collision = bool(od['collisions'][0])

    def _obs(self):
        r = self.rand
        (al, la, dth), q = self.loc.step(self.speed, self.yaw_rate, self.args.timestep, s=self.line.s[self.i_true])
        bx, by, byaw = self.x, self.y, self.yaw
        if self.wl is not None:
            if self.loc.mode == 'lost' and len(self.wl) > 2 and self.wl[2]:  # mirror lock: holds only on the look-alike part
                sn = self.line.s[self.i_true]
                if not any(a - 1.0 <= sn <= b + 1.0 for a, b in MIRROR[self.map]['s']) and self.loc.t_left > 1.0:
                    # scans stop matching: the real localizer rejects them, dead-reckons and re-finds itself within ~1 s
                    self.loc.t_left = 1.0; self.loc.q_ev = 0.05
            if self.loc.mode == 'lost':  # the localizer thinks the map is moved: the true pose seen through that transform
                th, t = self.wl[:2]
                bx = np.cos(th) * self.x - np.sin(th) * self.y + t[0]
                by = np.sin(th) * self.x + np.cos(th) * self.y + t[1]
                byaw = self.yaw + th
            else:
                self.wl = None
        c, s = np.cos(byaw), np.sin(byaw)
        ex = bx + c * al - s * la + self.bias[0] + r['pose_noise_xy'] * self.rng.standard_normal()
        ey = by + s * al + c * la + self.bias[1] + r['pose_noise_xy'] * self.rng.standard_normal()
        eyaw = byaw + dth + self.bias[2] + r['pose_noise_yaw'] * self.rng.standard_normal()
        self.est = (ex, ey, eyaw); self.quality = q
        self.i_est = self.line.nearest(ex, ey, self.i_est)
        scan = self.scan + r['lidar_noise'] * self.rng.standard_normal(self.scan.shape)
        self.hist.update(eyaw, self.speed, self.args.timestep)
        return make_obs(scan, ex, ey, eyaw, self.speed, self.prev_action, self.line, self.i_est, q, hist=self.hist)

    def reseed(self, seed):
        """restart the episode random streams (in place: the localization model shares self.rng), so that the next
        reset gives the same episode for every policy (fixed evaluation sets)."""
        self.rng.bit_generator.state = np.random.default_rng(seed).bit_generator.state
        self.env._rng.bit_generator.state = np.random.default_rng(seed + 7919).bit_generator.state

    def reset(self, start_index=None):
        L, r = self.line, self.rand
        if self.pool:
            self.cur_map = self.pool[int(self.rng.choice(len(self.pool), p=self.pool_p))]
            if self.expert_kind in ('mpc', 'mpcc'):
                md = os.path.join(ROOT, 'installation', 'maps', self.cur_map)
                self.expert.set_walls(*self.expert.walls_for(os.path.join(md, f'{self.cur_map}_map.png'),
                                                             os.path.join(md, f'{self.cur_map}_map.yaml')))
        i0 = start_index if start_index is not None else (int(self.rng.integers(L.n)) if self.random_start else 0)
        shrink = 1.0
        for _ in range(8):
            off = r['start_offset'] * shrink * self.rng.uniform(-1, 1)
            pose = [L.x[i0] - np.sin(L.psi[i0]) * off, L.y[i0] + np.cos(L.psi[i0]) * off,
                    L.psi[i0] + r['start_yaw'] * shrink * self.rng.uniform(-1, 1)]
            _, info = self.env.reset(options={'map': self.cur_map, 'poses': np.array([pose])})
            self._read(info['obs_dict'])
            if not r.get('start_clear') or float(np.min(self.scan)) >= r['start_clear']:
                break
            shrink *= 0.6
        self.delay = int(self.rng.integers(0, int(r['max_delay']) + 1))
        self.queue = deque([np.zeros(2, np.float32)] * self.delay)
        self.bias = np.array([r['pose_bias_xy'] * self.rng.standard_normal(), r['pose_bias_xy'] * self.rng.standard_normal(),
                              r['pose_bias_yaw'] * self.rng.standard_normal()])
        lv = r.get('loc_level', 0.0)
        kind = 'stale' if self.rng.random() < 0.5 else 'good'
        self.loc.reset(0.0 if lv <= 0 or self.rng.random() < 0.15 else lv * self.rng.uniform(0.5, 1.5), kind)
        self.loc_steps = {'glitch': 0, 'stale': 0, 'lost': 0}; self.loc_last_bad = -10**9
        self.prev_action = np.zeros(2, np.float32)
        self.hist.reset()
        self.i_true = L.nearest(self.x, self.y); self.i_est = None
        self.wl = None  # map-frame wrong lock (rotation, translation) while active
        self.wrong_start = False
        if r.get('wrong_start', 0.0) > 0 and self.rng.random() < r['wrong_start']:
            dur = self.rng.uniform(r.get('wrong_start_lo', 1.0), r.get('wrong_start_hi', 8.0))
            self._force_wrong(dur, self.rng.uniform(0.05, 0.4)); self.wrong_start = True
        self.expert.reset()
        if self.expert_kind in ('mpc', 'mpcc', 'mppi') and self.expert.priv:  # this episode's limits and delay (privileged)
            self.expert.steer_scale, self.expert.accel_scale = self.env.real_steer_scale, self.env.real_accel_scale
            self.expert.grip_scale = self.env.real_grip_scale
            self.expert.delay = self.expert.base_delay + 0.025 * self.delay
        if self.expert_kind == 'stanley':
            self.expert.delay = 0.05  # straight-line prediction beyond this made the extra-delay cases worse
        self.t, self.progress, self.lap_t0, self.laps = 0, 0.0, 0, []
        self.over_turn_steps = 0; self.over_alat_steps = 0
        return self._obs()

    def _force_wrong(self, dur, q, mirror=None):
        """the localizer locks onto another part of the track until the wrong-lock check moves it back in one jump.
        wrong_map_frame 1 (RAND_V3B, realistic): the error is a map-frame transform, so the estimate follows the
        car's motion along the wrong place (on QUAL1201 half of them are the exact point mirror when the car is on a
        look-alike straight). 0 (RAND_V3, what v3 was trained on): a constant offset in the car frame, which swings
        the estimate around when the car turns (lever arm = the offset, metres)."""
        if self.rand.get('wrong_map_frame', 0.0) > 0 or mirror is not None:
            return self._force_wrong_map(dur, q, mirror)
        L, rng = self.line, self.rng
        mds = MIRROR_DS.get(self.map)
        if mds and rng.random() < 0.5:
            ds = mds if L.s[self.i_true] < L.length / 2 else -mds
        else:
            ds = rng.uniform(3.0, L.length - 3.0)
        j = (self.i_true + int(round(ds / L.ds))) % L.n
        la = rng.uniform(-0.2, 0.2)
        w = np.array([L.x[j] - np.sin(L.psi[j]) * la, L.y[j] + np.cos(L.psi[j]) * la, L.psi[j] + rng.uniform(-0.15, 0.15)])
        c, s = np.cos(self.yaw), np.sin(self.yaw); dx, dy = w[0] - self.x, w[1] - self.y
        off = np.array([c * dx + s * dy, -s * dx + c * dy, (w[2] - self.yaw + np.pi) % (2 * np.pi) - np.pi])
        self.loc.force('lost', dur, off, q); self.loc.cur = off.copy()

    def _force_wrong_map(self, dur, q, mirror=None):
        L, rng = self.line, self.rng
        M = MIRROR.get(self.map)
        s_now = L.s[self.i_true]
        sym = bool(M) and any(a <= s_now <= b for a, b in M['s'])
        if mirror is None:
            mirror = sym and rng.random() < 0.5
        if mirror and M:  # rotate 180 deg about c: p' = 2c - p, yaw' = yaw + pi
            th, t = np.pi, 2 * np.array(M['c'])
        else:  # map transform that puts the car on a random other place of the line
            j = (self.i_true + int(round(rng.uniform(3.0, L.length - 3.0) / L.ds))) % L.n
            la = rng.uniform(-0.2, 0.2)
            w = np.array([L.x[j] - np.sin(L.psi[j]) * la, L.y[j] + np.cos(L.psi[j]) * la, L.psi[j] + rng.uniform(-0.15, 0.15)])
            th = w[2] - self.yaw
            t = w[:2] - np.array([np.cos(th) * self.x - np.sin(th) * self.y, np.sin(th) * self.x + np.cos(th) * self.y])
        self.wl = (th, t, bool(mirror and M))
        self.loc.force('lost', dur, np.zeros(3), q); self.loc.cur = np.zeros(3)

    def priv(self):
        """privileged state for the critic (training only; the policy never sees it), roughly in [-1, 1]."""
        L, i = self.line, self.i_true
        e, epsi = L.frenet(self.x, self.y, self.yaw, i)
        c, s = np.cos(self.yaw), np.sin(self.yaw); ex, ey, eyaw = self.est
        dx, dy = ex - self.x, ey - self.y
        err = [np.clip(c * dx + s * dy, -10, 10) / 5, np.clip(-s * dx + c * dy, -10, 10) / 5,
               ((eyaw - self.yaw + np.pi) % (2 * np.pi) - np.pi) / np.pi]
        lm = self.loc
        mode = [float(lm.mode == m) for m in ('track', 'glitch', 'stale', 'lost')]
        t_left = min(max(lm.t_left, 0.0), 8.0) / 8 if lm.mode != 'track' else 0.0
        zd, zm = 1.0, 0.0
        if lm.zones and lm.level > 0:
            dz = [((z['s0'] - L.s[i]) % L.length, float(np.hypot(*z['off'][:2]))) for z in lm.zones]
            d, m = min(dz)
            zd, zm = min(d, 15.0) / 15, m / 3
        k = lambda d: (i + int(round(d / L.ds))) % L.n
        kap = [L.kappa[k(d)] for d in (0.0, 1.0, 2.0, 3.0)]
        return np.array([np.clip(e, -2, 2), epsi, *err, *mode, t_left, zd, zm, float(lm.kind == 'stale' and lm.level > 0),
                         lm.level / 1.5, self.delay / 2, self.env.real_steer_scale - 1, self.env.real_accel_scale - 1,
                         self.yaw_rate / 3, self.speed / 8, *kap, L.v[i] / 8, float(self.wrong_start),
                         getattr(self.env, 'real_grip_scale', 1.0) - 1], np.float32)

    def step(self, action):
        action = np.clip(np.asarray(action, np.float32), -1, 1)
        cap = getattr(self.args, 'real_v_max', None)
        if cap is not None and cap < self.vmax:  # top speed (like the car's v_limit; also what prev_action shows)
            action[1] = min(action[1], 2 * (cap - self.vmin) / (self.vmax - self.vmin) - 1)
        self.queue.append(action)
        _, _, term, trunc, info = self.env.step(self.queue.popleft())
        self._read(info['obs_dict'])
        L = self.line
        i_new = L.nearest(self.x, self.y, self.i_true)
        di = (i_new - self.i_true) % L.n
        if di > L.n // 2: di -= L.n
        self.i_true = i_new
        ds = di * L.ds
        self.progress += ds
        self.t += 1
        if self.progress >= L.length * (len(self.laps) + 1):
            self.laps.append((self.t - self.lap_t0) * self.args.timestep); self.lap_t0 = self.t
        e, _ = L.frenet(self.x, self.y, self.yaw, self.i_true)
        lost = abs(e) > 1.5
        done = self.collision or lost
        # turning tighter than the real car can (curvature / measured limit > 1), above 1 m/s
        kmax = np.tan(np.interp(abs(self.speed), self.eff_v, self.eff_s) * self.env.real_steer_scale) / REAL_WHEELBASE
        turn_ratio = abs(self.yaw_rate) / max(self.speed, 1e-3) / kmax if self.speed > 1.0 else 0.0
        over = max(0.0, turn_ratio - 1.0)
        self.over_turn_steps += over > 0
        alat = abs(self.speed * self.yaw_rate)
        g = getattr(self.env, 'real_grip', None)
        over_a = max(0.0, alat / (g * self.env.real_grip_scale) - 1.0) if g is not None else 0.0
        self.over_alat_steps += over_a > 0
        pen_t = max(0.0, over - self.turn_margin); pen_a = max(0.0, over_a - self.alat_margin)
        reward = ds - (self.crash_penalty if done else 0.0) - self.turn_penalty * pen_t - self.alat_penalty * pen_a
        self.prev_action = action
        self.hist.push_action(action)
        wl = self.rand.get('wrong_lock_rate', 0.0)
        if wl > 0 and self.loc.mode == 'track' and self.loc.level > 0:
            if self.rng.random() < wl * (1.0 if self.loc.kind == 'stale' else 0.15) * self.args.timestep:
                self._force_wrong(self.rng.uniform(0.5, 5.0), self.rng.uniform(0.15, 0.6))
        if self.loc.mode != 'track':
            self.loc_steps[self.loc.mode] += 1; self.loc_last_bad = self.t
        truncated = self.t >= self.max_steps or bool(trunc)
        return self._obs(), reward, done, truncated, {'ds': ds, 'collision': self.collision, 'laps': list(self.laps),
                                                      'speed': self.speed, 'lat_err': e, 'turn_ratio': turn_ratio, 'alat': alat,
                                                      'loc_mode': self.loc.mode, 'quality': self.quality}
