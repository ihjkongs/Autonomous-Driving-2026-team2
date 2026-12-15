"""[mzK copy: map from env MZK_MAP (default Qualifying_20261201); RES/origin from its yaml; road limited to <MAP>_route.png if present]
97b: time-optimal lap lower bound on Qualifying_20261201 (simulation physics only, no policy).

Track: free space of the occupancy map (same raster/orientation as the gym Track + utils.racing_clearance), connected road
component that contains the centerline. Corridor = points whose distance to the road edge >= half body width (0.145) + margin
(default 0.05). Isolated 1-5 px occupied specks are KEPT by default (variant 'nospeck' removes them, info only).
Vehicle (PF plant, hj_eval_qual88 act='real' + panel/m8comp/sim.py chain):
  wheel command x = k*u + b, u in [-.48,.48]  (PF k 1.30, b -.025) -> path curvature kappa = tan(x)/L/(1+Ku v^2), L .3302, Ku .09
  vehicle target speed = min(s*cmd, 6) (s 1.07, drive cap 6), longitudinal accel in [-dec, acc] (Lim(2,3) + LON acc 2/dec 3).
  gym ST model has linear tyres (no friction saturation; mu only scales stiffness) -> the binding lateral limit is the steering
  limit with understeer above. Steering-rate (gym sv_max 2.65 rad/s on delta=atan(kappa L (1+.008 v^2))) is an extra variant.
Method: lateral offset n_i on normals of a 0.1 m resampled centerline; exact closed-loop forward/backward speed profile written
as min-plus over the closed path (v^2(i) = min_j vlat_j^2 + 2a*dist(j->i)); minimise lap time with L-BFGS (torch autograd,
float64) from several starts (centerline, min-curvature); reported times are always the exact FB time of a concrete path.
CLI: python hj_bound97b.py OUT_DIR
"""
import json, math, os, sys, time
from pathlib import Path
import numpy as np
import torch
from PIL import Image
from scipy import ndimage
from scipy.interpolate import CubicSpline

torch.set_num_threads(2)
SRC = Path(__file__).resolve().parent
MAP = os.environ.get('MZK_MAP', 'Qualifying_20261201')
MAPD = SRC / 'installation/maps' / MAP
RES = 0.05; OX, OY = -3.275, -6.675
if MAP != 'Qualifying_20261201':
    import yaml
    _spec = yaml.safe_load((MAPD / (MAP + '_map.yaml')).read_text())
    RES = float(_spec['resolution']); OX, OY = float(_spec['origin'][0]), float(_spec['origin'][1])
L_WB = 0.3302; HALF_W = 0.145; BODY_L = 0.57
DT = torch.float64


def load_road(remove_specks=False):
    im = np.array(Image.open(MAPD / (MAP + '_map.png')).transpose(Image.FLIP_TOP_BOTTOM))
    free = im > 128; occ = ~free
    lab, n = ndimage.label(occ, structure=np.ones((3, 3)))
    sizes = ndimage.sum(occ, lab, np.arange(1, n + 1))
    speck_ids = np.where(sizes <= 5)[0] + 1
    cents = ndimage.center_of_mass(occ, lab, speck_ids) if len(speck_ids) else []
    specks = [(round(OX + (c[1] + .5) * RES, 3), round(OY + (c[0] + .5) * RES, 3), int(sizes[i - 1])) for c, i in zip(cents, speck_ids)]
    if remove_specks: occ = occ & ~np.isin(lab, speck_ids)
    free = ~occ
    flab, _ = ndimage.label(free)
    cl = np.loadtxt(MAPD / (MAP + '_centerline.csv'), delimiter=',')[:, :2]
    r0, c0 = int((cl[0, 1] - OY) / RES), int((cl[0, 0] - OX) / RES)
    road = flab == flab[r0, c0]
    if (MAPD / (MAP + '_route.png')).is_file():      # mzK: keep only this route's branch (planning corridor only)
        road &= np.array(Image.open(MAPD / (MAP + '_route.png')).convert('L').transpose(Image.FLIP_TOP_BOTTOM)) > 127
    # distance from pixel centre to the nearest non-road pixel EDGE (approx: centre distance - half pixel)
    edt = ndimage.distance_transform_edt(road) * RES - RES / 2
    return road, edt, specks, cl


def edt_at(edt, xy):
    xy = np.atleast_2d(xy)
    return ndimage.map_coordinates(edt, [(xy[:, 1] - OY) / RES - .5, (xy[:, 0] - OX) / RES - .5], order=1, mode='constant', cval=-1.)


