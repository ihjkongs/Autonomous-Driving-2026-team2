"""HJ87 frontal-clearance speed governor "D" (SOLO qualifying only; replaces the V2f following guard inside 87 simulation systems).
numpy-only, no torch / ROS import: the same function can later be dropped into a real-car node (NOT done here; the node is untouched).

governor_limit(obs, policy_steer, params=None, memory=None) -> (speed_limit_mps, debug)
  obs          : the policy's 4321 input = 4 chronological 1080-beam scans (newest last) + measured ego speed (m/s, as the policy sees it).
  policy_steer : the policy's steering command (rad, +left), BEFORE any actuator effect.
  Nothing else is read (no map, no pose).
  1. Corridor distance d (m, from the front bumper): newest scan only. Each valid beam endpoint (lidar frame) is tested against a
     body-width corridor (half width = half body width + margin) that follows the circular arc of the commanded curvature
     kappa = tan(steer)/L, AND the arc of the speed-dependent understeered curvature kappa*(1+K_sim v^2)/(1+K_us v^2) (12/1 sysid:
     K_us .05-.06 vs simulator .008), d = min over both arcs of (arc length to the first beam inside the corridor) - sensor_to_bumper.
     Why a bent corridor and not a fixed +-angle fan: on the narrow qualifying map a fixed fan sees the side walls of every corner and the
     outer wall of every hairpin while the car is correctly turning (false cuts); the bent corridor follows the commanded path, so a clear
     straight or a correctly-steered corner gives a long d, while a wall/obstacle on the path (hairpin overshoot, island tip, wall ahead,
     static box) gives a short d. The understeer arc covers the real car's weaker-than-commanded turning at speed (12/1 crashes).
  2. Speed limit  v_lim = (1/sigma) * sqrt(2 a max(0, d - d0 - v_true t_r)),  v_true = sigma * measured speed
     sigma >= 1.13 (real ground speed / commanded-measured speed), a <= 2.5 m/s^2 (< command decel limit 3.0), t_r >= 0.13 s.
  3. Stop latch: d < latch_m (0.5 m) -> limit 0 and latched until reset_memory() (real car: user reset; simulation: episode end).
  4. Invalid input: wrong shape / non-finite obs or steer -> 0 (same as V2f, not latched). Invalid beams (<= invalid_low, >= invalid_high,
     non-finite) are not obstacles; if more than invalid_frac_max of the forward sector (|bearing| <= invalid_sector_deg) is invalid the
     scene is treated as unknown and the limit is capped at invalid_cap_mps (conservative).
The governor never raises speed: callers take min(policy speed, limit). limit = +inf means "no constraint"."""
import numpy as np

BEAMS = 1080
FOV = 4.7
THETA = -2.35 + np.arange(BEAMS) * FOV / (BEAMS - 1)          # same beam model as the simulator / V2f / deployed policy_input
COS, SIN = np.cos(THETA), np.sin(THETA)

DEFAULT_PARAMS = dict(
    wheelbase_m=.33,                 # simulator length_f + length_r; 12/1 sysid used L = 0.33
    half_width_m=.155,               # half body width (0.31 m)
    margin_m=.03,                    # corridor margin per side
    sensor_to_bumper_m=.13,          # front bumper 0.13 m ahead of the lidar (V2f value)
    horizon_m=8.,                    # arc length examined
    max_arc_rad=np.pi,               # never look around more than half a circle
    understeer_K=.03,                # s^2/m^2 used by D (sysid 12/1 K .05-.06; DR range .03-.07): lower end, see design.json
    sim_K=.008,                      # simulator single-track understeer (reference of the extra understeer)
    sigma=1.13,                      # real ground speed / measured(commanded) speed (12/1 sysid 1.13-1.15)
    decel_mps2=2.0,                  # braking assumed by the limit (command decel limit 3.0; simulator vehicle decel is randomized 2.0-3.5)
    reaction_s=.3,                   # >= 0.13; speed path: real ERPM delay 20-50 ms + tau .24-.32 s, simulator delay .05-.2 + tau .15-.4 -> 0.3
    standstill_m=.3,                 # d0: planned stop distance in front of the bumper
    latch_m=.5,                      # stop latch distance
    escape_arcs=25, frontal_deg=45., tangent_beams=3, continuity_m=.25,
    invalid_low_m=.02, invalid_high_m=29.9,
    invalid_sector_deg=20., invalid_frac_max=.5, invalid_cap_mps=1.0,
)


def new_memory():
    return dict(latched=False, latch_step=None, step=0)


