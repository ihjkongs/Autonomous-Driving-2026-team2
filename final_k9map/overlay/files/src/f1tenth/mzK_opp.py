"""mzK lead-car episodes (final_k9map L-E, 2026-12-15 23:50 KST): the 99d single-agent harness hj_sim99da.drive98 copied for TWO agents.

Ego = agent 0, exactly as drive98 (plant k/b/Ku/steer lag/speed scale/LiDAR delay, P98 policy wrapper, judged-form limiter).
Lead car = agent 1 (nominal gym actuator, env-default LON), one of
  {'kind': 'pp',   'v': 3.0, 'alat': 4.0, 'frac': 0.3, 'lat': 0.0}             pure pursuit on the centreline (fd2.PP), start frac*L ahead
  {'kind': 'stopgo', 'stop_s': 3.0, 'v': 3.0, 'alat': 4.0, 'frac': 0.3, 'lat': 0.2}  stands still stop_s seconds, then pp
  {'kind': 'stop', 'frac': 0.3, 'lat': 0.0}                                       never moves
  {'kind': 'wait', 'at': 10.5, 'trig': 4.0, 'stop_s': 2.0, 'v': 3.0, 'alat': 4.0}   stands at centreline arc `at` (or `at_rel` m ahead of the
        ego start, W010 training) instead of frac until the
        ego centre comes within trig m, stays stop_s more seconds, then pp (a stopped car that restarts after we arrive; W008)
  'polite': True (any moving kind) -> the lead car's speed is capped at the ego speed while the ego is 0-3 m ahead of it within 0.4 m
        laterally (used for a fast car starting behind the ego, frac < 0; information only in W008)
  a lead car that hits a wall stops for good (as fd2: opp_dead).
  'lat_run': 0.3 (W019, 2026-12-16; any kind that moves) -> the lead car starts on and its pure pursuit follows the centreline shifted up to
        lat_run m to the left (+) / right (-), less where a wall is near (_offset_line; speed plan still from the centreline curvature;
        'lat' is then not used). Absent or 0 = the centreline as before.
        Why: the real opponent of the two-car drive 12/16 17:51 ran about 0.4 m beside the ego line and was not followed.
  'route': 'out' (W020, 2026-12-16) -> the lead car drives the OUTER route (centreline of FinalIsland_20261216_out, same grid) while the ego map is
        the shortcut: it starts `frac` of its own lap ahead of the ego, its pure pursuit / arc / progress use its own loop, and the route
        guard is applied to the ego only. Use with 'polite' (the other car is expected to brake for a car right in front of it).
Walls (W020): policy.p['map'] (pol key 'map') selects the map the episode runs on, e.g. FinalIsland_20261216_sc_e; centreline and teacher line stay
  those of MZK_MAP (the variants share grid and centreline). Absent = MZK_MAP as before.
LiDAR shape of the cars: hj_tacar (TA car 0.44 x 0.19 m, 0.28 m wide beyond 2 m); opp['shape'] = 'ta' (measured default), a dict of
L/W/dx/Wf, or 'dr' (default; sampled per episode from hj_tacar.TA_DR). The collision box stays the gym's 0.57 x 0.29 m.
Ego observation: the ego's own 1080 beams only, 4-frame chronological history as F1Wrapper.getObs (oldest first); with LiDAR delay the
scans pass ScanObservation first (as drive98).

Teacher lead-car speed (privileged, labels and teacher driving): FollowT wraps Teacher97 (P98F.bind when pol['follow'] is a dict):
  gap = arc along the teacher raceline from ego to lead car (both by nearest raceline point), counted only when 0 < gap <= horizon
  and the lead car is within lat_max of the raceline;
  v_f = utils.traffic_expert.safe_following_speed(gap - car_len, lead speed, braking, reaction, standstill)   (vehicle m/s)
  speed label = min(teacher command, max(floor, v_f / s))   (command units, s = plant speed scale; floor 1.1 = student output floor)
  defaults FOLLOW: braking 2.0, reaction 0.6, standstill 0.8 m, car_len 0.57 m, horizon 9.0 m (LiDAR no-return rmax 9.5), lat_max 0.7 m,
  floor 1.1 (PLAN 1.1).
Close-range stop (harness, stands in for the node rule of PLAN 1.2): stop = 'priv' -> speed command 0 while the lead car is ahead in the
ego frame with bumper gap (dx - car_len) <= stop_gap (0.8 m) and |dy| <= 0.35 m; released when the gap exceeds stop_gap + 0.1 m.
stop = 'lidar' (or a dict of mzK_closestop overrides) -> the LiDAR-only node rule mzK_closestop.CloseStop on the newest ego scan, with
or without a lead car (opp None counts false stops); stop = None -> no stop.

CLI (cwd src/f1tenth, env MZK_MAP set):
  python mzK_opp.py run OUT.json WORKERS LAPS SEEDS JOBS.json       jobs: {label, plant, pol, opp, stop}  (pol as hj_tsim99da jobs;
        pol['follow'] = {} or a dict of FOLLOW overrides makes the teacher follow; driver 'teacher' or a TS model)
  python mzK_opp.py jobs OUT.json SET COMBO PLANTS 'NAME=TS|teacher:T.json' ... [STOP=priv|lidar|none|lidar,none]
        SET: check (teacher check / quick 2-car dev, 7 scenarios), judge2 (W008, 11 scenarios), dev2 (W010 2-car dev, 9 scenarios), off2 (W019, 7); several STOP modes -> labels NAME@MODE
        labels PLANT|NAME|SCENARIO; drivers named like the mzK_dev labels (S_r7=...) so the gate can follow the D1 ranking
  python mzK_opp.py gate OUT.json RESULTS.json [RANK_D1.json]   2-car gate per driver (see gate())
  python mzK_opp.py gate2 OUT.json RESULTS.json                  W008 2-car judge per NAME@MODE (see gate2())
"""
import json, math, os, sys, time, traceback
for _k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'NUMBA_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[_k] = '1'
from collections import deque
from pathlib import Path
import numpy as np, torch
import hj_sim94a as H
import hj_tsim99da as T98
import hj_sim99da as S98
torch.set_num_threads(1)