def reference(cl, ds=0.1):
    P = np.vstack([cl, cl[:1]]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    sp = CubicSpline(d, P, bc_type='periodic'); Ltot = d[-1]; N = int(round(Ltot / ds))
    s = np.linspace(0, Ltot, N, endpoint=False); C = sp(s); T = sp(s, 1); T /= np.linalg.norm(T, axis=1, keepdims=True)
    Nrm = np.c_[-T[:, 1], T[:, 0]]; dd = sp(s, 2); kap = (T[:, 0] * dd[:, 1] - T[:, 1] * dd[:, 0])
    return s, C, Nrm, kap, Ltot


def corridor(edt, C, Nrm, kap_ref, req, tmax=3.0, step=0.005):
    t = np.arange(-tmax, tmax + 1e-9, step); lo = np.zeros(len(C)); hi = np.zeros(len(C)); bad = 0
    for i in range(len(C)):
        e = edt_at(edt, C[i] + t[:, None] * Nrm[i]); ok = e >= req
        # never let normals cross on the inside of the reference curve
        if abs(kap_ref[i]) > 1e-3:
            R = 1 / abs(kap_ref[i]); ok &= ~((np.sign(kap_ref[i]) * t) > .8 * R)
        if not ok.any(): bad += 1; lo[i] = hi[i] = 0.; continue
        j0 = int(np.argmin(np.abs(t)))
        if not ok[j0]:
            cand = np.where(ok)[0]; j0 = cand[np.argmin(np.abs(t[cand]))]
        a = j0
        while a > 0 and ok[a - 1]: a -= 1
        b = j0
        while b < len(t) - 1 and ok[b + 1]: b += 1
        lo[i], hi[i] = t[a], t[b]
    return lo, hi, bad


L_GYM = 0.35; KU_GYM = 0.008     # gym ST model: lf+lr = .35, linear tyres -> kappa = delta/(.35 (1+.008 v^2)) (checked by integration)


class Veh:
    """lateral model 'gym' (default, exact for the sim): delta_gym = atan(tan(x)(1+.008v^2)/(1+Ku v^2)), kappa = delta_gym/(.35(1+.008v^2));
    'conv' (hj_eval_qual88 docstring convention, info): kappa = tan(x)/.3302/(1+Ku v^2). x = k*u+b, |u|<=umax."""
    def __init__(s, k=1.30, b=-.025, Ku=.09, umax=.48, vmax=6.0, acc=2., dec=3., sv=None, vmin=0.3, lat='gym'):
        s.k, s.b, s.Ku, s.umax, s.vmax, s.acc, s.dec, s.sv, s.vmin, s.lat = k, b, Ku, umax, vmax, acc, dec, sv, vmin, lat
        vg = np.linspace(0, max(vmax, 1.) + 1e-6, 4001); s.vg = vg
        s.tabs = {}
        for side, x in (('L', k * umax + b), ('R', k * umax - b)):
            if lat == 'gym':
                r = (1 + KU_GYM * vg ** 2) / (1 + Ku * vg ** 2)
                km = np.arctan(np.tan(x) * r) / (L_GYM * (1 + KU_GYM * vg ** 2))
            else:
                km = np.tan(x) / L_WB / (1 + Ku * vg ** 2)
            s.tabs[side] = (torch.tensor(km[::-1].copy(), dtype=DT), torch.tensor(vg[::-1].copy(), dtype=DT))
        s.kl = float(s.tabs['L'][0][-1]); s.kr = float(s.tabs['R'][0][-1])

    def kmax(s, v, side='L'):
        K, Vv = s.tabs[side]; return float(np.interp(v, Vv.numpy()[::-1], K.numpy()[::-1]))

    def d(s): return dict(k=s.k, b=s.b, Ku=s.Ku, umax=s.umax, vmax=s.vmax, acc=s.acc, dec=s.dec, sv=s.sv, lat=s.lat)


def _interp(x, xp, fp):
    i = torch.clamp(torch.searchsorted(xp, x.detach()), 1, len(xp) - 1)
    x0 = xp[i - 1]; x1 = xp[i]; w = (x - x0) / (x1 - x0)
    return fp[i - 1] + w * (fp[i] - fp[i - 1])


def path_geom(C, Nrm, n):
    P = C + n[:, None] * Nrm
    a = P - torch.roll(P, 1, 0); bb = torch.roll(P, -1, 0) - P
    la = torch.linalg.norm(a, dim=1); lb = torch.linalg.norm(bb, dim=1); lc = torch.linalg.norm(a + bb, dim=1)
    cr = a[:, 0] * bb[:, 1] - a[:, 1] * bb[:, 0]
    kap = 2 * cr / (la * lb * lc + 1e-12)
    return P, lb, kap          # lb[i] = |P_{i+1}-P_i|


def vlat2(kap, V, extra_cap2=None):
    ak = kap.abs() + 1e-9; out = torch.empty_like(ak); infeas = torch.zeros((), dtype=ak.dtype)
    for side, m in (('L', kap >= 0), ('R', kap < 0)):
        if not m.any(): continue
        K, Vv = V.tabs[side]; a = ak[m]
        v = _interp(torch.clamp(a, max=float(K[-1]) * (1 - 1e-9), min=float(K[0]) * (1 + 1e-9)), K, Vv)
        out = out.masked_scatter(m, v)
        infeas = infeas + torch.relu(a - K[-1]).sum()
    v2 = torch.clamp(out, min=V.vmin, max=V.vmax) ** 2
    if extra_cap2 is not None: v2 = torch.minimum(v2, extra_cap2)
    return v2, infeas


def fb_profile(ds, v2lim, V, soft=0.):
    """exact closed-loop forward/backward profile under constant accel limits, via min-plus over the closed path.
    soft>0: smooth softmin (temperature in m^2/s^2) for optimisation only; reported times always use soft=0."""
    N = len(ds); S = torch.cat([torch.zeros(1, dtype=ds.dtype), torch.cumsum(ds, 0)[:-1]]); Lt = ds.sum()
    D = S[:, None] - S[None, :]; Df = torch.where(D < 0, D + Lt, D)       # Df[i,j] distance travelled from j forward to i
    Db = torch.where(-D < 0, -D + Lt, -D)                                 # Db[i,j] distance from i forward to j
    if soft > 0:
        vf = -soft * torch.logsumexp(-(v2lim[None, :] + 2 * V.acc * Df) / soft, 1)
        vb = -soft * torch.logsumexp(-(v2lim[None, :] + 2 * V.dec * Db) / soft, 1)
        v = torch.sqrt(torch.clamp(-soft * torch.logaddexp(-vf / soft, -vb / soft), min=1e-4))
        return v, (2 * ds / (v + torch.roll(v, -1))).sum()
    vf = (v2lim[None, :] + 2 * V.acc * Df).min(1).values
    vb = (v2lim[None, :] + 2 * V.dec * Db).min(1).values
    v2 = torch.minimum(vf, vb)
    v = torch.sqrt(v2)
    T = (2 * ds / (v + torch.roll(v, -1))).sum()
    return v, T


def sv_cap2(kap, ds, v, V):
    """speed cap so that |d delta/dt| <= sv along the path, delta = atan(kappa L (1+.008 v^2)) (gym wheel angle)."""
    dl = kap * L_GYM * (1 + KU_GYM * v ** 2)
    g = (torch.roll(dl, -1) - dl).abs() / ds
    g = torch.maximum(g, torch.roll(g, 1))
    return (V.sv / (g + 1e-9)) ** 2


def lap_time(C, Nrm, n, V, with_detail=False, sv_iters=4, soft=0.):
    P, ds, kap = path_geom(C, Nrm, n)
    v2, inf = vlat2(kap, V)
    v, T = fb_profile(ds, v2, V, soft)
    if V.sv:
        for _ in range(sv_iters):
            cap2 = sv_cap2(kap, ds, v.detach(), V); v2b, inf = vlat2(kap, V, cap2); v, T = fb_profile(ds, v2b, V, soft)
    if with_detail: return T, inf, dict(P=P, ds=ds, kap=kap, v=v, v2lim=v2)
    return T, inf


def optimise(C, Nrm, lo, hi, V, n0, iters=300, w_smooth=1e-3, w_inf=50., soft=0.):
    Ct = torch.tensor(C, dtype=DT); Nt = torch.tensor(Nrm, dtype=DT)
    lo_t = torch.tensor(lo, dtype=DT); hi_t = torch.tensor(hi, dtype=DT); w = hi_t - lo_t
    f = np.clip((n0 - lo) / np.maximum(hi - lo, 1e-6), 1e-3, 1 - 1e-3)
    z = torch.tensor(np.log(f / (1 - f)), dtype=DT, requires_grad=True)
    opt = torch.optim.LBFGS([z], lr=1, max_iter=iters, history_size=30, line_search_fn='strong_wolfe', tolerance_grad=1e-9, tolerance_change=1e-12)

    def closure():
        opt.zero_grad(); n = lo_t + w * torch.sigmoid(z)
        T, inf = lap_time(Ct, Nt, n, V, sv_iters=2, soft=soft)
        d2 = torch.roll(n, -1) - 2 * n + torch.roll(n, 1)
        loss = T + w_inf * inf + w_smooth * (d2 ** 2).sum() / 0.01
        loss.backward(); return loss
    opt.step(closure)
    with torch.no_grad():
        n = lo_t + w * torch.sigmoid(z)
    return n.numpy()


def optimise_adam(C, Nrm, lo, hi, V, n0, iters=1500, lr=.01, soft=.02, w_smooth=2e-4, w_inf=50.):
    """projected Adam on the offsets (bounds enforced by clamping), smooth softmin surrogate; keeps the best exact lap seen."""
    Ct = torch.tensor(C, dtype=DT); Nt = torch.tensor(Nrm, dtype=DT); lo_t = torch.tensor(lo, dtype=DT); hi_t = torch.tensor(hi, dtype=DT)
    n = torch.tensor(np.clip(n0, lo, hi), dtype=DT, requires_grad=True); opt = torch.optim.Adam([n], lr=lr)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, iters, eta_min=lr * .03); best = (float('inf'), n.detach().clone())
    for it in range(iters):
        opt.zero_grad(); T, inf = lap_time(Ct, Nt, n, V, sv_iters=1, soft=soft)
        d2 = torch.roll(n, -1) - 2 * n + torch.roll(n, 1)
        (T + w_inf * inf + w_smooth * (d2 ** 2).sum() / 0.01).backward(); opt.step(); sched.step()
        with torch.no_grad():
            n.copy_(torch.maximum(torch.minimum(n, hi_t), lo_t))
            if it % 25 == 24 or it == iters - 1:
                Te, infe = lap_time(Ct, Nt, n, V, sv_iters=3)
                if infe < 1e-6 and float(Te) < best[0]: best = (float(Te), n.detach().clone())
    return best[1].numpy()