def _arc(x, y, k, p, w):
    """(mask of points inside the body corridor along curvature k, arc length s, unit path tangent at each point (tx, ty))."""
    if abs(k) < 1e-3:
        m = (x > 0.) & (np.abs(y) <= w) & (x <= p['horizon_m'])
        return m, x, np.ones_like(x), np.zeros_like(x)
    sg = 1. if k > 0 else -1.
    R = 1. / abs(k)
    yy = sg * y
    cx, cy = x, yy - R
    rad = np.hypot(cx, cy)
    phi = np.mod(np.arctan2(cx, -cy), 2 * np.pi)
    s = phi * R
    m = (np.abs(rad - R) <= w) & (phi <= p['max_arc_rad']) & (s <= p['horizon_m'])
    return m, s, np.cos(phi), sg * np.sin(phi)


def corridor_distance(scan, steer, speed_true, p):
    """d (m from bumper) = min(d_escape, d_frontal) for the newest scan (1080 ranges, lidar frame).
    d_escape : MAX over a curvature grid spanning the reachable range [-kmax(v), kmax(v)] (kmax = tan(0.48)/L with the understeer factor
               (1+K_sim v^2)/(1+K v^2)) of the corridor length -> short only if NO steering choice leaves a free body corridor
               (wall dead ahead, hairpin entered too fast for the effective turning radius, blocked passage).
    d_frontal: MIN over the commanded arc and its understeered arc of the distance to the first corridor hit whose surface is FRONTAL
               (local surface tangent from beams +-3 makes >= frontal_deg with the path tangent) -> a box / wall the car is actually
               heading at is seen early, while side walls grazed by a slightly mis-curved arc (parallel surfaces) are ignored.
    Returns (d, dict(d_escape, d_frontal), valid-beam mask)."""
    r = np.asarray(scan, dtype=np.float64)
    ok = np.isfinite(r) & (r > p['invalid_low_m']) & (r < p['invalid_high_m'])
    X = np.where(ok, r * COS, np.nan)
    Y = np.where(ok, r * SIN, np.nan)
    j = p['tangent_beams']
    tx = np.roll(X, -j) - np.roll(X, j)
    ty = np.roll(Y, -j) - np.roll(Y, j)
    tn = np.hypot(tx, ty)
    cont = np.abs(np.roll(r, -j) - np.roll(r, j)) < p['continuity_m']
    x, y = X[ok], Y[ok]
    tx, ty, tn, cont = tx[ok], ty[ok], tn[ok], cont[ok]
    w = p['half_width_m'] + p['margin_m']
    v2 = speed_true * speed_true
    us = (1. + p['sim_K'] * v2) / (1. + p['understeer_K'] * v2)
    kmax = np.tan(.48) / p['wheelbase_m'] * us
    best = -np.inf
    for k in np.linspace(-kmax, kmax, int(p['escape_arcs'])):
        m, s, _, _ = _arc(x, y, k, p, w)
        dk = float(s[m].min()) - p['sensor_to_bumper_m'] if m.any() else np.inf
        best = max(best, dk)
        if best == np.inf:
            break
    k_cmd = float(np.tan(np.clip(steer, -1.2, 1.2)) / p['wheelbase_m'])
    cf = np.cos(np.deg2rad(p['frontal_deg']))
    front = np.inf
    for k in (k_cmd, k_cmd * us):
        m, s, px, py = _arc(x, y, k, p, w)
        with np.errstate(invalid='ignore', divide='ignore'):
            inc = np.abs(tx * px + ty * py) / tn          # |cos| between surface tangent and path tangent
        fr = m & cont & np.isfinite(inc) & (inc <= cf)
        if fr.any():
            front = min(front, float(s[fr].min()) - p['sensor_to_bumper_m'])
    return min(best, front), dict(d_escape=best, d_frontal=front), ok