FOLLOW = dict(braking=2.0, reaction=0.6, standstill=0.8, car_len=0.57, horizon=9.0, lat_max=0.7, floor=1.1)
STOP_GAP = 0.8
STOP_DY = 0.35


def _closed():
    cl = S98._cl[:, :2]; closed = np.vstack([cl, cl[:1]])
    arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))]
    return closed, arc


class _Track:
    """nearest-point tracker on a closed polyline (global search first, then a window)."""
    def __init__(self, XY, S, L):
        self.XY = XY; self.S = S; self.L = L; self.i = None

    def at(self, x, y):
        n = len(self.S)
        if self.i is None: idx = np.arange(n)
        else: idx = (self.i + np.arange(-30, 121)) % n
        d = np.hypot(self.XY[idx, 0] - x, self.XY[idx, 1] - y); j = int(np.argmin(d)); self.i = int(idx[j])
        return float(self.S[self.i]), float(d[j])


class FollowT:
    """Teacher97 wrapper: privileged lead-car following speed on top of the raceline teacher (see module doc)."""
    def __init__(self, t, follow, s):
        self.t = t; self.f = dict(FOLLOW, **(follow or {})); self.s = float(s); self.te = None; self.to = None
        self.n_lim = 0; self.n = 0; self.last = None
        from utils.traffic_expert import safe_following_speed
        self.sfs = safe_following_speed

    def __getattr__(self, k):          # progress(), vplan, agent ... pass through
        return getattr(self.t, k)

    def act(self, raw):
        u, v = self.t.act(raw); self.n += 1; self.last = None
        if len(np.asarray(raw['poses_x'])) < 2: return u, v
        if self.te is None:
            self.te = _Track(self.t.XY, self.t.S, self.t.L); self.to = _Track(self.t.XY, self.t.S, self.t.L)
        se, _ = self.te.at(float(raw['poses_x'][0]), float(raw['poses_y'][0]))
        so, lat = self.to.at(float(raw['poses_x'][1]), float(raw['poses_y'][1]))
        gap = (so - se) % self.t.L; f = self.f
        if 0. < gap <= f['horizon'] and lat <= f['lat_max']:
            vl = float(np.hypot(raw['linear_vels_x'][1], raw['linear_vels_y'][1]))
            vf = self.sfs(max(0., gap - f['car_len']), vl, braking=f['braking'], reaction=f['reaction'], standstill_gap=f['standstill'])
            cmd = max(f['floor'], vf / self.s); self.last = (round(gap, 2), round(vl, 2), round(vf, 2))
            if cmd < v: v = cmd; self.n_lim += 1
        return u, v


class P98F(T98.P98):
    def bind(self, core, ctx):
        super().bind(core, ctx)
        if getattr(self, 't', None) is not None and isinstance(self.p.get('follow'), dict):
            self.t = FollowT(self.t, self.p['follow'], ctx.get('s', 1.))


class PP:
    """lead-car pure pursuit on the centreline: copy of .local/hj/disposable/261204/final2/fd2.PP (12/4)."""
    def __init__(self, cl, arc, v, lat=0., alat=3., ld=.8, line=None):
        # line (W019): polyline to track instead of the centreline, same point count so `arc` still indexes it (see _offset_line)
        self.cl = cl if line is None else line; self.arc = arc; self.L = arc[-1]; self.v = v; self.ld = ld
        p = cl[:-1]; d1 = np.roll(p, -2, 0) - p; d0 = p - np.roll(p, 2, 0)
        h = np.arctan2(d1[:, 1], d1[:, 0]) - np.arctan2(d0[:, 1], d0[:, 0]); h = (h + np.pi) % (2 * np.pi) - np.pi
        ds = np.linalg.norm(d1, axis=1); k = np.abs(h) / np.maximum(ds, 1e-3)
        k = np.maximum.reduce([np.roll(k, i) for i in range(-6, 3)]); self.vp = np.minimum(v, np.sqrt(alat / np.maximum(k, 1e-3)))

    def __call__(self, x, y, th, s):
        t = (s + self.ld) % self.L; i = np.searchsorted(self.arc, t) - 1; i = min(max(i, 0), len(self.cl) - 2); fr = (t - self.arc[i]) / (self.arc[i + 1] - self.arc[i])
        q = self.cl[i] + fr * (self.cl[i + 1] - self.cl[i]); dx, dy = q[0] - x, q[1] - y; al = math.atan2(dy, dx) - th
        j = min(np.searchsorted(self.arc, s % self.L), len(self.vp) - 1)
        return math.atan(2 * .33 * math.sin(al) / max(math.hypot(dx, dy), .3)), float(self.vp[j])