def bspline_basis(N, step):
    """periodic cubic B-spline basis: n = M @ z, control points every `step` stations."""
    K = int(math.ceil(N / step)); t = np.arange(N) / step; M = np.zeros((N, K))
    for i in range(N):
        u = t[i] - math.floor(t[i]); j0 = int(math.floor(t[i]))
        w = [(1 - u) ** 3 / 6, (3 * u ** 3 - 6 * u ** 2 + 4) / 6, (-3 * u ** 3 + 3 * u ** 2 + 3 * u + 1) / 6, u ** 3 / 6]
        for q in range(4): M[i, (j0 - 1 + q) % K] += w[q]
    return M


def sv_rate(kap, ds, v):
    dl = kap * L_GYM * (1 + KU_GYM * v ** 2); return (torch.roll(dl, -1) - dl).abs() / ds * .5 * (v + torch.roll(v, -1))


def optimise_spline(C, Nrm, lo, hi, V, n0, step=4, softs=(.3, .1, .03, .01, 0.), iters=200, w_b=3e3, w_inf=50., sv_pen=0.):
    """L-BFGS on spline control points (smooth path -> well-conditioned curvature), bound penalty, softmin continuation.
    returns offsets clipped to the corridor (the reported lap is re-evaluated exactly on the clipped path)."""
    Ct = torch.tensor(C, dtype=DT); Nt = torch.tensor(Nrm, dtype=DT); lo_t = torch.tensor(lo, dtype=DT); hi_t = torch.tensor(hi, dtype=DT)
    M = bspline_basis(len(C), step); Mt = torch.tensor(M, dtype=DT)
    z0 = np.linalg.lstsq(M, np.clip(n0, lo, hi), rcond=None)[0]
    z = torch.tensor(z0, dtype=DT, requires_grad=True)
    for soft in softs:
        opt = torch.optim.LBFGS([z], lr=1, max_iter=iters, history_size=40, line_search_fn='strong_wolfe', tolerance_grad=1e-10, tolerance_change=1e-13)
        def closure():
            opt.zero_grad(); n = Mt @ z
            if sv_pen > 0:     # steering-rate as a smooth penalty (FB without the rate cap), exact rate-capped FB is evaluated afterwards
                P_, ds_, kap_ = path_geom(Ct, Nt, n); v2_, inf = vlat2(kap_, V); v_, T = fb_profile(ds_, v2_, V, soft)
                T = T + sv_pen * (torch.relu(sv_rate(kap_, ds_, v_) - V.sv * .97) ** 2).sum()
            else: T, inf = lap_time(Ct, Nt, n, V, sv_iters=2, soft=soft)
            pen = (torch.relu(n - hi_t + .002) ** 2 + torch.relu(lo_t + .002 - n) ** 2).sum()
            loss = T + w_inf * inf + w_b * pen; loss.backward(); return loss
        opt.step(closure)
    with torch.no_grad(): n = (Mt @ z).numpy()
    return np.clip(n, lo, hi)