def governor_limit(obs, policy_steer, params=None, memory=None):
    p = DEFAULT_PARAMS if params is None else params
    obs = np.asarray(obs)
    if obs.shape != (4321,) or not np.isfinite(obs).all() or not np.isfinite(policy_steer):
        return 0., dict(valid=False, reason='nonfinite_or_bad_shape', d=None, latched=bool(memory and memory['latched']))
    if memory is not None:
        memory['step'] += 1
    scan = obs[3240:4320]
    v_true = p['sigma'] * max(0., float(obs[4320]))
    d, arcs, ok = corridor_distance(scan, float(policy_steer), v_true, p)
    sector = np.abs(THETA) <= np.deg2rad(p['invalid_sector_deg'])
    inv_frac = float(1. - ok[sector].mean())
    limit = np.inf
    if np.isfinite(d):
        limit = float(np.sqrt(2. * p['decel_mps2'] * max(0., d - p['standstill_m'] - v_true * p['reaction_s'])) / p['sigma'])
    if inv_frac > p['invalid_frac_max']:
        limit = min(limit, p['invalid_cap_mps'])
    latched_now = False
    if memory is not None:
        if not memory['latched'] and d < p['latch_m']:
            memory['latched'] = True
            memory['latch_step'] = memory['step']
            latched_now = True
        if memory['latched']:
            limit = 0.
    elif d < p['latch_m']:
        limit = 0.
    return limit, dict(valid=True, d=d, d_escape=arcs['d_escape'], d_frontal=arcs['d_frontal'], invalid_frac=inv_frac,
                       latched=bool(memory['latched']) if memory is not None else bool(d < p['latch_m']), latched_now=latched_now)


# Node-hook compatible alias (deploy runtime GuardHook calls module.guard_speed(obs, steer, params, memory) and module.new_memory());
# a later real-car integration would use guard_variant 'custom' with this file + a JSON params file. NOT installed anywhere by 87.
guard_speed = governor_limit


def apply_speed(policy_speed, limit):
    """min(), never raises; non-finite policy speed -> 0."""
    if not np.isfinite(policy_speed):
        return 0.
    return float(min(policy_speed, limit)) if np.isfinite(limit) else float(policy_speed)


def _selftest():
    p = DEFAULT_PARAMS
    free = np.full(4321, 10.); free[4320] = 3.
    # open straight 10 m everywhere -> d ~ 10-0.13 capped by horizon (inf) -> no constraint? walls 10 m -> limit high
    lim, dbg = governor_limit(free, 0., p, new_memory()); assert lim > 5., (lim, dbg)
    # corridor: side walls at +-0.5 m, no wall ahead -> unconstrained
    sc = np.full(BEAMS, 29.95)
    with np.errstate(divide='ignore'):
        side = np.where(np.abs(SIN) > 1e-6, .5 / np.abs(SIN), np.inf)
    sc = np.minimum(sc, side)
    o = np.r_[np.tile(sc, 4), 3.]
    lim, dbg = governor_limit(o, 0., p, new_memory()); assert not np.isfinite(dbg['d']) or dbg['d'] > 7., dbg
    # wall 2 m ahead -> limited, wall 0.6 m ahead (d=.47) -> latched 0 and stays 0 after the wall disappears
    wall = sc.copy(); front = np.abs(THETA) < .3; wall[front] = np.minimum(wall[front], 2. / np.cos(THETA[front]))
    lim2, d2 = governor_limit(np.r_[np.tile(wall, 4), 3.], 0., p, new_memory()); assert 0. < lim2 < 3., (lim2, d2)
    near = sc.copy(); near[front] = np.minimum(near[front], .6 / np.cos(THETA[front]))
    mem = new_memory(); l3, _ = governor_limit(np.r_[np.tile(near, 4), 1.], 0., p, mem); assert l3 == 0. and mem['latched']
    l4, _ = governor_limit(o, 0., p, mem); assert l4 == 0.
    # turning left with a wall straight ahead at 1.2 m: commanded arc (max steer) avoids it, understeer arc at 1 m/s nearly the same
    l5, d5 = governor_limit(np.r_[np.tile(np.where(front, 1.2 / np.cos(THETA), sc), 4), 1.], .48, p, new_memory())
    # invalid / non-finite
    bad = o.copy(); bad[100] = np.nan; assert governor_limit(bad, 0., p, new_memory())[0] == 0.
    assert governor_limit(o[:-1], 0., p, new_memory())[0] == 0.
    inv = o.copy(); inv[3240:4320][np.abs(THETA) < .5] = 0.; assert governor_limit(inv, 0., p, new_memory())[0] <= p['invalid_cap_mps']
    assert apply_speed(4., 2.) == 2. and apply_speed(1., 2.) == 1. and apply_speed(4., np.inf) == 4.
    # monotone: never raises
    for v in np.linspace(0, 6, 7):
        for st in (-.48, 0., .3):
            lim, _ = governor_limit(np.r_[np.tile(wall, 4), v], st, p, new_memory())
            assert apply_speed(v, lim) <= v + 1e-12
    print('selftest ok', round(lim2, 3), round(d2['d'], 3), 'turn d', round(d5['d'], 2), 'lim', round(l5, 2))


if __name__ == '__main__':
    _selftest()