def _offset_line(closed, lat, bitmap, origin, res, margin=.30):
    """W019: the centreline shifted up to |lat| m to the left (+) / right (-). At each point the shift stops where the shifted point would be
    closer than `margin` m to a wall (0.145 m half width + 0.155 m; the track is narrower than 2 x 0.45 m in places), then the shift is
    min-filtered and averaged over about 1.2 m so that the line has no steps. bitmap / origin / res as RasterBodyClearance (row 0 at origin y)."""
    from scipy.ndimage import distance_transform_edt, uniform_filter1d, minimum_filter1d
    free = np.asarray(bitmap) > 128; E = distance_transform_edt(free) * float(res); H, W = free.shape
    q = closed[:-1]; d = np.roll(q, -1, 0) - np.roll(q, 1, 0)
    nrm = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6); sh = np.zeros(len(q)); live = np.ones(len(q), bool)
    for a in np.linspace(0., abs(lat), 13)[1:]:
        P = q + math.copysign(a, lat) * nrm
        c = np.clip(((P[:, 0] - origin[0]) / res).astype(int), 0, W - 1); r = np.clip(((P[:, 1] - origin[1]) / res).astype(int), 0, H - 1)
        live &= E[r, c] >= margin; sh = np.where(live, a, sh)
    k = max(1, int(round(.6 / max(float(np.median(np.linalg.norm(np.diff(closed, axis=0), axis=1))), 1e-3))))
    sh = uniform_filter1d(minimum_filter1d(sh, size=2 * k + 1, mode='wrap'), size=2 * k + 1, mode='wrap')      # <= sh everywhere, no steps
    q = q + math.copysign(1., lat) * sh[:, None] * nrm
    return np.vstack([q, q[:1]])


def _route_loop(route):
    """W020: closed centreline and arc of another route on the same grid ('out' = FinalIsland_20261216_out)."""
    n = {'out': 'FinalIsland_20261216_out'}[route]
    cl = np.loadtxt(Path(__file__).resolve().parent / 'installation/maps' / n / (n + '_centerline.csv'), delimiter=',')[:, :2]
    closed = np.vstack([cl, cl[:1]]); return closed, np.r_[0., np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))]


def _place(closed, arc, s, lat):
    L = float(arc[-1]); t = s % L; i = min(max(int(np.searchsorted(arc, t) - 1), 0), len(closed) - 2)
    fr = (t - arc[i]) / (arc[i + 1] - arc[i]); q = closed[i] + fr * (closed[i + 1] - closed[i]); d = closed[i + 1] - closed[i]
    yaw = math.atan2(d[1], d[0]); q = q + lat * np.array([-math.sin(yaw), math.cos(yaw)])
    return [float(q[0]), float(q[1]), yaw]


