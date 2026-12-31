"""98a COPY of hj_tline97b.py (original untouched): the vehicle of the lap-time term is the limit combo (env HJ98_COMBO = K0..K4:
Veh(vmax=min(1.07 cap, cap), acc a, dec d, sv 2.65)) instead of the fixed Veh(vmax 6, acc 2, dec 3). At K0 identical to the original.
97b teacher lines: straighten a bound line where speed is capped (the min-time optimum is indifferent to the path shape there,
which left S-wiggles on the straights -> steering weave). Re-optimise the offsets of an existing line (same corridor) for
    lap_B1(exact FB, steering-rate capped) + lam * sum(kappa^2 ds)
and report lap and the line-implied steering high-pass RMS on the two straights (sim.py st_* window: centerline s 2-13 m).
python hj_tline97b.py IN_LINE.npz REF_MARGIN LAM OUT.npz"""
import sys, json, math
from pathlib import Path
import numpy as np, torch
import hj_bound97b as B
import os
COMBOS = {'K0': (6., 2., 3.), 'K1': (8., 2., 3.), 'K2': (6., 3., 4.), 'K3': (8., 3., 4.), 'K4': (8., 4., 5.)}
_cap, _a, _d = COMBOS[os.environ.get('HJ98_COMBO', 'K0')]
def VEH(): return B.Veh(vmax=min(1.07 * _cap, _cap), acc=_a, dec=_d, sv=2.65)


def SPROJ(n, lo, hi, sig=8, it=400):
    """98a: smooth projection of offsets into [lo, hi] (only when HJ98_VMARGIN is set; else the original np.clip): repeatedly add a
    Gaussian-smoothed (sigma sig x 0.1 m, periodic) copy of the clip residual, so no 0.1 m kinks are created; final exact clip."""
    if not os.environ.get('HJ98_VMARGIN'): return np.clip(n, lo, hi)
    n = np.asarray(n, float).copy(); k = np.exp(-.5 * (np.arange(-4 * sig, 4 * sig + 1) / sig) ** 2); k /= k.sum(); m = len(k) // 2
    for _ in range(it):
        d = np.clip(n, lo + .002, hi - .002) - n
        if np.abs(d).max() < 1e-4: break
        n = n + 2.5 * np.convolve(np.r_[d[-m:], d, d[:m]], k, 'valid')
    return np.clip(n, lo, hi)


def CORR(edt, C, Nrm, kref, margin):
    """98a: corridor with a speed-dependent reference-point margin when env HJ98_VMARGIN='c0,c1,VLINE.npz' is set:
    req_i = HALF_W + max(margin, c0 + c1 * v_i), v_i = speed of VLINE at reference index i (bound/tline npz share the 0.1 m reference
    indexing). Reason: the simulator's iTTC collision (ttc_thresh = 0.025 s) needs ~1.25 cm of side clearance per m/s (8 m/s: ~10 cm
    even parallel to a wall). Without the env var: the original scalar corridor."""
    vm = os.environ.get('HJ98_VMARGIN')
    if not vm: return B.corridor(edt, C, Nrm, kref, B.HALF_W + margin)
    c0, c1, vl = vm.split(','); zl = np.load(vl); v = np.asarray(zl['v'], float); nl = np.asarray(zl['n'], float); assert len(v) == len(C), (len(v), len(C))
    req = B.HALF_W + np.maximum(margin, float(c0) + float(c1) * v)
    t = np.arange(-3.0, 3.0 + 1e-9, .005); lo = np.zeros(len(C)); hi = np.zeros(len(C)); bad = 0
    for i in range(len(C)):     # == hj_bound97b.corridor with a per-point requirement
        e = B.edt_at(edt, C[i] + t[:, None] * Nrm[i]); ok = e >= req[i]
        if abs(kref[i]) > 1e-3:
            R = 1 / abs(kref[i]); ok &= ~((np.sign(kref[i]) * t) > .8 * R)
        if not ok.any(): bad += 1; lo[i] = hi[i] = 0.; continue
        cand = np.where(ok)[0]; j0 = int(cand[np.argmin(np.abs(t[cand] - nl[i]))])     # interval that contains (or is nearest to) VLINE's offset:
        a_ = j0                                                                            # keeps the side of every speck as the input line
        while a_ > 0 and ok[a_ - 1]: a_ -= 1
        b_ = j0
        while b_ < len(t) - 1 and ok[b_ + 1]: b_ += 1
        lo[i], hi[i] = t[a_], t[b_]
    return lo, hi, bad
