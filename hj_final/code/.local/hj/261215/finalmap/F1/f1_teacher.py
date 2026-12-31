"""F1 (12/15) COPY of src/f1tenth/hj_teacher97b.py (original untouched) for the R8 vehicle model. Changes (marked 'F1'):
 * plan lateral limit: steering limit with the R8 end stop dmax on x = k*u+b, AND a lateral-acceleration limit alat (curvature <= alat/v^2);
   params 'dmax' (default .543), 'alat' (default 8.0), plan plant default = R8 nominal (k 1.342, b -.036, Ku .0585) -> plant-agnostic labels.
 * steering inverse through the R8 chain: desired curvature -> gym angle -> undo the soft lateral cap (c*atanh, c = acap*.35/v^2, acap 10
   nominal, ratio clipped at 'cap_r' .95) -> undo understeer -> clip x to +-dmax -> u = (x-b)/k. Inverse plant = R8 nominal unless 'inv_plant'.
--- original docstring ---
97b raceline teacher (simulation / labels only; brief .local/hj/261205/BRIEF_97b_bound.md section 2). NEW file.
Privileged closed-loop controller that follows a time-optimal raceline produced by hj_bound97b.py (path_<case>.npz: P = 0.1 m
polyline of the body reference point). It knows the pose/speed (sim state) and the episode plant ctx (k, b, Ku, s, steer delay/tau);
the student never sees these (LiDAR only).
Steering: pose predicted forward by T = 0.05 (gym 2-frame steer buffer) + steer_delay*0.025 + steer_tau (+ t_extra), pure pursuit on the
  raceline with lookahead Ld = clip(l0 + lt*v, lmin, lmax) -> desired curvature kappa -> exact inverse of the plant + gym ST model:
      delta_gym = kappa * 0.35 * (1 + .008 v^2)   (gym single-track, linear tyres, checked by integration in 97b)
      x = atan(tan(delta_gym) * (1 + Ku v^2) / (1 + .008 v^2)),  u = (x - b) / k,  clipped to +-0.48 (command safety clip).
Speed: plan v_plan(s) = forward/backward profile on the raceline with the lateral limit of the PF-type plant scaled by gamma
  (robust margin, e.g. 0.95), acc 2, dec 3*fdec, vmax 6 (vehicle units); command profile c = v_plan + ff_acc*tc_ff*max(a_plan,0) (LON lag
  feed-forward on accelerating parts); command = min over [s, s + v*tpv] of c / s_plant
  (window preview for the LON lag), then the harness Lim(2,3) / cap / plant apply as for any policy.
params: path (npz), gamma, fdec, l0, lt, lmin, lmax, tpv, t_extra, plan_plant ('episode' = ctx k/b/Ku, or dict)."""
import math
import numpy as np
from scipy.interpolate import CubicSpline

WB = .35; KSIM = .008; DT = .025
R8N = dict(k=1.342, b=-.036, Ku=.0585, s=1.10, dmax=.543, acap=10.)      # F1
DEFAULT = dict(alat=8.0, dmax=.543, dmax_inv=.543, acap_inv=10., cap_r=.95, gamma=.95, fdec=.9, facc=1., l0=.35, lt=.12, lmin=.45, lmax=1.4, tpv=.35, t_extra=0., plan_plant='episode', vmax=6.0, vfloor=1.2,
               ctrl='ff', Lp=1.0, kff_pre=.0, ff_acc=1., tc_ff=.18, lag_adapt=False, steer_margin=0., Th=0., ff_win=0., smooth=0., u_lp=0., smooth_v=0., ffw_v=0., u_lp_v=9., smooth_v0=0., inv_plant=None, shifts=None)


def kmax_gym(v, k, b, Ku, side, dmax=None):
    x = k * .48 + (b if side > 0 else -b)
    if dmax: x = min(x, dmax)                                                     # F1
    r = (1 + KSIM * v * v) / (1 + Ku * v * v)
    return np.arctan(np.tan(x) * r) / (WB * (1 + KSIM * v * v))