def drive_opp(seed, policy, opp=None, stop='priv', cap=6., k=1., b=0., delay=0, s=1., stuck=False, name=None, max_steps=30000, Ku=0.,
              steer_delay=0, steer_tau=0., act='87', laps=3, start_pose=None, on_step=None, want_trace=False):
    """hj_sim99da.drive98 for two agents (ego 0 + lead car 1). opp None -> one agent, otherwise as the module doc."""
    from hj_collect_cnn_recovery_data import config_for
    from utils.env import F1Wrapper
    from utils.experiment import apply_experiment
    from utils.rule_based import nearest_point_on_trajectory
    from utils.racing_clearance import RasterBodyClearance
    from utils.policy_evaluation import ScanObservation
    if cap > 8.: raise ValueError('cap above 8')
    name = name or (getattr(policy, 'p', None) or {}).get('map') or S98.MAP; na = 2 if opp else 1
    import f1tenth_gym.envs.base_classes as _bc
    _bc.Simulator._mzk_opp_free = bool(opp and opp.get('route'))      # W020: route guard on the ego only (worker processes run one episode at a time)
    config = config_for(seed, max_steps); apply_experiment(config, S98.ENV)
    config.min_speed = 0.; config.max_speed = 8.; config.reset_config = {'type': 'cl_grid_static'}; config.num_agents = na
    if na == 2: config.lidar_frames = 4 * na; config.obs_dim = 4320 * na     # as fd2 (wrapper obs unused: the ego history is built below)
    if delay: config.update(dict(lidar_anomaly='none', scan_delay_frames=int(delay)))
    if opp:
        import hj_tacar
        sh = opp.get('shape', 'dr')
        if sh == 'dr': opp['shape_used'] = hj_tacar.sample(np.random.default_rng(seed + 4242))
        elif sh == 'ta': opp['shape_used'] = hj_tacar.install()
        elif isinstance(sh, dict): opp['shape_used'] = hj_tacar.install(**sh)
        else: raise ValueError('opp shape must be dr, ta or a dict: %r' % (sh,))
    env = F1Wrapper(config, [name])
    try:
        obs, info = env.reset(seed=seed, options={'map': name}); core = env.unwrapped
        closed, arc = _closed(); L = float(arc[-1])

        def pos_xy(x, y):
            _, _, fr, i = nearest_point_on_trajectory(np.array([x, y]), closed); return float(arc[i] + fr * (arc[i + 1] - arc[i]))
        oclosed, oarc = _route_loop(opp['route']) if opp and opp.get('route') else (closed, arc); oL = float(oarc[-1])      # the lead car's own loop

        def pos_o(x, y):
            if oclosed is closed: return pos_xy(x, y)
            _, _, fr, i = nearest_point_on_trajectory(np.array([x, y]), oclosed); return float(oarc[i] + fr * (oarc[i + 1] - oarc[i]))
        poses = core.sim.agent_poses.copy()
        if opp:        # 2-agent grid reset puts the ego next to the wall: ego back on the centreline as the 1-agent reset (fd2)
            poses[0, :3] = _place(closed, arc, pos_xy(poses[0, 0], poses[0, 1]), 0.)
        if start_pose is not None: poses[0, :3] = start_pose(np.array(poses[0, :3], float).copy())
        gap0 = None; OL = None
        if opp:
            s0 = pos_o(poses[0, 0], poses[0, 1]); fixed = 'at' in opp or 'at_rel' in opp
            so = float(opp['at']) if 'at' in opp else (s0 + float(opp['at_rel'])) if 'at_rel' in opp else s0 + float(opp.get('frac', .3)) * oL
            if float(opp.get('lat_run', 0.)):      # W019: the lead car starts on and keeps to a shifted line
                OL = _offset_line(oclosed, float(opp['lat_run']), core.track.occupancy_map, core.track.spec.origin, core.track.spec.resolution)
            poses[1, :3] = _place(oclosed, oarc, so, float(opp.get('lat', 0.))) if OL is None else _place(OL, oarc, so, 0.); gap0 = round((so - s0) % oL if fixed else ((so - s0 + oL / 2) % oL) - oL / 2, 2)
        if start_pose is not None or opp: obs, info = env.reset(seed=seed, options={'map': name, 'poses': poses})
        sensor = ScanObservation(config) if delay else None
        raw0 = sensor.observe(info['obs_dict'], 0) if sensor else info['obs_dict']
        hist = deque([np.asarray(raw0['scans']).reshape(na, 1080)[0].astype(np.float32).copy()] * 4, maxlen=4)
        ctx = dict(k=k, b=b, Ku=Ku, steer_delay=steer_delay, steer_tau=steer_tau, s=s, cap=cap, delay=delay, act=act)
        if hasattr(policy, 'bind'): policy.bind(core, ctx)
        track = core.track
        guard = RasterBodyClearance(track.occupancy_map, track.spec.origin, track.spec.resolution)
        O = PP(oclosed, oarc, float(opp.get('v', 3.)), alat=float(opp.get('alat', 4.)), line=OL) if opp and opp['kind'] in ('pp', 'stopgo', 'wait') else None
        t_trig = None; gd = float(np.hypot(poses[0, 0] - poses[1, 0], poses[0, 1] - poses[1, 1])) if opp else np.inf
        raw = info['obs_dict']; prev = pos_xy(raw['poses_x'][0], raw['poses_y'][0]); prog = 0.; t0 = float(core.current_time)
        oprev = pos_o(raw['poses_x'][1], raw['poses_y'][1]) if opp else 0.; oprog = 0.
        cross = []; rows = []; outcome = 'timeout'; minclr = np.inf; minat = None; slow = 0
        sq = deque([0.] * (steer_delay + 1), maxlen=steer_delay + 1); lag = [0.]
        opp_dead = False; stopping = False; n_stop = 0; t_stop = 0.; mingap = np.inf; near = 0; cloc = None
        cs = None
        if stop == 'lidar' or isinstance(stop, dict):
            import mzK_closestop as CSM
            cs = CSM.CloseStop(**(stop if isinstance(stop, dict) else {}))
        for step in range(max_steps):
            v = float(np.hypot(raw['linear_vels_x'][0], raw['linear_vels_y'][0]))
            t = float(core.current_time) - t0
            vin = v / s
            ksc = (1 + .008 * v * v) / (1 + Ku * v * v) if Ku else 1.
            obs = np.concatenate(list(hist))
            steer, pspeed = policy(obs, vin, raw, dict(ctx, ksc=ksc))
            cmd = np.clip([steer, pspeed], [-.48, 0.], [.48, cap])
            issued = (float(cmd[0]), float(cmd[1]))
            if opp and stop == 'priv':      # harness close-range stop (privileged)
                e = core.sim.agents[0].state; o = core.sim.agents[1].state; dx0 = o[0] - e[0]; dy0 = o[1] - e[1]; c_, s_ = math.cos(e[4]), math.sin(e[4])
                fx = c_ * dx0 + s_ * dy0; fy = -s_ * dx0 + c_ * dy0; bg = fx - FOLLOW['car_len']
                if fx > 0 and abs(fy) <= STOP_DY and bg <= (STOP_GAP + (.1 if stopping else 0.)):
                    if not stopping: n_stop += 1
                    stopping = True
                else: stopping = False
                if stopping: cmd[1] = 0.; t_stop += .025
            elif cs is not None:            # node rule (LiDAR only): newest ego scan, ego speed (gate), policy steering (box bend)
                stopping = cs.update(hist[-1], v, issued[0]); n_stop = cs.n_engage
                if stopping: cmd[1] = 0.; t_stop += .025
            cmd[0] = cmd[0] * k + b
            cmd[1] = float(np.clip(s * cmd[1], 0., cap))
            if act == 'real':
                sq.append(float(cmd[0])); x = sq[0]
                if steer_tau: lag[0] += min(1., .025 / steer_tau) * (x - lag[0]); x = lag[0]
                cmd[0] = float(np.arctan(np.tan(x) * (1 + .008 * v * v) / (1 + Ku * v * v)))
            elif steer_delay or steer_tau or Ku:
                sq.append(float(np.clip(cmd[0], -.48, .48))); x = sq[0]
                if steer_tau: lag[0] += min(1., .025 / steer_tau) * (x - lag[0]); x = lag[0]
                cmd[0] = float(np.clip(x * (1 + .008 * v * v) / (1 + Ku * v * v), -.48, .48))
            if on_step is not None: on_step(step, obs, raw, issued)
            A = [[float(cmd[0]), float(cmd[1])]]
            if opp:
                ox, oy, oth = float(raw['poses_x'][1]), float(raw['poses_y'][1]), float(raw['poses_theta'][1])
                kd = opp['kind']
                if kd == 'wait' and t_trig is None and gd < float(opp.get('trig', 4.)): t_trig = t
                if opp_dead or kd == 'stop' or (kd == 'stopgo' and t < float(opp.get('stop_s', 3.))) or \
                        (kd == 'wait' and (t_trig is None or t < t_trig + float(opp.get('stop_s', 2.)))): a1 = [0., 0.]
                else:
                    a1 = list(O(ox, oy, oth, oprev))
                    if opp.get('polite'):
                        e = core.sim.agents[0].state; ddx = e[0] - ox; ddy = e[1] - oy
                        px = math.cos(oth) * ddx + math.sin(oth) * ddy; py = -math.sin(oth) * ddx + math.cos(oth) * ddy
                        if 0. < px < 3. and abs(py) < .4: a1[1] = min(a1[1], float(e[3]))
                A.append([float(a1[0]), float(a1[1])])
            tb = float(core.current_time); pb = prog
            raw, _, _, trunc, _ = core.step(np.array(A, float))
            if sensor is not None: hist.append(np.asarray(sensor.observe(raw, step + 1)['scans']).reshape(na, 1080)[0].astype(np.float32).copy())
            else: hist.append(np.asarray(raw['scans']).reshape(na, 1080)[0].astype(np.float32).copy())
            st = np.asarray(core.sim.agents[0].state, float)
            d, inside = guard.measure([[st[0], st[1], st[4]]]); c = float(d[0]) if inside[0] else 0.0
            if c < minclr: minclr = c; minat = (round(st[0], 2), round(st[1], 2), round(prev % L, 1))
            cur = pos_xy(st[0], st[1]); dl = (cur - prev + L / 2) % L - L / 2; prev = cur; prog += dl
            rows.append((tb - t0, st[0], st[1], st[3], cmd[0], cmd[1], c, prog, float(pspeed)))
            col = np.asarray(raw['collisions']).reshape(-1); gd = np.inf
            if opp:
                s1 = np.asarray(core.sim.agents[1].state, float); oc = pos_o(s1[0], s1[1]); oprog += (oc - oprev + oL / 2) % oL - oL / 2; oprev = oc
                gd = float(np.hypot(st[0] - s1[0], st[1] - s1[1])); mingap = min(mingap, gd); near += int(gd < 2.5)
                if col[1] and not col[0] and gd > .75 and not opp_dead: opp_dead = True
            lap = len(cross) + 1
            if lap <= laps and pb < lap * L <= prog: cross.append(tb - t0)
            if col[0]:
                outcome = 'collision_car' if (opp and gd < .75) else 'collision'
                cloc = dict(s=round(cur % L, 2), x=round(float(st[0]), 2), y=round(float(st[1]), 2), v=round(float(st[3]), 2), gap=round(gd, 2)); break
            if len(cross) == laps: outcome = 'complete'; break
            slow = slow + 1 if (st[3] < .05 and not stopping) else 0
            if slow >= 200 and step > 100: outcome = 'stalled'; break
            if trunc: break
        Rr = np.array(rows); lp = np.diff(np.r_[0., cross]).tolist()
        r = dict(map=name, seed=seed, outcome=outcome, laps_done=len(cross), lap_times_s=[round(x, 2) for x in lp],
                 min_clearance_m=float(minclr), min_clearance_at=minat, peak_speed=round(float(Rr[:, 3].max()), 2), mean_speed=round(float(Rr[:, 3].mean()), 2),
                 progress_m=round(prog, 1), track_m=round(L, 1), steps=len(Rr), t=round(float(Rr[-1, 0]), 2), cloc=cloc)
        if cs is not None and not opp: r.update(n_stop=n_stop, t_stop=round(t_stop, 1))
        if opp:
            r.update(opp=dict(opp), gap0=gap0, t_trig=None if t_trig is None else round(t_trig, 2), opp_prog=round(oprog, 1), opp_dead=opp_dead, mingap=round(float(mingap), 3), near_s=round(near * .025, 1),
                     n_stop=n_stop, t_stop=round(t_stop, 1), contact=outcome == 'collision_car')
        ft = getattr(policy, 't', None)
        if isinstance(ft, FollowT): r['follow_lim_frac'] = round(ft.n_lim / max(1, ft.n), 3)
        return r, (Rr if want_trace else None)
    finally: env.close()


