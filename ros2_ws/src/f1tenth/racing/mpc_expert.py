"""MPC teacher: follows the minimum-lap-time racing line (tools/mapping/raceline_ocp.py) with a nonlinear MPC
(CasADi + IPOPT) built on the simulator's own vehicle model, instead of Stanley.

Why: the Stanley teacher does not know the steering limit, the delay or the car's dynamics. On a line that uses
100% of the measured steering it saturates in the hairpins after a small error, and where the line brakes while
turning (s 25-28 on QUAL1201) the sim car's rear steps out (braking moves load to the front axle): 55 of 96
episodes crash with the v4 randomization. The MPC looks 1.2 s ahead with the limits as constraints.

Model: the gym single-track model (installation/f1tenth_gym/envs/dynamic_models.py vehicle_dynamics_st, linear
tyres with longitudinal load transfer, parameters configs/task/dynamic.yaml) in the Frenet frame of the racing
line (s along, e left offset, ep = yaw - line heading):
    ds/dt = v cos(ep + b) / (1 - kr e),  de/dt = v sin(ep + b),  dep/dt = r - kr ds/dt
    dr/dt, db/dt: gym formulas with the acceleration a (load transfer),  dv/dt = a,  dd/dt = u (steering rate)
The yaw and slip modes settle in 7-40 ms at low speed, below the 50 ms step, so the steps are integrated with
2-stage Radau IIA collocation (implicit, L-stable, 3rd order) rather than explicit Runge-Kutta.
Constraints: |d| <= steering limit(v) (sim table, configs/task/f1tenth.yaml) x this episode's scale,
|u| <= 2.65 rad/s, a in [-a_brk, a_acc] x accel_margin x this episode's scale, v <= v_max,
walls: lo(s) + margin <= e <= hi(s) - margin (soft).
Cost: (v - v_line(s))^2, e^2, (ep + b)^2, u^2, a^2, slack.
Delay: the command acts after the delay (sim steering buffer + this episode's extra steps): the state is first
predicted that far with the same model and the steering that is already on its way.
Privileged, like StanleyExpert: true pose and sim state; with priv=True also the episode's limit scales and delay.
"""
import numpy as np
import casadi as ca

GRAV = 9.81


def wall_bounds(line, map_png=None, map_yaml=None, max_d=2.0, step=0.01, occ=None, res=None, origin=None):
    """free interval along the normal of every racing-line point, from the map image (or occ, a bool wall mask
    with row 0 at the top, its resolution and origin): hi (left edge, + = left of the line) and lo (right edge).
    Normally lo < 0 < hi (the walls on each side). Where a wall covers the line point itself (v9: a panel pushed
    over the line), the nearest free interval beside it: then lo and hi have the same sign and the MPC has to
    go around (lo + margin <= e <= hi - margin)."""
    if occ is None:
        import cv2
        from ruamel.yaml import YAML
        m = YAML().load(open(map_yaml))
        occ = cv2.imread(map_png, cv2.IMREAD_GRAYSCALE) < 128
        res, origin = float(m['resolution']), m['origin']
    H, W = occ.shape; ox, oy = float(origin[0]), float(origin[1])
    n_side = int(round(max_d / step))
    d = np.arange(-n_side, n_side + 1) * step; i0 = n_side
    nx, ny = -np.sin(line.psi), np.cos(line.psi)
    X = line.x[:, None] + nx[:, None] * d[None]; Y = line.y[:, None] + ny[:, None] * d[None]
    c = np.clip(((X - ox) / res).astype(int), 0, W - 1)
    r = np.clip((H - 1 - (Y - oy) / res).astype(int), 0, H - 1)
    hit = occ[r, c]
    R, Lf = hit[:, i0 + 1:], hit[:, :i0][:, ::-1]
    hi = np.where(R.any(1), (R.argmax(1) + 1) * step, max_d)
    lo = -np.where(Lf.any(1), (Lf.argmax(1) + 1) * step, max_d)
    for k in np.where(hit[:, i0])[0]:  # line point inside a wall: nearest free run
        f = ~hit[k]
        edges = np.flatnonzero(np.diff(np.r_[0, f.astype(np.int8), 0]))
        runs = [(a_, b_ - 1) for a_, b_ in zip(edges[::2], edges[1::2])]
        if not runs:
            hi[k] = lo[k] = 0.0; continue
        a_, b_ = min(runs, key=lambda ab: (min(abs(ab[0] - i0), abs(ab[1] - i0)), -(ab[1] - ab[0])))
        lo[k], hi[k] = d[a_], d[b_]
    return hi, lo