def mincurv(C, Nrm, lo, hi, n0, iters=500, lam=0.):
    Ct = torch.tensor(C, dtype=DT); Nt = torch.tensor(Nrm, dtype=DT)
    lo_t = torch.tensor(lo, dtype=DT); hi_t = torch.tensor(hi, dtype=DT); w = hi_t - lo_t
    f = np.clip((n0 - lo) / np.maximum(hi - lo, 1e-6), 1e-3, 1 - 1e-3)
    z = torch.tensor(np.log(f / (1 - f)), dtype=DT, requires_grad=True)
    opt = torch.optim.LBFGS([z], lr=1, max_iter=iters, history_size=30, line_search_fn='strong_wolfe', tolerance_grad=1e-10, tolerance_change=1e-14)

    def closure():
        opt.zero_grad(); n = lo_t + w * torch.sigmoid(z); _, ds, kap = path_geom(Ct, Nt, n)
        loss = (kap ** 2 * ds).sum() + lam * ds.sum(); loss.backward(); return loss
    opt.step(closure)
    with torch.no_grad(): return (lo_t + w * torch.sigmoid(z)).numpy()


def evaluate(C, Nrm, n, V):
    Ct = torch.tensor(C, dtype=DT); Nt = torch.tensor(Nrm, dtype=DT)
    with torch.no_grad():
        T, inf, d = lap_time(Ct, Nt, torch.tensor(n, dtype=DT), V, with_detail=True, sv_iters=6)
    d = {k: v.numpy() for k, v in d.items()}
    return float(T), float(inf), d


def stats(d, V):
    v = d['v']; ds = d['ds']; kap = d['kap']; vn = np.roll(v, -1)
    a = (vn ** 2 - v ** 2) / (2 * ds); dt = 2 * ds / (v + vn); T = dt.sum()
    acc_lim = a > V.acc * .97; dec_lim = a < -V.dec * .97; cap_lim = (v >= V.vmax * .999) & (vn >= V.vmax * .999)
    lat_lim = (np.abs(v ** 2 - d['v2lim']) < 1e-3 * V.vmax ** 2) & ~cap_lim
    # corners: local minima of v below 0.85 vmax, separated by >= 2 m
    S = np.r_[0, np.cumsum(ds)[:-1]]; mins = []
    for i in range(len(v)):
        if v[i] <= v[i - 1] and v[i] <= v[(i + 1) % len(v)] and v[i] < .85 * V.vmax:
            if mins and abs(S[i] - mins[-1][0]) < 2.0:
                if v[i] < mins[-1][1]: mins[-1] = (S[i], v[i])
            else: mins.append((S[i], v[i]))
    return dict(lap_s=round(float(T), 3), path_m=round(float(ds.sum()), 3), v_mean=round(float(ds.sum() / T), 3),
                v_max=round(float(v.max()), 3), frac_time_accel_limited=round(float(dt[acc_lim].sum() / T), 3),
                frac_time_brake_limited=round(float(dt[dec_lim].sum() / T), 3), frac_time_at_vmax=round(float(dt[cap_lim].sum() / T), 3),
                frac_time_lateral_limited=round(float(dt[lat_lim].sum() / T), 3),
                corner_min_speeds=[dict(s_path=round(float(s_), 2), v=round(float(v_), 2)) for s_, v_ in mins])