def sample_opp(rng, spec=None):
    """lead-car scenario for a DAgger episode (PLAN 1.1): pp 1.5-4.5 m/s (alat 3/4/5) 60 %, stop-and-go (1-5 s, lateral -0.3..0.3 m) 40 %,
    0.15-0.5 lap ahead (PLAN 0.1; 0.15 L = 7.6 m so a random start at speed can still stop); car shape from hj_tacar.TA_DR.
    spec lat_run > 0 (W019): the lead car keeps a lateral offset while it moves (pp: U(-lat_run, lat_run), one extra draw; stop-and-go / wait:
    the offset it stands at). With lat_run 0 (default) nothing is drawn and the samples are the same as before."""
    sp = dict(dict(p_stopgo=.4, v=(1.5, 4.5), frac=(.15, .5), stop_s=(1., 5.), lat_stop=.3, p_wait=0., at_rel=(7., 40.), trig=(3., 5.), lat_run=0., p_out=0., v_out=(2., 5.), frac_out=(.08, .6)), **(spec or {}))
    o = dict(kind='pp', v=round(float(rng.uniform(*sp['v'])), 2), alat=float(rng.choice([3., 4., 5.])), frac=round(float(rng.uniform(*sp['frac'])), 3),
             lat=0., shape='dr')
    if rng.rand() < sp['p_stopgo']:
        o.update(kind='stopgo', stop_s=round(float(rng.uniform(*sp['stop_s'])), 2), lat=round(float(rng.uniform(-sp['lat_stop'], sp['lat_stop'])), 3))
    if float(sp['p_wait']) > 0. and rng.rand() < float(sp['p_wait']):      # W010: stands until the ego arrives (no extra draw when p_wait 0)
        o = dict(kind='wait', at_rel=round(float(rng.uniform(*sp['at_rel'])), 2), trig=round(float(rng.uniform(*sp['trig'])), 2),
                 stop_s=round(float(rng.uniform(*sp['stop_s'])), 2), v=o['v'], alat=o['alat'],
                 lat=round(float(rng.uniform(-sp['lat_stop'], sp['lat_stop'])), 3), shape='dr')
    if float(sp['lat_run']) > 0.:      # W019 (no draw when lat_run is 0)
        if o['kind'] == 'pp': o['lat'] = round(float(rng.uniform(-sp['lat_run'], sp['lat_run'])), 3)
        o['lat_run'] = o['lat']
    if float(sp['p_out']) > 0. and rng.rand() < float(sp['p_out']):      # W020 (no draw when p_out is 0): a car on the outer route that we meet again at the merge
        la = round(float(rng.uniform(-sp['lat_run'], sp['lat_run'])), 3) if float(sp['lat_run']) > 0. else 0.
        o = dict(kind='pp', route='out', polite=True, v=round(float(rng.uniform(*sp['v_out'])), 2), alat=float(rng.choice([3., 4., 5.])), frac=round(float(rng.uniform(*sp['frac_out'])), 3), lat=la, lat_run=la, shape='dr')
    return o