def vlat_from_kappa(kap, k, b, Ku, vmax=8., dmax=None, alat=None):
    vg = np.linspace(0, vmax, 1601)
    out = np.empty(len(kap))
    for side in (1, -1):
        km = kmax_gym(vg, k, b, Ku, side, dmax)
        if alat: km = np.minimum(km, alat / np.maximum(vg, 1e-3) ** 2)            # F1
        m = (np.sign(kap) >= 0) if side > 0 else (kap < 0)
        a = np.abs(kap[m]); out[m] = np.interp(a, km[::-1], vg[::-1], left=vmax, right=0.3)
    return out


def fb(ds, vlim, acc, dec):
    N = len(ds); v = vlim.copy()
    for _ in range(2):
        for i in range(2 * N):
            j = i % N; jn = (j + 1) % N; v[jn] = min(v[jn], math.sqrt(v[j] ** 2 + 2 * acc * ds[j]))
        for i in range(2 * N, 0, -1):
            j = i % N; jp = (j - 1) % N; v[jp] = min(v[jp], math.sqrt(v[j] ** 2 + 2 * dec * ds[jp]))
    return v


class TeacherF1:
    def __init__(self, track, ctx, params=None):
        self.p = dict(DEFAULT, **(params or {})); self.ctx = dict(ctx)
        z = np.load(self.p['path']); P = np.asarray(z['P'], float)
        if self.p['smooth'] > 0:     # geometric smoothing of the line (Hann window, metres): removes 0.1-0.3 m ripples of the optimiser grid
            seg = np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1).mean(); h = max(1, int(round(self.p['smooth'] / seg / 2)))
            w = np.hanning(2 * h + 3)[1:-1]; w /= w.sum(); Pp = np.vstack([P[-h:], P, P[:h]])
            P = np.stack([np.convolve(Pp[:, 0], w, 'valid'), np.convolve(Pp[:, 1], w, 'valid')], 1)
        Q = np.vstack([P, P[:1]]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
        if self.p['shifts']:        # local lateral shifts of the line: [(x, y, radius_m, offset_m)] -> points within radius move along the left normal
            t_ = np.gradient(P, axis=0); t_ /= np.linalg.norm(t_, axis=1, keepdims=True); nl = np.c_[-t_[:, 1], t_[:, 0]]
            for (cx, cy, rad, off) in self.p['shifts']:
                dd = np.hypot(P[:, 0] - cx, P[:, 1] - cy); w = np.where(dd < rad, .5 + .5 * np.cos(np.pi * dd / rad), 0.)
                P = P + (off * w)[:, None] * nl
            Q = np.vstack([P, P[:1]]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
        self.L = float(d[-1]); sp = CubicSpline(d, Q, bc_type='periodic')
        self.S = np.arange(0, self.L, .05); self.XY = sp(self.S); d1 = sp(self.S, 1); d2 = sp(self.S, 2)
        self.kap = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.linalg.norm(d1, axis=1) ** 3
        pl = self.p['plan_plant']
        # effective understeer of the episode: hj_eval_qual88 'real' actuator -> Ku; '87' path with no delay/tau/Ku (e.g. the main-sim
        # nominal plant) -> the command goes straight to the gym, i.e. the gym's own .008 (then delta = u exactly)
        eng = ctx.get('act') == 'real' or ctx.get('steer_delay', 0) or ctx.get('steer_tau', 0.) or ctx.get('Ku', 0.)
        self.Ke = float(ctx.get('Ku', .09)) if eng else KSIM
        if pl == 'episode': pk = (ctx.get('k', 1.30), ctx.get('b', -.025), self.Ke)
        else:
            pl = R8N if pl in (None, 'r8') else pl; pk = (pl['k'], pl['b'], pl['Ku'])        # F1: default plan plant = R8 nominal
        ks = np.convolve(np.r_[self.kap[-4:], self.kap, self.kap[:4]], np.ones(9) / 9, 'valid')          # 0.45 m smoothing for the plan
        ks = np.where(np.abs(ks) > np.abs(self.kap), ks, np.sign(self.kap) * np.maximum(np.abs(ks), np.abs(self.kap)))
        self._ks = ks; self._pk = pk; self.vplan = None; self.i = None

    def _plan(self):
        """built at the first act() so that the privileged LON response of the episode (agent set by P97) can be used:
        lag_adapt -> preview += (tau - .18)+ + (delay - .075)+, feed-forward tc = tau;  steer_margin g -> gamma -= g*(T_steer - 0.09)+."""
        p = self.p; c = self.ctx; tpv = p['tpv']; tcf = p['tc_ff']; g = p['gamma']
        lr = getattr(getattr(self, 'agent', None), 'longitudinal_response', None)
        if p['lag_adapt'] and lr is not None:
            if p['lag_adapt'] == 'tpv_thr':       # adapt only clearly sluggish responses (tc > .25 s or delay > .12 s)
                tpv += max(0., lr.tau - .25) + max(0., lr.delay - .12)
            else:
                tpv += max(0., lr.tau - .18) + max(0., lr.delay - .075)
            if p['lag_adapt'] != 'tpv': tcf = lr.tau          # 'tpv': preview only, keep the nominal feed-forward tc
        T = .05 + c.get('steer_delay', 0) * DT + c.get('steer_tau', 0.)
        g -= p['steer_margin'] * max(0., T - .09)
        self.tpv_eff = tpv; self.gamma_eff = g
        if p['smooth_v'] > 0 and not getattr(self, '_sv_done', False):
            # speed-dependent geometric smoothing: half window = smooth_v * v_plan (m), so the line is followed with a time-constant-like
            # bandwidth on the straights (no 1-3 Hz curvature ripples at 6 m/s) while hairpins keep a short window
            vl0 = np.minimum(g * vlat_from_kappa(self._ks, *self._pk, dmax=p['dmax'], alat=p['alat']), p['vmax']); ds0 = np.full(len(self.S), self.L / len(self.S))
            v0 = fb(ds0, vl0, 2. * p['facc'], 3. * p['fdec']); step = self.L / len(self.S); Y = self.XY.copy()
            # spatially varying diffusion (no kinks): Gaussian-like sigma_i = smooth_v * v0_i, sigma^2 = 2 alpha K step^2
            # smooth_v0: no smoothing below this plan speed (corners)
            sig2 = (p['smooth_v'] * np.maximum(v0 - p['smooth_v0'], 0.)) ** 2 + 1e-6; K = int(np.ceil(sig2.max() / (2 * .45 * step ** 2))) + 1; al = (sig2 / (2 * K * step ** 2))[:, None]
            for _ in range(K): Y = Y + al * (.5 * (np.roll(Y, 1, 0) + np.roll(Y, -1, 0)) - Y)
            Q = np.vstack([Y, Y[:1]]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; sp = CubicSpline(d, Q, bc_type='periodic')
            self.L = float(d[-1]); self.S = np.arange(0, self.L, .05); self.XY = sp(self.S); d1 = sp(self.S, 1); d2 = sp(self.S, 2)
            self.kap = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.linalg.norm(d1, axis=1) ** 3
            ks = np.convolve(np.r_[self.kap[-4:], self.kap, self.kap[:4]], np.ones(9) / 9, 'valid')
            self._ks = np.where(np.abs(ks) > np.abs(self.kap), ks, np.sign(self.kap) * np.maximum(np.abs(ks), np.abs(self.kap)))
            self._sv_done = True; self.i = None
        vl = np.minimum(g * vlat_from_kappa(self._ks, *self._pk, dmax=p['dmax'], alat=p['alat']), p['vmax'])
        ds = np.full(len(self.S), self.L / len(self.S))
        self.vplan = np.maximum(fb(ds, vl, 2. * p['facc'], 3. * p['fdec']), p['vfloor'])
        # command profile: + tc * planned acceleration on accelerating parts (first-order LON lag feed-forward), vehicle units
        ap = (np.roll(self.vplan, -1) ** 2 - self.vplan ** 2) / (2 * ds)
        self.cplan = self.vplan + p['ff_acc'] * tcf * np.maximum(ap, 0.)

    def _near(self, x, y):
        if self.i is None:
            self.i = int(np.argmin(np.hypot(self.XY[:, 0] - x, self.XY[:, 1] - y)))
        else:
            idx = (self.i + np.arange(-20, 81)) % len(self.S)
            self.i = int(idx[np.argmin(np.hypot(self.XY[idx, 0] - x, self.XY[idx, 1] - y))])
        return self.i

    def progress(self, x, y):
        return self.S[self._near(x, y)]

    def act(self, raw):
        if self.vplan is None: self._plan()
        c = self.ctx; p = self.p
        k = c.get('k', 1.); b = c.get('b', 0.); Ku = self.Ke; s = c.get('s', 1.)
        ip = p['inv_plant'] if p['inv_plant'] not in (None, 'r8') else R8N                            # F1: R8 nominal inverse by default
        if ip:          # plant-agnostic labels: fixed nominal inverse (k, b, Ku, s) instead of the episode's
            k, b, Ku, s = ip['k'], ip['b'], ip['Ku'], ip.get('s', s)
        x = float(raw['poses_x'][0]); y = float(raw['poses_y'][0]); th = float(raw['poses_theta'][0])
        vx = float(raw['linear_vels_x'][0]); vy = float(raw['linear_vels_y'][0]); v = math.hypot(vx, vy); w = float(raw['ang_vels_z'][0])
        ag = getattr(self, 'agent', None)                     # privileged sim state (set by hj_sim97b.P97): slip angle; course = heading + slip
        beta = float(ag.state[6]) if (ag is not None and len(ag.state) >= 7 and v > .5) else 0.
        T = .05 + c.get('steer_delay', 0) * DT + c.get('steer_tau', 0.) + p['t_extra']
        thm = th + beta + .5 * w * T; xp = x + v * math.cos(thm) * T; yp = y + v * math.sin(thm) * T; thp = th + beta + w * T
        i = self._near(xp, yp); n = len(self.S); step = self.L / n
        if p['ctrl'] == 'pp':
            Ld = min(p['lmax'], max(p['lmin'], p['l0'] + p['lt'] * v))
            j = (i + int(round(Ld / step))) % n
            dx = self.XY[j, 0] - xp; dy = self.XY[j, 1] - yp
            alpha = math.atan2(dy, dx) - thp; Lreal = math.hypot(dx, dy)
            kap = 2 * math.sin(alpha) / max(Lreal, .2)
        else:       # curvature feed-forward + lateral/heading error feedback (critically damped over distance Lp)
            i2 = (i + 1) % n; tx = self.XY[i2, 0] - self.XY[i, 0]; ty = self.XY[i2, 1] - self.XY[i, 1]; tn = math.hypot(tx, ty)
            tx /= tn; ty /= tn; e = (xp - self.XY[i, 0]) * (-ty) + (yp - self.XY[i, 1]) * tx
            eh = (thp - math.atan2(ty, tx) + math.pi) % (2 * math.pi) - math.pi
            jf = (i + int(round(p['kff_pre'] * v / step))) % n
            Lp = max(p['Lp'], p['Th'] * v)      # Th > 0: time-scheduled feedback distance (limits the closed-loop bandwidth to ~1/Th at speed)
            fw = max(p['ff_win'], p['ffw_v'] * v)
            kff = float(self.kap[jf]) if fw <= 0 else float(self.kap[(jf + np.arange(-int(fw / step), int(fw / step) + 1)) % n].mean())
            w_ = 1. / Lp; kap = kff - w_ * w_ * e - 2 * w_ * math.sin(eh)
            self.last_e = e
        dg = kap * WB * (1 + KSIM * v * v)
        tdk = math.tan(max(-1.2, min(1.2, dg))) / (1 + KSIM * v * v)                 # F1: R8 chain inverse (soft lateral cap, end stop)
        if p['acap_inv'] and v >= .5:
            cc = p['acap_inv'] * WB / (v * v); r_ = max(-p['cap_r'], min(p['cap_r'], tdk / cc)); tdk = cc * math.atanh(r_)
        xs = math.atan(tdk * (1 + Ku * v * v))
        dmi = p.get('dmax_inv', .543)                                                 # F1: inverse clip at the real end stop (plan may use a smaller 'dmax' = steering reserve)
        if dmi: xs = max(-dmi, min(dmi, xs))
        u = (xs - b) / k
        if p['u_lp'] > 0 and v >= p['u_lp_v']:   # optional first-order low-pass on the issued steering (time constant u_lp s) above u_lp_v m/s
            a = min(1., DT / p['u_lp']); self.ulp = u if getattr(self, 'ulp', None) is None else self.ulp + a * (u - self.ulp); u = self.ulp
        win = (i + np.arange(0, int(max(v, .5) * self.tpv_eff / step) + 2)) % n
        vc = float(self.cplan[win].min()) / s
        return float(np.clip(u, -.48, .48)), float(max(vc, p['vfloor'] / s))
