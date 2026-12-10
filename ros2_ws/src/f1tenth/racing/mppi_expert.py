"""MPPI teacher (model predictive path integral control): samples K control sequences around the current plan,
rolls them out with the simulator's vehicle model (numpy, all samples at once), and moves the plan towards the
low-cost samples (weights exp(-cost / lambda)).

Same model and privileged information as racing/mpc_expert.py (gym single-track model with load transfer in the
Frenet frame of the racing line; the episode's steering / acceleration scales and delay). Differences to the
gradient-based MPC / MPCC: the cost can be discontinuous (a wall hit ends the rollout's progress), and no solver can
fail; the price is sampling noise in the commands.

Controls: steering target (the sim moves the wheels towards it at 2.65 rad/s, clipped to the speed-dependent limit)
and acceleration. Cost: -progress along the line, wall hit (stops progress, large penalty), closeness to the walls,
|v r| above a_lat, speed at the end of the horizon above the line's planned speed, control changes.
The yaw / slip modes are stiff at low speed, so they are stepped with backward Euler (a 2x2 linear solve).
"""
import numpy as np
from racing.mpc_expert import wall_bounds, lateral, GRAV


class MPPIExpert:
    def __init__(self, line, map_png, map_yaml, steer_v, steer_rad, dyn, a_acc=5.0, a_brk=6.0, v_max=8.0,
                 K=768, N=24, dt=0.05, delay=0.05, accel_margin=0.95, wall_margin=0.30, a_lat=10.0,
                 sigma_d=0.15, sigma_a=2.5, lam=1.0, iters=2, knots=6, w_prog=10.0, w_wall=300.0, w_near=20.0, w_alat=5.0,
                 w_term=20.0, w_dd=2.0, w_da=0.01, w_e=1.0, priv=True, steer_scale=1.0, accel_scale=1.0, seed=0):
        self.line, self.K, self.N, self.dt, self.delay = line, int(K), int(N), dt, delay
        self.steer_v, self.steer_rad = np.asarray(steer_v, float), np.asarray(steer_rad, float)
        self.v_max, self.a_acc, self.a_brk, self.accel_margin = v_max, a_acc, a_brk, accel_margin
        self.dyn = {k: float(dyn[k]) for k in ('mu', 'm', 'I', 'length_f', 'length_r', 'h', 'C_Sf', 'C_Sr')}
        self.priv = priv
        self.steer_scale, self.accel_scale, self.base_delay = steer_scale, accel_scale, delay
        self.wall_margin, self.a_lat, self.sig = wall_margin, a_lat, np.array([sigma_d, sigma_a])
        self.lam, self.iters = lam, int(iters)
        # smooth noise: independent values at `knots` points of the horizon, linearly interpolated (white noise per
        # step would be dominated by the control-change cost, and the plan would never move)
        kn = np.linspace(0, self.N - 1, int(knots)); t = np.arange(self.N)
        self.interp = np.stack([np.interp(t, kn, np.eye(int(knots))[j]) for j in range(int(knots))], 1)  # (N, knots)
        self.w = dict(prog=w_prog, wall=w_wall, near=w_near, alat=w_alat, term=w_term, dd=w_dd, da=w_da, e=w_e)
        L = line
        hi, lo = wall_bounds(line, map_png, map_yaml)
        self.hi, self.lo = hi, lo
        self.ts = np.r_[L.s, L.length]  # periodic tables
        per = lambda a: np.r_[a, a[0]]
        self.tk, self.tv = per(L.kappa), per(np.minimum(L.v, v_max))
        self.thi, self.tlo = per(hi - wall_margin), per(lo + wall_margin)
        self.rng = np.random.default_rng(seed)
        self.reset()

    def reset(self):
        self.U = None; self.i = None; self.n_fail = 0

    def _tab(self, tab, s):
        return np.interp(np.mod(s, self.line.length), self.ts, tab)

    def cap(self, v):
        return np.interp(v, self.steer_v, self.steer_rad) * self.steer_scale

    def _lat_step(self, v, d, r, b, a, h):
        """backward-Euler step of the (linear in r, b) yaw / slip dynamics of the gym model."""
        p = self.dyn
        mu, m, I, lf, lr, hh, Cf, Cr = p['mu'], p['m'], p['I'], p['length_f'], p['length_r'], p['h'], p['C_Sf'], p['C_Sr']
        Ff, Fr = GRAV * lr - a * hh, GRAV * lf + a * hh
        c1, c2 = mu * m / (I * (lf + lr)), mu / (lr + lf)
        a11 = -c1 * (lf * lf * Cf * Ff + lr * lr * Cr * Fr) / v
        a12 = c1 * (lr * Cr * Fr - lf * Cf * Ff)
        a21 = c2 * (Cr * Fr * lr - Cf * Ff * lf) / (v * v) - 1.0
        a22 = -c2 * (Cr * Fr + Cf * Ff) / v
        r1 = r + h * c1 * lf * Cf * Ff * d
        b1 = b + h * c2 * Cf * Ff * d / v
        m11, m12, m21, m22 = 1 - h * a11, -h * a12, -h * a21, 1 - h * a22
        det = m11 * m22 - m12 * m21
        return (m22 * r1 - m12 * b1) / det, (m11 * b1 - m21 * r1) / det

    def rollout(self, x0, U):
        """U: (K, N, 2) steering targets and accelerations -> cost (K,), states of sample 0 (for the warm plan)."""
        K, N, dt, w = U.shape[0], self.N, self.dt, self.w
        s, e, ep, v, d, r, b = (np.full(K, float(x)) for x in x0)
        s0 = s.copy(); alive = np.ones(K, bool); J = np.zeros(K)
        n_sub = 2; h = dt / n_sub
        a_lo, a_hi = -self.a_brk * self.accel_margin * self.accel_scale, self.a_acc * self.accel_margin * self.accel_scale
        for k in range(N):
            dc, a = U[:, k, 0], np.clip(U[:, k, 1], a_lo, a_hi)
            a = np.where((v >= self.v_max) & (a > 0), 0.0, a)
            for _ in range(n_sub):
                cp = self.cap(v)
                dt_ = np.clip(dc, -cp, cp)
                d = d + np.clip(dt_ - d, -2.65 * h, 2.65 * h)
                kr = self._tab(self.tk, s)
                sd = v * np.cos(ep + b) / np.maximum(1 - kr * e, 0.2)
                r, b = self._lat_step(v, d, r, b, a, h)
                s_new = s + h * sd
                e = e + h * v * np.sin(ep + b); ep = ep + h * (r - kr * sd)
                s = np.where(alive, s_new, s)  # progress stops at a wall hit
                v = np.clip(v + h * a, 0.6, self.v_max)
            hi, lo = self._tab(self.thi, s), self._tab(self.tlo, s)
            out = np.maximum(e - hi, lo - e)
            hit = out > 0
            J += w['wall'] * hit * alive
            alive &= ~hit
            J += w['near'] * np.maximum(out + 0.1, 0) ** 2 + w['e'] * e ** 2 * 0.01
            J += w['alat'] * np.maximum(np.abs(v * r) - self.a_lat, 0) ** 2
        J += w['term'] * np.maximum(v - self._tab(self.tv, s), 0) ** 2
        J -= w['prog'] * (s - s0)
        dU = np.diff(U, axis=1)
        J += w['dd'] * np.sum(dU[:, :, 0] ** 2, 1) * 100 + w['da'] * np.sum(dU[:, :, 1] ** 2, 1)
        return J

    def _predict(self, x0, t, d_target):
        """roll the Frenet state forward t seconds (the commands already sent), as MPCExpert._predict."""
        s, e, ep, v, d, r, b = (np.array([float(x)]) for x in x0)
        n = max(1, int(round(t / 0.005))); h = t / n
        for _ in range(n):
            kr = self._tab(self.tk, s)
            sd = v * np.cos(ep + b) / (1 - kr * e)
            r, b = self._lat_step(v, d, r, b, 0.0, h)
            s, e, ep = s + h * sd, e + h * v * np.sin(ep + b), ep + h * (r - kr * sd)
            d = d + np.clip(d_target - d, -2.65 * h, 2.65 * h)
        return np.array([s[0], e[0], ep[0], v[0], d[0], r[0], b[0]])

    def __call__(self, x, y, yaw, speed, prev_steer, steer_now=0.0, yaw_rate=0.0, slip=0.0):
        L = self.line
        self.i = L.nearest(x, y, self.i)
        i = self.i
        dx, dy = x - L.x[i], y - L.y[i]
        c, sn = np.cos(L.psi[i]), np.sin(L.psi[i])
        s = (L.s[i] + c * dx + sn * dy) % L.length
        e = -sn * dx + c * dy
        ep = (yaw - L.psi[i] + np.pi) % (2 * np.pi) - np.pi
        v = max(speed, 0.6)
        cap = float(self.cap(v))
        if speed < 0.6:
            yaw_rate, slip = v * np.tan(steer_now) / 0.35, np.arctan(np.tan(steer_now) * 0.15 / 0.35)
        x0 = self._predict([s, e, ep, v, steer_now, yaw_rate, slip], self.delay, float(np.clip(prev_steer, -cap, cap)))
        N, K = self.N, self.K
        if self.U is None:
            self.U = np.zeros((N, 2)); self.U[:, 0] = x0[4]
        else:  # the plan is 25 ms older (half a step): shift by half a step
            self.U = 0.5 * (self.U + np.r_[self.U[1:], self.U[-1:]])
        for _ in range(self.iters):
            eps = np.einsum('nm,kmj->knj', self.interp, self.rng.standard_normal((K, self.interp.shape[1], 2))) * self.sig
            eps[0] = 0.0  # keep the current plan as a sample
            Us = self.U[None] + eps
            J = self.rollout(x0, Us)
            wgt = np.exp(-(J - J.min()) / self.lam); wgt /= wgt.sum()
            self.U = self.U + np.einsum('k,knj->nj', wgt, eps)
            # keep the plan inside the limits (otherwise it winds up where every sample is clipped the same way)
            self.U[:, 0] = np.clip(self.U[:, 0], -0.48 * self.steer_scale, 0.48 * self.steer_scale)
            self.U[:, 1] = np.clip(self.U[:, 1], -self.a_brk * self.accel_margin * self.accel_scale,
                                   self.a_acc * self.accel_margin * self.accel_scale)
        steer = float(np.clip(self.U[0, 0], -cap, cap))
        a = float(np.clip(self.U[0, 1], -self.a_brk * self.accel_scale, self.a_acc * self.accel_scale))
        kp = 10.0 * 9.51 / 9.0 if a >= 0 else 10.0 * 9.51 / 8.0  # gym speed controller gains (utils/env.py)
        return steer, float(np.clip(speed + a / kp, 0.5, self.v_max))