SETS = {
    # teacher check / quick 2-car dev on the out route (frac = fraction of a lap ahead of the ego start)
    'check': [('none', None),
              ('pp2', dict(kind='pp', v=2.0, alat=4., frac=.3)), ('pp3', dict(kind='pp', v=3.0, alat=4., frac=.3)),
              ('pp45', dict(kind='pp', v=4.5, alat=5., frac=.3)),
              ('sg3a', dict(kind='stopgo', stop_s=3., v=3., alat=4., frac=.25)), ('sg3b', dict(kind='stopgo', stop_s=3., v=3., alat=4., frac=.55)),
              ('sg5w', dict(kind='stopgo', stop_s=5., v=3., alat=4., frac=.4, lat=.3))],
    # W008 2-car judge (fixed 2026-12-16 00:09 KST before any 2-car result). Centreline arc of the out route (L 50.9, s 0 = (-8, 0.06)): end of the bottom straight 6.5 (left 90 deg corner 7.5-9.5),
    # its exit along the right wall 10.5 (hidden until the corner), hairpin exit 43.5. pp 2/3/4 m/s ~ 0.4/0.6/0.8 x a 5 m/s lap average.
    'judge2': [('none', None),
               ('slow2', dict(kind='pp', v=2.0, alat=4., frac=.3)), ('slow3', dict(kind='pp', v=3.0, alat=4., frac=.3)),
               ('slow4', dict(kind='pp', v=4.0, alat=5., frac=.3)), ('opp5', dict(kind='pp', v=5.0, alat=6., frac=.5)),
               ('w2str', dict(kind='wait', at=6.5, trig=4., stop_s=2., v=3., alat=4.)), ('w5str', dict(kind='wait', at=6.5, trig=4., stop_s=5., v=3., alat=4.)),
               ('w2cex', dict(kind='wait', at=10.5, trig=4., stop_s=2., v=3., alat=4.)), ('w5cex', dict(kind='wait', at=10.5, trig=4., stop_s=5., v=3., alat=4.)),
               ('w5hp', dict(kind='wait', at=43.5, trig=4., stop_s=5., v=3., alat=4.)),
               ('info_behind', dict(kind='pp', v=6.0, alat=7., frac=-.08, polite=True))],
    # W010 2-car dev (fixed 2026-12-16 05:23 KST before any W010 result): standing cars away from the judge2 spots (6.5 / 10.5 / 43.5):
    # corner exits 15.2 (corner 12.7-14.2), 21.6 (19.4-20.6), 39.0 (35.8-38.3) and the upper straight 27.5; plus check's moving cars.
    'dev2': [('none', None),
             ('pp2', dict(kind='pp', v=2.0, alat=4., frac=.3)), ('pp3', dict(kind='pp', v=3.0, alat=4., frac=.3)),
             ('pp45', dict(kind='pp', v=4.5, alat=5., frac=.3)), ('sg3a', dict(kind='stopgo', stop_s=3., v=3., alat=4., frac=.25)),
             ('w3c15', dict(kind='wait', at=15.2, trig=4., stop_s=3., v=3., alat=4.)), ('w5c21', dict(kind='wait', at=21.6, trig=4., stop_s=5., v=3., alat=4.)),
             ('w2s27', dict(kind='wait', at=27.5, trig=4., stop_s=2., v=3., alat=4.)), ('w5c39', dict(kind='wait', at=39.0, trig=4., stop_s=5., v=3., alat=4.))],
    # W019 2-car dev (fixed 2026-12-16 18:3x KST before any W019 result): slower lead cars that keep 0.3 m to the left (L) / right (R) of the
    # centreline at 2.0 / 2.8 / 3.5 m/s (the real opponent drove with limit 3-4 about 0.4 m beside the ego line; review/field_20261216/R17F_2CAR.md)
    'off2': [('none', None),
             ('oL20', dict(kind='pp', v=2.0, alat=4., frac=.3, lat=.3, lat_run=.3)), ('oR20', dict(kind='pp', v=2.0, alat=4., frac=.3, lat=-.3, lat_run=-.3)),
             ('oL28', dict(kind='pp', v=2.8, alat=4., frac=.3, lat=.3, lat_run=.3)), ('oR28', dict(kind='pp', v=2.8, alat=4., frac=.3, lat=-.3, lat_run=-.3)),
             ('oL35', dict(kind='pp', v=3.5, alat=5., frac=.3, lat=.3, lat_run=.3)), ('oR35', dict(kind='pp', v=3.5, alat=5., frac=.3, lat=-.3, lat_run=-.3))],
    # W020 2-car set on the shortcut (fixed 2026-12-16 21:0x KST before any W020 result): pp / offset cars take the shortcut too, m* drive the outer route
    # and meet the ego again at the merge, sg3a stands 3 s first (report only).
    'sc2': [('none', None),
            ('pp2', dict(kind='pp', v=2.0, alat=4., frac=.3)), ('pp3', dict(kind='pp', v=3.0, alat=4., frac=.3)), ('pp45', dict(kind='pp', v=4.5, alat=5., frac=.3)),
            ('oL28', dict(kind='pp', v=2.8, alat=4., frac=.3, lat=.3, lat_run=.3)), ('oR28', dict(kind='pp', v=2.8, alat=4., frac=.3, lat=-.3, lat_run=-.3)),
            ('m28', dict(kind='pp', route='out', polite=True, v=2.8, alat=4., frac=.15)), ('m35', dict(kind='pp', route='out', polite=True, v=3.5, alat=4., frac=.3)),
            ('m45', dict(kind='pp', route='out', polite=True, v=4.5, alat=5., frac=.2)), ('m50', dict(kind='pp', route='out', polite=True, v=5.0, alat=5., frac=.45)),
            ('sg3a', dict(kind='stopgo', stop_s=3., v=3., alat=4., frac=.25))],
}