def body_clearance(P, road_bitmap_flipped):
    """exact body-rectangle clearance (utils.racing_clearance) with heading = path tangent (no slip)."""
    sys.path.insert(0, str(SRC))
    from utils.racing_clearance import RasterBodyClearance
    g = RasterBodyClearance((road_bitmap_flipped * 255).astype(np.float32), (OX, OY), RES)
    th = np.arctan2(np.roll(P[:, 1], -1) - np.roll(P[:, 1], 1), np.roll(P[:, 0], -1) - np.roll(P[:, 0], 1))
    d, inside = g.measure(np.c_[P, th]); return np.where(inside, d, 0.)


def segment_check(P, edt, req):
    """densely sample the closed path; return min edge distance of the reference point (must stay >= req - tol)."""
    Q = np.vstack([P, P[:1]]); pts = np.concatenate([Q[i] + np.linspace(0, 1, 8, endpoint=False)[:, None] * (Q[i + 1] - Q[i]) for i in range(len(P))])
    return float(edt_at(edt, pts).min())


def solve(C, Nrm, lo, hi, V, starts, iters=250, method='adam'):
    best = None
    for name, n0 in starts:
        if method == 'adam': n = optimise_adam(C, Nrm, lo, hi, V, n0, iters=1500)
        else:
            n = optimise(C, Nrm, lo, hi, V, n0, iters=iters)
            n = optimise(C, Nrm, lo, hi, V, n, iters=iters, w_smooth=2e-4)
        T, inf, d = evaluate(C, Nrm, n, V)
        if inf > 1e-6: T = float('inf')
        if best is None or T < best[0]: best = (T, name, n, d)
    return best[0], best[1], best[2], best[3]


def lon_sim(d, V, s_scale=1.07, cap_cmd=None, tc=.18, delay=.075, dt=.025, look=1.0, ff=0.):
    """1-D time-domain estimate with the real command chain: cmd(t)=min(cap, min profile over [s, s+look*v*(tc+delay)]/s_scale)
    -> Lim(acc,dec) -> *s_scale clip 6 -> LON (cmd-rate acc/dec, delay, tau, accel clip). Speed must stay <= path limit.
    Returns (lap time of 2nd lap, max overspeed ratio)."""
    v_prof = d['v']; ds = d['ds']; S = np.r_[0, np.cumsum(ds)]; Lt = S[-1]; vlim = np.sqrt(d['v2lim'])
    vp = np.r_[v_prof, v_prof[:1]]; vl = np.r_[vlim, vlim[:1]]
    prof = lambda s: np.interp(s % Lt, S, vp); lim = lambda s: np.interp(s % Lt, S, vl)
    ap = (np.roll(v_prof, -1) ** 2 - v_prof ** 2) / (2 * ds); ap = np.r_[ap, ap[:1]]; acc_at = lambda s: np.interp(s % Lt, S, ap)
    cap_cmd = cap_cmd if cap_cmd is not None else V.vmax / s_scale
    i0 = int(np.argmin(v_prof)); s = S[i0]; v = v_prof[i0]
    lim_c = v / s_scale; lon_c = v; q = [v] * int(math.ceil(delay / dt - 1e-12)); t = 0.; over = 0.; laps = []; s0 = s
    while len(laps) < 3 and t < 200:
        if ff > 0:      # feed-forward inversion of the first-order lag: c = v_des(s_pred) + ff*tc*a_des(s_pred)
            sp_ = s + v * (delay + look * tc); tgt = min(cap_cmd, (float(prof(sp_)) + ff * tc * float(acc_at(sp_))) / s_scale)
        else:
            win = s + np.linspace(0., look * v * (tc + delay) + .05, 12)
            tgt = min(cap_cmd, float(prof(win).min()) / s_scale)
        lim_c = lim_c + max(-V.dec * dt, min(V.acc * dt, tgt - lim_c))
        vt = min(6.0 if V.vmax <= 6.0 + 1e-9 else V.vmax, s_scale * lim_c)
        lon_c = lon_c + max(-V.dec * dt, min(V.acc * dt, vt - lon_c)); q.append(lon_c); dl = q.pop(0)
        a = max(-V.dec, min(V.acc, (dl - v) / tc))
        vn = max(0., v + a * dt); s += .5 * (v + vn) * dt; v = vn; t += dt
        over = max(over, v / lim(s) - 1.)
        if s - s0 >= Lt * (len(laps) + 1): laps.append(t)
    lt = np.diff(np.r_[0, laps]); return float(lt[1]), float(over)