def lateral(v, d, r, b, a, p):
    """gym vehicle_dynamics_st yaw acceleration and slip rate (works on numpy floats and casadi symbols)."""
    mu, m, I, lf, lr, h, Cf, Cr = p['mu'], p['m'], p['I'], p['length_f'], p['length_r'], p['h'], p['C_Sf'], p['C_Sr']
    Ff, Fr = GRAV * lr - a * h, GRAV * lf + a * h
    rd = (mu * m / (I * (lf + lr))) * (lf * Cf * Ff * d + (lr * Cr * Fr - lf * Cf * Ff) * b
                                       - (lf * lf * Cf * Ff + lr * lr * Cr * Fr) * (r / v))
    bd = (mu / (v * (lr + lf))) * (Cf * Ff * d - (Cr * Fr + Cf * Ff) * b + (Cr * Fr * lr - Cf * Ff * lf) * (r / v)) - r
    return rd, bd


RADAU_A = np.array([[5 / 12, -1 / 12], [3 / 4, 1 / 4]])


class MPCExpert:
    def __init__(self, line, map_png, map_yaml, steer_v, steer_rad, dyn, a_acc=5.0, a_brk=6.0, v_max=8.0,
                 N=24, dt=0.05, delay=0.05, accel_margin=0.95, rate=2.65, wall_margin=0.22,
                 w_v=1.0, w_e=2.0, w_ep=1.0, w_u=0.02, w_a=0.005, w_b=0.0, w_slack=2000.0, priv=True, steer_scale=1.0, accel_scale=1.0,
                 objective='track', w_prog=1.0, w_e_prog=0.05, a_lat=9.0, w_term=200.0, a_lat_track=None):
        """objective 'track': follow the racing line and its speed profile (MPC).
        'progress' (MPCC-style, racing/README.md): maximize the distance travelled along the line in the horizon,
        free to leave the line inside the walls; |v r| <= a_lat (real-car grip, the sim tyres do not saturate) and
        the speed at the end of the horizon <= the line's planned speed there (so it can still brake for what
        lies beyond the horizon).
        a_lat_track: with 'track', also |v r| <= a_lat_track x grip_scale (soft; grip_scale = this episode's
        real_grip_scale when privileged). The sim tyres never saturate, so without it the
        teacher may weave at 15+ m/s^2 when the delay is long; the real car does ~9.2 (racing/README.md)."""
        self.objective = objective; self.grip_scale = 1.0
        self.line, self.N, self.dt, self.delay = line, int(N), dt, delay
        N = self.N
        self.steer_v, self.steer_rad = np.asarray(steer_v, float), np.asarray(steer_rad, float)
        self.a_acc, self.a_brk = a_acc, a_brk
        self.v_max, self.dyn = v_max, {k: float(dyn[k]) for k in ('mu', 'm', 'I', 'length_f', 'length_r', 'h', 'C_Sf', 'C_Sr')}
        self.priv = priv  # RaceEnv sets steer_scale / accel_scale / delay of the episode (privileged, like the pose)
        # without priv: the assumed scales (e.g. 0.9 = the weakest car of the randomization, a teacher the student can copy)
        self.steer_scale, self.accel_scale, self.base_delay = steer_scale, accel_scale, delay
        L = line; p = self.dyn
        # tables over 3 laps so s0 + horizon never leaves them (s0 is kept in [0, length))
        s3 = np.concatenate([L.s - L.length, L.s, L.s + L.length, [2 * L.length]])
        rep = lambda a: np.concatenate([a, a, a, a[:1]])
        self._rep, self.wall_margin = rep, wall_margin
        f_k = ca.interpolant('k', 'linear', [s3], rep(L.kappa))
        f_v = ca.interpolant('v', 'linear', [s3], rep(np.minimum(L.v, v_max)))
        # wall bounds are solver parameters (parametric interpolants), so set_walls() can switch maps per episode
        # (v9: deformed walls) without rebuilding the solver
        f_hi_p = ca.interpolant('hi', 'linear', [s3]); f_lo_p = ca.interpolant('lo', 'linear', [s3])
        self._map_cache = {}
        self.set_walls(*self.walls_for(map_png, map_yaml))
        f_cap = ca.interpolant('cap', 'linear', [list(np.r_[self.steer_v, 20.0])], list(np.r_[self.steer_rad, self.steer_rad[-1]]))
        self.f_cap = f_cap
        # the sim also clips the steering to the angle that gives real_grip of lateral acceleration (utils/env.py,
        # x this episode's grip scale = P[nx + 2]): the same cap in the prediction, so the plan is one the sim allows
        self.real_grip = dyn.get('real_grip', None)
        if self.real_grip is not None:
            from utils.env import steady_curvature_gain
            gv = np.linspace(0.5, 12.0, 116)
            self.f_gain = ca.interpolant('gain', 'linear', [list(gv)], list(steady_curvature_gain(gv, dyn)))

        def f(x, u):  # x = s, e, ep, v, d, r, b;  u = steering rate, acceleration
            s, e, ep, v, d, r, b = (x[i] for i in range(7))
            kr = f_k(s)
            sd = v * ca.cos(ep + b) / (1 - kr * e)
            rd, bd = lateral(v, d, r, b, u[1], p)
            return ca.vertcat(sd, v * ca.sin(ep + b), r - kr * sd, u[1], u[0], rd, bd)

        nx = 7
        opti = ca.Opti()
        X = opti.variable(nx, N + 1); U = opti.variable(2, N); S = opti.variable(N)
        prog = objective == 'progress'
        K = [opti.variable(nx, N) for _ in range(2)]  # Radau stage derivatives
        P = opti.parameter(nx + 3)  # state, steering-limit scale, acceleration-limit scale, grip scale
        PH = opti.parameter(len(s3)); PL = opti.parameter(len(s3))  # wall bounds (with the margin) over 3 laps
        f_hi = lambda s_: f_hi_p(s_, PH); f_lo = lambda s_: f_lo_p(s_, PL)
        opti.subject_to(X[:, 0] == P[:nx])
        J = 0
        for k in range(N):
            xk, uk = X[:, k], U[:, k]
            for i in range(2):
                xi = xk + dt * (RADAU_A[i, 0] * K[0][:, k] + RADAU_A[i, 1] * K[1][:, k])
                opti.subject_to(K[i][:, k] == f(xi, uk))
            opti.subject_to(X[:, k + 1] == xk + dt * (0.75 * K[0][:, k] + 0.25 * K[1][:, k]))
            x1 = X[:, k + 1]
            s1, e1, ep1, v1, d1, b1 = x1[0], x1[1], x1[2], x1[3], x1[4], x1[6]
            cap = f_cap(v1) * P[nx]
            if self.real_grip is not None:
                vg = ca.fmax(v1, 0.5)
                cap = ca.fmin(cap, self.real_grip * P[nx + 2] / (vg * vg * self.f_gain(vg)))
            opti.subject_to(opti.bounded(-cap, d1, cap))
            opti.subject_to(e1 <= f_hi(s1) + S[k]); opti.subject_to(e1 >= f_lo(s1) - S[k])
            if prog:
                opti.subject_to(f_k(s1) * e1 <= 0.8)  # keep away from the centre of curvature of the reference
                opti.subject_to(opti.bounded(-a_lat - S[k], v1 * x1[5], a_lat + S[k]))
                J += w_e_prog * e1 ** 2 + w_u * uk[0] ** 2 + w_a * uk[1] ** 2 + w_slack * S[k] ** 2
            else:
                if a_lat_track is not None:
                    opti.subject_to(opti.bounded(-a_lat_track * P[nx + 2] - S[k], v1 * x1[5], a_lat_track * P[nx + 2] + S[k]))
                J += (w_v * (v1 - f_v(s1)) ** 2 + w_e * e1 ** 2 + w_ep * (ep1 + b1) ** 2 + w_b * b1 ** 2
                      + w_u * uk[0] ** 2 + w_a * uk[1] ** 2 + w_slack * S[k] ** 2)
        if prog:
            St = opti.variable()
            opti.subject_to(St >= 0)
            opti.subject_to(X[3, N] <= f_v(X[0, N]) + St)
            J += -w_prog * (X[0, N] - X[0, 0]) + w_term * St ** 2
            self._St = St
        opti.subject_to(S >= 0)
        opti.subject_to(opti.bounded(-rate, U[0, :], rate))
        opti.subject_to(opti.bounded(-a_brk * accel_margin * P[nx + 1], U[1, :], a_acc * accel_margin * P[nx + 1]))
        opti.subject_to(opti.bounded(0.6, X[3, :], v_max))
        opti.minimize(J)
        opti.solver('ipopt', {'print_time': False, 'expand': True},
                    {'print_level': 0, 'max_iter': 80, 'tol': 1e-4, 'acceptable_tol': 1e-2, 'acceptable_iter': 3, 'sb': 'yes'})
        self.solver = opti.to_function('mpc', [P, PH, PL, X, U, S, K[0], K[1]], [X, U, S, K[0], K[1]])
        self.reset()

    def walls_for(self, map_png, map_yaml):
        """wall bounds of a map along the line (cached per map file)."""
        if map_png not in self._map_cache:
            self._map_cache[map_png] = wall_bounds(self.line, map_png, map_yaml)
        return self._map_cache[map_png]

    def set_walls(self, hi, lo):
        """use these wall bounds (free distance left > 0 / right < 0 of every line point) from now on."""
        self.hi, self.lo = hi, lo
        self.p_hi, self.p_lo = self._rep(hi - self.wall_margin), self._rep(lo + self.wall_margin)

    def reset(self):
        self.Xw = None; self.Uw = None; self.Kw = None; self.i = None; self.n_fail = 0

    def _predict(self, x0, t, d_target):
        """roll the Frenet state forward t seconds: steering moves to d_target at the rate limit, speed held.
        d_target: one angle, or the commands still on their way, oldest first: the first is the target for the time
        left after the others, each of the others for one control step (25 ms)."""
        L, p = self.line, self.dyn
        s, e, ep, v, d, r, b = x0
        n = max(1, int(round(t / 0.0025))); h = t / n
        tg = np.atleast_1d(np.asarray(d_target, float))
        t_first = max(t - 0.025 * (len(tg) - 1), 0.0)
        for i in range(n):
            ti = i * h
            d_target = tg[min(len(tg) - 1, 0 if ti < t_first else 1 + int((ti - t_first) / 0.025))]
            kr = np.interp(s % L.length, L.s, L.kappa)
            sd = v * np.cos(ep + b) / (1 - kr * e)
            rd, bd = lateral(v, d, r, b, 0.0, p)
            s, e, ep, r, b = s + h * sd, e + h * v * np.sin(ep + b), ep + h * (r - kr * sd), r + h * rd, b + h * bd
            d += float(np.clip(d_target - d, -2.65 * h, 2.65 * h))
        return np.array([s, e, ep, v, d, r, b])

    def __call__(self, x, y, yaw, speed, prev_steer, steer_now=0.0, yaw_rate=0.0, slip=0.0, pending=None, pending_v=None):
        """returns (steer command rad, speed command m/s). prev_steer: the last steering command (rad);
        steer_now, yaw_rate, slip: the sim car's state."""
        L = self.line
        self.i = L.nearest(x, y, self.i)
        i = self.i
        dx, dy = x - L.x[i], y - L.y[i]
        c, sn = np.cos(L.psi[i]), np.sin(L.psi[i])
        s = (L.s[i] + c * dx + sn * dy) % L.length
        e = -sn * dx + c * dy
        ep = (yaw - L.psi[i] + np.pi) % (2 * np.pi) - np.pi
        v = max(speed, 0.6)
        if pending_v:
            # speed commands still in the extra-delay queue (privileged): the new command reaches the sim's speed
            # controller only after them, at the speed they leave. Without this, with 50 ms of queue the braking
            # command was set against a speed the car no longer had, and half of the planned braking was lost
            # (QUAL1201 s 26-30: planned -5 m/s^2, got ~-2.8, 16/24 wall contacts at 100 ms delay)
            lo, hi = -self.a_brk * self.accel_scale, self.a_acc * self.accel_scale
            for c in pending_v:
                for _ in range(2):  # 2 physics substeps per control step
                    kp = 10.0 * 9.51 / 9.0 if c >= v else 10.0 * 9.51 / 8.0
                    v = max(v + 0.0125 * float(np.clip(kp * (c - v), lo, hi)), 0.6)
        cap = float(self.f_cap(v)) * self.steer_scale
        if self.real_grip is not None:
            vg = max(v, 0.5)
            cap = min(cap, self.real_grip * self.grip_scale / (vg * vg * float(self.f_gain(vg))))
        if speed < 0.6:  # the gym is kinematic below 0.5 m/s: start the dynamic model from its steady state
            yaw_rate, slip = v * np.tan(steer_now) / 0.35, np.arctan(np.tan(steer_now) * 0.15 / 0.35)
        # pending (privileged): steering commands not applied yet, oldest first (sim buffer, then the extra-delay
        # queue); without it the whole delay is predicted with the last command, wrong when 2+ commands are queued
        tg = float(np.clip(prev_steer, -cap, cap)) if pending is None else np.clip(np.asarray(pending, float), -cap, cap)
        x0 = self._predict(np.array([s, e, ep, v, steer_now, yaw_rate, slip]), self.delay, tg)
        x0[0] %= L.length
        x0[4] = float(np.clip(x0[4], -cap, cap))
        N, dt = self.N, self.dt
        if self.Xw is None or abs(self.Xw[0, 0] - x0[0]) > 2.0:  # cold start: along the line at the current speed
            self.Xw = np.tile(x0[:, None], (1, N + 1)); self.Xw[0] = x0[0] + v * dt * np.arange(N + 1)
            self.Xw[1:3] = 0; self.Uw = np.zeros((2, N)); self.Kw = np.zeros((7, N)); self.Kw[0] = v
        Xg = self.Xw.copy(); Xg[:, 0] = x0
        if Xg[0, 1] - x0[0] > L.length / 2: Xg[0] -= L.length  # keep the guess next to x0 across the lap wrap
        if x0[0] - Xg[0, 1] > L.length / 2: Xg[0] += L.length
        try:
            Xs, Us, _, K0, K1 = self.solver(np.r_[x0, self.steer_scale, self.accel_scale, self.grip_scale], self.p_hi, self.p_lo, Xg, self.Uw, np.zeros(N), self.Kw, self.Kw)
            Xs, Us, K0 = np.array(Xs), np.array(Us), np.array(K0)
            if not np.all(np.isfinite(Xs)):
                raise RuntimeError
        except RuntimeError:
            self.n_fail += 1; self.Xw = None
            return float(np.clip(prev_steer, -cap, cap)), max(speed - 0.5, 0.5)
        # warm start for the next call: shift by one step (the call comes every 25 ms of the 50 ms step: close enough)
        self.Xw = np.c_[Xs[:, 1:], Xs[:, -1:]]; self.Xw[0, -1] = Xs[0, -1] + Xs[3, -1] * dt
        self.Uw = np.c_[Us[:, 1:], Us[:, -1:]]; self.Kw = np.c_[K0[:, 1:], K0[:, -1:]]
        steer = float(Xs[4, 1])
        a = float(Us[1, 0])
        kp = 10.0 * 9.51 / 9.0 if a >= 0 else 10.0 * 9.51 / 8.0  # gym speed controller gains (utils/env.py)
        v_cmd = float(Xs[3, 0] + a / kp)  # the gym's proportional speed controller then accelerates at ~a
        return steer, float(np.clip(v_cmd, 0.5, self.v_max))