def mkjobs(out, setname, combo, plants, drivers, stop='priv'):
    """stop: one mode (labels PLANT|NAME|SCEN) or a list of modes (labels PLANT|NAME@MODE|SCEN, MODE priv / lidar / none)."""
    J = []
    if isinstance(stop, (list, tuple)):
        for st in stop:
            for j in _mk(setname, combo, plants, drivers, None if st == 'none' else st):
                pn, dn, sn = j['label'].split('|'); j['label'] = f'{pn}|{dn}@{st}|{sn}'; J.append(j)
    else: J = _mk(setname, combo, plants, drivers, stop)
    json.dump(J, open(out, 'w'), indent=1); print(len(J), 'jobs', setname, combo, plants, [d for d, _ in drivers], 'stop', stop)


def _mk(setname, combo, plants, drivers, stop):
    J = []
    for dn, spec in drivers:
        for pn in plants:
            if spec.startswith('teacher:'):
                tp = json.load(open(spec[8:]))['tp']; p = S98.pol_combo(combo, pn, None); p.pop('model'); p.update(driver='teacher', tp=tp, follow={})
            else: p = S98.pol_combo(combo, pn, spec)
            for sn, o in SETS[setname]:
                J.append(dict(label=f'{pn}|{dn}|{sn}', plant=H.GATE[pn], pol=p, opp=(dict(o, shape='ta') if o else None), stop=stop))
    return J


def gate(out, resf, rankf=None):
    """2-car gate (fixed 2026-12-15 23:50 KST before any result): a driver passes when every run of every scenario/plant in RES is complete
    (no contact with the lead car, no wall collision, no stall/timeout). Prints OPP_PASS in the D1 order of RANK (mzK_select rank_d1.json
    d1_ranking) when given, else in label order."""
    R = json.load(open(resf))['results']; D = {}
    for r in R:
        if r.get('outcome') == 'error': raise SystemExit('[STOP] error run in %s: %s' % (resf, r.get('tb', '')[-300:]))
        pn, dn, sn = r['label'].split('|'); d = D.setdefault(dn, dict(n=0, done=0, contact=0, wall=0, stalled=0, lap_none=[], fails=[]))
        d['n'] += 1; d['done'] += r['outcome'] == 'complete'; d['contact'] += bool(r.get('contact')); d['wall'] += r['outcome'] == 'collision'
        d['stalled'] += r['outcome'] in ('stalled', 'timeout')
        if r['outcome'] != 'complete': d['fails'].append((pn, sn, r['seed'], r['outcome'], r.get('cloc')))
        if sn == 'none' and r['outcome'] == 'complete': d['lap_none'].extend(r['lap_times_s'][1:])
    for d in D.values():
        d['passed'] = d['n'] > 0 and d['done'] == d['n']; d['lap_none'] = round(float(np.median(d['lap_none'])), 2) if d['lap_none'] else None
    order = json.load(open(rankf))['d1_ranking'] if rankf else sorted(D)
    passed = [l for l in order if l in D and D[l]['passed']]
    json.dump(dict(rule='every run complete: no lead-car contact, no wall, no stall', drivers=D, order=order, opp_pass=passed), open(out, 'w'), indent=1, default=str)
    for l in sorted(D): print(json.dumps(dict(driver=l, **D[l]), ensure_ascii=False, default=str))
    print('OPP_PASS', ' '.join(passed))