def lon_search(d, V, tol=.01, **kw):
    """grid over preview factor and a reduced profile decel (dec_eff = f*dec): fastest lap with overspeed <= tol (1 %).
    This is a heuristic controller -> an UPPER estimate of the best lap with the LON lag (the true optimum lies between B1 and B2)."""
    best = None; ds = torch.tensor(d['ds'], dtype=DT); v2l = torch.tensor(np.minimum(d['v2lim'], d['v'] ** 2 + 0.), dtype=DT)
    for f in (1.0, .95, .9, .85, .8):
        Vf = Veh(k=V.k, b=V.b, Ku=V.Ku, umax=V.umax, vmax=V.vmax, acc=V.acc, dec=V.dec * f, lat=V.lat)
        with torch.no_grad(): vf, _ = fb_profile(ds, v2l, Vf)
        df = dict(d, v=vf.numpy())
        for ff, looks in ((0., np.arange(0.0, 3.01, 0.25)), (1., np.arange(0., 2.01, .25))):
            for look in looks:
                T, over = lon_sim(df, V, look=look, ff=ff, **kw)
                if over <= tol and (best is None or T < best[0]): best = (T, look, f, over, ff)
    if best is None: return dict(lap_s=None)
    return dict(lap_s=round(best[0], 3), look=round(float(best[1]), 2), dec_profile_factor=best[2], overspeed=round(best[3], 4), tol=tol,
                controller='feedforward-inversion' if best[4] else 'window-min preview')


def lag_profile(d, V, tc=.18, cacc=2., cdec=3., mus=(10., 100., 1e3, 1e4), iters=3000):
    """B2: minimum-time speed profile on a FIXED path (B1 line) with the LON first-order lag as constraints (pure delay assumed
    compensated by preview): v <= lateral & steering-rate limit, vehicle accel a in [-dec, acc], and the command c = v + tc*a must
    respect the command-rate limits: da/dt = (dc/dt - a)/tc  ->  (-cdec - a)/tc <= (a_next - a) * v / ds <= (cacc - a)/tc.
    Penalty continuation + L-BFGS; returns (lap, profile, max relative violation)."""
    ds = torch.tensor(d['ds'], dtype=DT); kap = torch.tensor(d['kap'], dtype=DT); vB = torch.tensor(d['v'], dtype=DT)
    v2l = torch.tensor(d['v2lim'], dtype=DT)
    if V.sv: v2l = torch.minimum(v2l, sv_cap2(kap, ds, vB, V))
    vl = torch.sqrt(torch.clamp(v2l, max=V.vmax ** 2))
    f0 = torch.clamp(.9 * vB / vl, 1e-3, 1 - 1e-3); z = torch.log(f0 / (1 - f0)).clone().requires_grad_(True)

    def parts(z):
        v = vl * torch.sigmoid(z); vn = torch.roll(v, -1); a = (vn ** 2 - v ** 2) / (2 * ds); an = torch.roll(a, -1)
        T = (2 * ds / (v + vn)).sum(); vb = .5 * (v + vn); j = (an - a) * vb / ds
        g = torch.cat([torch.relu(a - V.acc), torch.relu(-V.dec - a), torch.relu(j - (cacc - a) / tc) * tc, torch.relu((-cdec - a) / tc - j) * tc])
        return T, g, v
    for mu in mus:      # Adam (L-BFGS stalls on the relu^2 penalties)
        opt = torch.optim.Adam([z], lr=.05)
        for _ in range(iters):
            opt.zero_grad(); T, g, _ = parts(z); (T + mu * (g ** 2).sum()).backward(); opt.step()
    with torch.no_grad(): T, g, v = parts(z)
    return float(T), v.numpy(), float(g.max())


def lag_check(d, v_des, V, s_scale=1.07, tc=.18, delay=.075, dt=.025):
    """time-domain check of a B2 profile through the real chain: policy command = (v_des + tc*a_des)(s + v*delay)/s_scale -> Lim(acc,dec)
    -> *s_scale, clip 6 -> LON (command rate acc/dec, delay, tau tc, accel clip). Returns (2nd-lap time, max overspeed vs the limit)."""
    dd = dict(d, v=v_des); return lon_sim(dd, V, s_scale=s_scale, tc=tc, delay=delay, dt=dt, look=delay / (tc + delay), ff=1.)


PLANTS = {'PF': dict(k=1.30, b=-.025, Ku=.09, s=1.07), 'Ku.08': dict(k=1.30, b=-.025, Ku=.08, s=1.07), 's1.08': dict(k=1.30, b=-.025, Ku=.09, s=1.08),
          's1.04': dict(k=1.30, b=-.025, Ku=.09, s=1.04), 'PC': dict(k=1.30, b=-.025, Ku=.09, s=1.07), 'PCtau.06': dict(k=1.30, b=-.025, Ku=.09, s=1.07),
          'k1.35': dict(k=1.35, b=-.025, Ku=.09, s=1.07), 'TM': dict(k=1.12, b=-.02, Ku=.025, s=1.06)}


REF_M = 0.085    # reference-point margin that gives a body-rectangle clearance >= 5 cm on the optimised lines (tested .05/.07/.09/.11)