from scipy.interpolate import CubicSpline
from scipy import signal
torch.set_num_threads(1)


def straight_hp(P, v, k=1.30, b=-.025, Ku=.09):
    sys.path.insert(0, str(Path(B.SRC).parents[1] / '.local/hj/disposable/261204/panel/m8comp'))
    import sim as S
    Q = np.vstack([P, P[:1]]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; sp = CubicSpline(d, Q, bc_type='periodic')
    ss = np.arange(0, d[-1], .05); XY = sp(ss); d1 = sp(ss, 1); d2 = sp(ss, 2)
    kap = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.linalg.norm(d1, axis=1) ** 3
    vv = np.interp(ss, d[:-1], v); sc = S.sof(XY); m = (sc >= 2) & (sc <= 13)
    u = (np.arctan(np.tan(kap * .35 * (1 + .008 * vv ** 2)) * (1 + Ku * vv ** 2) / (1 + .008 * vv ** 2)) - b) / k
    t = np.r_[0, np.cumsum(.05 / vv[:-1])]; out = []
    idx = np.where(m)[0]
    for seg in np.split(idx, np.where(np.diff(idx) > 1)[0] + 1):
        tt = np.arange(t[seg[0]], t[seg[-1]], .025)
        if len(tt) > 60: uu = np.interp(tt, t[seg], u[seg]); out.append(float(np.sqrt(np.mean((uu - signal.savgol_filter(uu, 41, 2)) ** 2))))
    return out


def main(inp, margin, lam, outp):
    road, edt, spk, cl = B.load_road(False); s_ref, C, Nrm, kref, Ltot = B.reference(cl)
    lo, hi, bad = CORR(edt, C, Nrm, kref, margin)
    V1 = VEH()
    n0 = SPROJ(np.load(inp)['n'], lo, hi)
    T0, _, d0 = B.evaluate(C, Nrm, n0, V1)
    Ct = torch.tensor(C, dtype=B.DT); Nt = torch.tensor(Nrm, dtype=B.DT); lo_t = torch.tensor(lo, dtype=B.DT); hi_t = torch.tensor(hi, dtype=B.DT); w = hi_t - lo_t
    f = np.clip((n0 - lo) / np.maximum(hi - lo, 1e-6), 1e-3, 1 - 1e-3); z = torch.tensor(np.log(f / (1 - f)), dtype=B.DT, requires_grad=True)
    for soft in (.05, .02, 0.):
        opt = torch.optim.LBFGS([z], lr=1, max_iter=300, history_size=30, line_search_fn='strong_wolfe', tolerance_grad=1e-10, tolerance_change=1e-13)
        def closure():
            opt.zero_grad(); n = lo_t + w * torch.sigmoid(z); T, inf = B.lap_time(Ct, Nt, n, V1, sv_iters=2, soft=soft)
            _, ds, kap = B.path_geom(Ct, Nt, n); loss = T + 50 * inf + lam * (kap ** 2 * ds).sum(); loss.backward(); return loss
        opt.step(closure)
    with torch.no_grad(): n = (lo_t + w * torch.sigmoid(z)).numpy()
    T, inf, d = B.evaluate(C, Nrm, n, V1); bc = B.body_clearance(d['P'], road)
    res = dict(inp=str(inp), margin=margin, lam=lam, lap_in=round(T0, 3), lap_out=round(T, 3), infeasible=inf, body_clr_min=round(float(bc.min()), 4),
               hp_in=[round(x, 4) for x in straight_hp(d0['P'], d0['v'])], hp_out=[round(x, 4) for x in straight_hp(d['P'], d['v'])], path_m=round(float(d['ds'].sum()), 3))
    np.savez(outp, P=d['P'], v=d['v'], ds=d['ds'], kap=d['kap'], v2lim=d['v2lim'], n=n, body_clr=bc)
    Path(str(outp) + '.json').write_text(json.dumps(res)); print(json.dumps(res))


if __name__ == '__main__' and sys.argv[1] != 'straight':
    main(sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4])