def gate2(out, resf):
    """W008 2-car judge rule (fixed 2026-12-16 00:09 KST before any 2-car result), per driver label NAME@MODE:
    passed = every run of every scenario except info_* is complete (no lead-car contact, no wall, no stall/timeout)
             AND no stop engagement in scenario 'none' (false stop on an empty track)
             AND for NAME@lidar with a NAME@none twin: median flying lap (laps 2..) in 'none' <= 1.01 x the twin's.
    info_* runs are reported (outcome, contact) and not judged. Prints JUDGE2_PASS in label order."""
    R = json.load(open(resf))['results']; D = {}
    for r in R:
        if r.get('outcome') == 'error': raise SystemExit('[STOP] error run in %s: %s' % (resf, r.get('tb', '')[-300:]))
        pn, dn, sn = r['label'].split('|')
        d = D.setdefault(dn, dict(n=0, done=0, contact=0, wall=0, stalled=0, false_stop=0, lap_none=[], fails=[], info=[], t_stop=0., mingap=9.))
        if sn.startswith('info_'):
            d['info'].append((pn, sn, r['seed'], r['outcome'], bool(r.get('contact')), r.get('cloc'))); continue
        d['n'] += 1; d['done'] += r['outcome'] == 'complete'; d['contact'] += bool(r.get('contact')); d['wall'] += r['outcome'] == 'collision'
        d['stalled'] += r['outcome'] in ('stalled', 'timeout'); d['t_stop'] += float(r.get('t_stop', 0.)); d['mingap'] = min(d['mingap'], float(r.get('mingap', 9.)))
        if r['outcome'] != 'complete': d['fails'].append((pn, sn, r['seed'], r['outcome'], r.get('cloc')))
        if sn == 'none':
            d['false_stop'] += int(r.get('n_stop', 0))
            if r['outcome'] == 'complete': d['lap_none'].extend(r['lap_times_s'][1:])
    for dn, d in D.items():
        d['lap_none'] = round(float(np.median(d['lap_none'])), 3) if d['lap_none'] else None
    for dn, d in D.items():
        tw = D.get(dn.rsplit('@', 1)[0] + '@none') if dn.endswith('@lidar') else None
        d['lap_loss'] = round(d['lap_none'] / tw['lap_none'] - 1., 4) if (tw and d['lap_none'] and tw['lap_none']) else None
        d['passed'] = d['n'] > 0 and d['done'] == d['n'] and d['false_stop'] == 0 and (d['lap_loss'] is None or d['lap_loss'] <= .01)
        d['t_stop'] = round(d['t_stop'], 1)
    passed = [l for l in sorted(D) if D[l]['passed']]
    json.dump(dict(rule=gate2.__doc__, drivers=D, judge2_pass=passed), open(out, 'w'), indent=1, default=str)
    for l in sorted(D): print(json.dumps(dict(driver=l, **D[l]), ensure_ascii=False, default=str))
    print('JUDGE2_PASS', ' '.join(passed))


def job(a):
    label, plant, pol, opp, stop, seed, laps = a
    try:
        P = P98F(dict(pol, seed=seed)); kw = dict(H.S.REAL); kw.update(plant); kw.setdefault('cap', max(6., float(pol.get('limit', 6.))))
        r, _ = drive_opp(seed, P, opp=(dict(opp) if opp else None), stop=stop, laps=laps, max_steps=int(laps * 2600 + 2000), **kw)
        r.update(label=label, plant=plant, pol={k: v for k, v in pol.items() if k != 'tp'}, **H.S.metrics(P.log))
        return r
    except Exception: return dict(label=label, seed=seed, outcome='error', tb=traceback.format_exc())


def summarize(res):
    S = {}
    for r in res: S.setdefault(r['label'], []).append(r)
    rows = []
    for l, rr in S.items():
        comp = [r for r in rr if r['outcome'] == 'complete']; laps = [x for r in comp for x in r['lap_times_s'][1:]]
        rows.append(dict(label=l, done='%d/%d' % (len(comp), len(rr)), contact=sum(r.get('contact', False) for r in rr),
                         wall=sum(r['outcome'] == 'collision' for r in rr), stalled=sum(r['outcome'] in ('stalled', 'timeout') for r in rr),
                         lap=round(float(np.median(laps)), 2) if laps else None, minclr=round(min(r.get('min_clearance_m', 0) for r in rr) * 100, 1),
                         mingap=min([r['mingap'] for r in rr if r.get('mingap') is not None] or [None]) if any(r.get('mingap') is not None for r in rr) else None,
                         n_stop=sum(r.get('n_stop', 0) for r in rr), t_stop=round(sum(r.get('t_stop', 0.) for r in rr), 1),
                         follow=[r.get('follow_lim_frac') for r in rr], ends=[(r['outcome'], r.get('cloc')) for r in rr if r['outcome'] != 'complete'][:3]))
    return rows


def run(jobs, workers, laps, seeds):
    from multiprocessing import get_context
    J = [(j['label'], j.get('plant', {}), j.get('pol', {}), j.get('opp'), j.get('stop', 'priv'), s, laps) for j in jobs for s in seeds]
    with get_context('fork').Pool(workers, maxtasksperchild=4) as pool: res = list(pool.imap_unordered(job, J))
    Sm = summarize(res); order = [j['label'] for j in jobs]; Sm.sort(key=lambda r: order.index(r['label']))
    return res, Sm


if __name__ == '__main__':
    if not os.environ.get('MZK_MAP'): raise SystemExit('[STOP] MZK_MAP not set')
    if len(sys.argv) == 7 and sys.argv[1] == 'run':
        out, workers, laps = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); seeds = [int(x) for x in sys.argv[5].split(',')]
        assert workers <= 4, 'workers <= 4'
        jobs = json.loads(Path(sys.argv[6]).read_text()); t0 = time.time()
        res, Sm = run(jobs, workers, laps, seeds)
        for r in res:
            if r['outcome'] == 'error': print(r['tb'])
        Path(out).write_text(json.dumps(dict(summary=Sm, results=res, wall=time.time() - t0), indent=1, default=str))
        for r in Sm: print(json.dumps(r, ensure_ascii=False, default=str))
        print('wall', round(time.time() - t0))
    elif len(sys.argv) == 4 and sys.argv[1] == 'gate2':
        gate2(sys.argv[2], sys.argv[3])
    elif len(sys.argv) in (4, 5) and sys.argv[1] == 'gate':
        gate(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) == 5 else None)
    elif len(sys.argv) >= 7 and sys.argv[1] == 'jobs':
        st = [a.split('=', 1)[1] for a in sys.argv[6:] if a.startswith('STOP=')]
        st = st[-1].split(',') if st else ['priv']
        st = st if len(st) > 1 else (None if st[0] == 'none' else st[0])
        mkjobs(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5].split(','), [tuple(a.split('=', 1)) for a in sys.argv[6:] if not a.startswith('STOP=')], stop=st)
    else: raise SystemExit(__doc__)