def case_list():
    C = []
    def add(name, cls, cap, plant='PF', acc=2., dec=3., Ku=None, lat='gym', margin=REF_M, specks=True, vmax=None, note='', k=None, b=None, umax=.48):
        pl = dict(PLANTS[plant]); Ku = pl['Ku'] if Ku is None else Ku
        vm = vmax if vmax is not None else (pl['s'] * cap if cap > 6 else min(pl['s'] * cap, 6.0))
        C.append(dict(name=name, cls=cls, cap=cap, plant=plant, k=pl['k'] if k is None else k, b=pl['b'] if b is None else b, Ku=Ku, s=pl['s'],
                      acc=acc, dec=dec, lat=lat, margin=margin, specks=specks, vmax=round(vm, 4), note=note, umax=umax))
    for cap in (4., 5., 6.): add(f'deploy_cap{cap:g}', 'deployable', cap)
    for cap in (4., 5., 6.): add(f'deploy_cap{cap:g}_ref5cm', 'deployable', cap, margin=.05, note='brief literal: reference point >= half width + 5 cm (body corners then ~1.8 cm)')
    for a in (2.5, 3., 3.5, 4.): add(f'whatif_cap6_acc{a:g}', 'what-if', 6., acc=a)
    for d in (4., 5.): add(f'whatif_cap6_dec{d:g}', 'what-if', 6., dec=d)
    add('whatif_cap6_acc3_dec4', 'what-if', 6., acc=3., dec=4.); add('whatif_cap6_acc4_dec5', 'what-if', 6., acc=4., dec=5.)
    for cap in (6.5, 7., 7.5, 8.): add(f'whatif_cap{cap:g}', 'what-if', cap, note='vehicle vmax = 1.07*cap (drive cap 6 raised)')
    add('whatif_cap8_acc4_dec5', 'what-if', 8., acc=4., dec=5., note='vehicle vmax = 1.07*cap')
    for cap in (4., 6.): add(f'whatif_cap{cap:g}_Ku.06', 'what-if', cap, Ku=.06)
    add('info_cap6_conv_lateral', 'info', 6., lat='conv', note='tan(x)/.3302/(1+Ku v^2) docstring convention, looser than the gym')
    add('info_cap6_k1_conv', 'info', 6., lat='conv', k=1.0, b=0., note='brief convention tan(0.48)/L/(1+Ku v^2): k=1, b=0')
    add('info_cap6_nospeck', 'info', 6., specks=False, note='33 isolated 1-5 px specks removed')
    add('info_cap6_body0cm', 'info', 6., margin=.032, note='body corners may touch (ref margin 3.2 cm)')
    add('info_cap6_body10cm', 'info', 6., margin=.135, note='body clearance ~10 cm')
    for pl in ('Ku.08', 's1.08', 's1.04', 'k1.35', 'TM'): add(f'plant_{pl}_cap6', 'deployable-plant', 6., plant=pl)
    add('plant_TM_cap4', 'deployable-plant', 4., plant='TM')
    for m in (.10, .115): add(f'teachline_cap6_m{int(m*1000)}', 'teacher-line', 6., margin=m, note='extra teacher line (not part of the bound table)')
    # rules v2 (20:45): clearance threshold 3 cm; main-sim yardstick (origin/main experiment_qualifying_6mps: nominal gym ST, k 1, b 0,
    # no extra understeer (Ku = gym .008 -> delta = u), speed = command, cap 6, LON nominal acc 2 / dec 3 (ranges randomised per episode))
    for cap in (4., 5., 6.): add(f'deploy_cap{cap:g}_body3', 'deployable', cap, margin=.065, note='rules v2: body clearance >= 3 cm')
    for m, tag in ((.065, 'body3'), (.085, 'body5')):
        add(f'mainsim_cap6_{tag}', 'main-sim', 6., k=1.0, b=0., Ku=.008, margin=m, vmax=6.0, note='main evaluator plant (nominal gym), s = 1')
    add('mainsim_cap6_body3_acc2.5_dec3.5', 'main-sim-info', 6., k=1.0, b=0., Ku=.008, margin=.065, vmax=6.0, acc=2.5, dec=3.5,
        note='upper end of the main LON randomisation ranges (acc U[1.5,2.5], dec U[2,3.5])')
    add('mainsim_cap6_body3_acc1.5_dec2', 'main-sim-info', 6., k=1.0, b=0., Ku=.008, margin=.065, vmax=6.0, acc=1.5, dec=2.0,
        note='lower end of the main LON randomisation ranges')
    add('whatif_cap8_acc3_dec4', 'what-if', 8., acc=3., dec=4., note='coordinator: compare with teammate model 24 (cap 8, accel 3 / decel 4 inside the model); vehicle vmax 1.07*8')
    add('whatif_cap8_acc3_dec4_body3', 'what-if', 8., acc=3., dec=4., margin=.065, note='as above, body clearance >= 3 cm')
    for um in (.42, .40):     # main-sim TEACHER lines: plan with a steering reserve (main plant: curvature limit is almost speed independent)
        add(f'mainsim_teach_u{int(um*100)}', 'teacher-line', 6., k=1.0, b=0., Ku=.008, margin=.085, vmax=6.0, umax=um, note='main-sim teacher line, steering reserve')
    for c in C:
        if c['name'].startswith('mainsim'): c['s'] = 1.0
    return C


_ROAD = {}


def road_for(specks):
    if specks not in _ROAD: _ROAD[specks] = load_road(not specks)
    return _ROAD[specks]