def straighten(inp, margin, outp, vfrac=.93, ext=1.0, w_k=.05, lam_e=.01, iters=300):
    """re-shape ONLY the speed-capped parts of a line (B1 speed >= vfrac*vmax, extended by ext m): minimise the curvature-rate energy
    sum (dkappa/ds)^2 ds + w_k sum kappa^2 ds there (cubic B-spline offsets, corridor bounds), keep the corner parts fixed.
    python hj_tline97b.py straight IN.npz REF_MARGIN OUT.npz"""
    road, edt, spk, cl = B.load_road(False); s_ref, C, Nrm, kref, Ltot = B.reference(cl)
    lo, hi, bad = CORR(edt, C, Nrm, kref, margin)
    V1 = VEH(); z = np.load(inp); n0 = SPROJ(z['n'], lo, hi)
    T0, _, d0 = B.evaluate(C, Nrm, n0, V1); v = d0['v']; N = len(C)
    m = v >= vfrac * V1.vmax; k = int(round(ext / .1)); mm = m.copy()
    for sh in range(-k, k + 1): mm |= np.roll(m, sh)
    # smooth window w (1 on the speed-capped parts, 1 m cosine ramps) and a smooth correction delta = M z (B-spline, 0.4 m) -> n = n0 + w*delta
    wv = mm.astype(float); ker = np.hanning(2 * k + 3)[1:-1]; ker /= ker.sum(); wv = np.convolve(np.r_[wv[-k:], wv, wv[:k]], ker, 'valid')
    M = B.bspline_basis(N, 4); Mt = torch.tensor(M, dtype=B.DT); zc = torch.zeros(M.shape[1], dtype=B.DT, requires_grad=True)
    Ct = torch.tensor(C, dtype=B.DT); Nt = torch.tensor(Nrm, dtype=B.DT); lo_t = torch.tensor(lo, dtype=B.DT); hi_t = torch.tensor(hi, dtype=B.DT)
    n0t = torch.tensor(n0, dtype=B.DT); wt = torch.tensor(wv, dtype=B.DT); mmt = torch.tensor(wv > .01)
    for soft in (.05, .02, 0.):
        opt = torch.optim.LBFGS([zc], lr=1, max_iter=iters, history_size=40, line_search_fn='strong_wolfe', tolerance_grad=1e-12, tolerance_change=1e-15)
        def closure():
            opt.zero_grad(); n = n0t + wt * (Mt @ zc); T, inf = B.lap_time(Ct, Nt, n, V1, sv_iters=2, soft=soft); _, ds, kap = B.path_geom(Ct, Nt, n)
            dk = (torch.roll(kap, -1) - kap) / ds
            e = ((dk ** 2 * ds)[mmt]).sum() + w_k * ((kap ** 2 * ds)[mmt]).sum()
            pen = (torch.relu(n - hi_t + .002) ** 2 + torch.relu(lo_t + .002 - n) ** 2).sum()
            loss = T + 50 * inf + lam_e * e + 1e4 * pen; loss.backward(); return loss
        opt.step(closure)
    with torch.no_grad(): n = np.clip((n0t + wt * (Mt @ zc)).numpy(), lo, hi)
    T, inf, d = B.evaluate(C, Nrm, n, V1); bc = B.body_clearance(d['P'], road)
    res = dict(inp=str(inp), margin=margin, mode='straight', vfrac=vfrac, ext=ext, w_k=w_k, lam_e=lam_e, masked_frac=round(float(mm.mean()), 3), lap_in=round(T0, 3),
               lap_out=round(T, 3), infeasible=inf, body_clr_min=round(float(bc.min()), 4),
               hp_in=[round(x, 4) for x in straight_hp(d0['P'], d0['v'])], hp_out=[round(x, 4) for x in straight_hp(d['P'], d['v'])])
    np.savez(outp, P=d['P'], v=d['v'], ds=d['ds'], kap=d['kap'], v2lim=d['v2lim'], n=n, body_clr=bc)
    Path(str(outp) + '.json').write_text(json.dumps(res)); print(json.dumps(res))


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'straight':
    straighten(sys.argv[2], float(sys.argv[3]), sys.argv[4], *[float(x) for x in sys.argv[5:]])