def run_case(cs, out):
    torch.set_num_threads(1); t0 = time.time()
    road, edt, spk, cl = road_for(cs['specks']); s_ref, C, Nrm, kref, Ltot = reference(cl); req = HALF_W + cs['margin']
    lo, hi, bad = corridor(edt, C, Nrm, kref, req)
    n_mc = mincurv(C, Nrm, lo, hi, np.clip(0, lo, hi))
    r = dict(cs, req=req, corridor_bad=bad)
    V0 = Veh(k=cs['k'], b=cs['b'], Ku=cs['Ku'], vmax=cs['vmax'], acc=cs['acc'], dec=cs['dec'], lat=cs['lat'], umax=cs.get('umax', .48))
    V1 = Veh(k=cs['k'], b=cs['b'], Ku=cs['Ku'], vmax=cs['vmax'], acc=cs['acc'], dec=cs['dec'], lat=cs['lat'], sv=2.65, umax=cs.get('umax', .48))
    r['B0_mincurv_lap_s'] = round(evaluate(C, Nrm, n_mc, V0)[0], 3); r['B0_center_lap_s'] = round(evaluate(C, Nrm, np.clip(0, lo, hi), V0)[0], 3)
    starts = [('mincurv', n_mc)] + ([('center', np.clip(0, lo, hi))] if cs['cls'] == 'deployable' else [])
    best = None; spread = []
    for nm, n0 in starts:
        n = optimise_spline(C, Nrm, lo, hi, V0, n0); T, inf, d = evaluate(C, Nrm, n, V0); spread.append((nm, round(T, 3)))
        if inf < 1e-6 and (best is None or T < best[0]): best = (T, nm, n, d)
    T, nm, n0b, d = best; r['B0'] = dict(stats(d, V0), start=nm, starts=spread)
    bc0 = body_clearance(d['P'], road); r['B0']['body_clearance_min_m'] = round(float(bc0.min()), 4)
    cand = []
    n = n_mc
    for _ in range(3): n = optimise(C, Nrm, lo, hi, V1, n, iters=300, soft=.05, w_smooth=2e-4)
    cand.append(('sigmoid_from_mincurv', n))
    cand.append(('spline_from_mincurv', optimise_spline(C, Nrm, lo, hi, V1, n_mc)))
    cand.append(('B0_line', n0b))
    best1 = None; b1s = []
    for nm, n in cand:
        T_, inf_, d_ = evaluate(C, Nrm, n, V1); b1s.append((nm, round(T_, 3)))
        if inf_ < 1e-6 and (best1 is None or T_ < best1[0]): best1 = (T_, nm, n, d_)
    T1, nm1, n1, d1 = best1
    bc = body_clearance(d1['P'], road)
    r['B1'] = dict(stats(d1, V1), body_clearance_min_m=round(float(bc.min()), 4), refpoint_edge_min_m=round(segment_check(d1['P'], edt, req), 4),
                   start=nm1, candidates=b1s)
    if cs.get('skip_b2', True) and cs['cls'] in ('main-sim', 'main-sim-info') or cs['name'].endswith('_body3') or cs['name'].startswith('whatif_cap8_acc3'):
        v2 = d1['v']; T2 = viol = Tc = over = float('nan')      # B2 heuristic dropped after 19:57 (overestimates the lag cost)
    else:
        T2, v2, viol = lag_profile(d1, V1, cacc=V1.acc, cdec=V1.dec); Tc, over = lag_check(d1, v2, V1, s_scale=cs['s'])   # command rates = the same limiter
    r['B2'] = dict(lap_s=round(Tc, 3) if over <= .01 else None, profile_lap_s=round(T2, 3), max_constraint_violation=round(viol, 4),
                   check_sim_lap_s=round(Tc, 3), check_overspeed=round(over, 4))
    np.savez(out / f"path_{cs['name']}.npz", P=d1['P'], v=d1['v'], ds=d1['ds'], kap=d1['kap'], v2lim=d1['v2lim'], n=n1, body_clr=bc, lo=lo, hi=hi,
             P0=d['P'], v0=d['v'], vB2=v2)
    r['wall_s'] = round(time.time() - t0, 1)
    return r


def _job(a):
    import traceback
    try: return run_case(*a)
    except Exception: return dict(a[0], error=traceback.format_exc())


if __name__ == '__main__':
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); t0 = time.time()
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    only = sys.argv[3].split(',') if len(sys.argv) > 3 else None
    cases = [c for c in case_list() if only is None or c['name'] in only]
    from multiprocessing import get_context
    with get_context('fork').Pool(workers) as pool: R = list(pool.imap(_job, [(c, out) for c in cases]))
    road, edt, specks, cl = load_road(False); s_ref, C, Nrm, kref, Ltot = reference(cl)
    lo, hi, bad = corridor(edt, C, Nrm, kref, HALF_W + REF_M)
    np.savez(out / 'corridor_main.npz', s=s_ref, C=C, Nrm=Nrm, lo=lo, hi=hi, kref=kref)
    res = dict(created=time.strftime('%Y-%m-%d %H:%M:%S'), script='src/f1tenth/hj_bound97b.py', map=MAP,
               track=dict(centerline_m=round(Ltot, 3), ds_ref=0.1, body=dict(width=.29, length=.57), req_edge_dist_m=HALF_W + REF_M,
                          corridor_width_min_m=round(float((hi - lo).min()), 3), corridor_width_median_m=round(float(np.median(hi - lo)), 3),
                          specks_1to5px=len(specks), specks=specks), cases=R, wall_s=round(time.time() - t0, 1))
    json.dump(res, open(out / 'bound_raw.json', 'w'), indent=1, default=float)
    for r in R:
        if 'error' in r: print(r['name'], r['error']); continue
        print(r['name'], 'B0', r['B0']['lap_s'], 'B1', r['B1']['lap_s'], 'B2', r['B2']['lap_s'], 'path', r['B1']['path_m'], 'bodyclr', r['B1']['body_clearance_min_m'], 'wall', r['wall_s'], flush=True)
