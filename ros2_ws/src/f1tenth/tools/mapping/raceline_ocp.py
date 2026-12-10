"""Minimum-lap-time racing line as an optimal control problem (CasADi + IPOPT).

The min-curvature line (raceline.py) is not the fastest line: before a long straight it pays to
turn in late, finish the turn early and reach the straight already aligned, then accelerate.
Here the whole lap is solved at once for minimum time, under the limits measured on the real car.

Model (curvilinear, along a smoothed centerline with arclength s and curvature kr):
  states   n (lateral offset, left +), xi (heading relative to the reference), v (speed)
  controls k (path curvature the car drives), a (longitudinal acceleration)
  dt/ds  = (1 - n kr) / (v cos xi)
  dn/ds  = (1 - n kr) tan xi
  dxi/ds = k (1 - n kr) / cos xi - kr
  dv/ds  = a * dt/ds
Constraints (real car, 12/07 SLAM unless noted):
  |k| <= steer_margin * tan(eff(v)) / wheelbase, eff = effective full-lock steering
        0.48 rad standstill, 0.44 @1.3 m/s, 0.34 @2.1, 0.31 @2.7, 0.29 @3.5 (flat above)
  (v^2 k / a_lat)^2 + (a / a_brk)^2 <= 1,  a <= a_acc (1 - (v^2 k / a_lat)^2),  a >= -a_brk
  the same two with k / kmax(v) in place of v^2 k / a_lat (full lock = tyres at the limit)
  steering rate |dk/dt| * wheelbase <= steer_rate (rad/s)
  wall distance >= margin on both sides, v <= v_max
Objective: lap time + small penalties on curvature/acceleration changes. The lap is periodic.

usage: python raceline_ocp.py <maps_dir> <NAME> [--out NAME_raceline.csv] [--a_lat 6] ...
"""
import argparse, os, sys, time
import numpy as np
import casadi as ca
from scipy.interpolate import CubicSpline

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from raceline import closed_resample, geometry, MapGeo, smooth_kappa, smooth_closed_xy, min_curvature

WHEELBASE = 0.33
EFF_V = [0.0, 1.3, 2.1, 2.7, 3.5, 4.5, 6.0, 9.0]
EFF_S = [0.48, 0.442, 0.338, 0.311, 0.293, 0.293, 0.293, 0.293]


def kmax_of_v(v, steer_margin):
    return steer_margin * np.tan(np.interp(v, EFF_V, EFF_S)) / WHEELBASE


def line_speed(xy, a, ds):
    """speed profile of a closed line under the same limits (forward/backward passes), for checking."""
    xy, _ = closed_resample(xy, ds)
    _, kappa, _ = geometry(xy); kappa = smooth_kappa(kappa)
    seg = np.hypot(*np.diff(np.vstack([xy, xy[:1]]), axis=0).T)
    vg = np.linspace(0.0, a.v_max, 601)
    kg = kmax_of_v(vg, a.steer_margin)
    n = len(kappa); vl = np.empty(n)
    for i, k in enumerate(np.abs(kappa)):
        ok = (kg >= k) & (vg ** 2 * k <= a.a_lat)
        vl[i] = vg[ok].max() if ok.any() else 0.5
    ak = np.abs(kappa)
    # steering rate, as in the OCP: |dk/ds| * v * wheelbase <= steer_rate
    dkds = np.abs(np.roll(kappa, -1) - kappa) / seg
    vl = np.minimum(vl, a.steer_rate / np.maximum(dkds * WHEELBASE, 1e-9))
    vl = np.maximum(vl, 0.5)
    v = vl.copy()

    def use(vv, i):
        # friction use of the OCP constraints: max of lateral acceleration and steering use (k / kmax(v)), both
        # combine with the longitudinal acceleration as ay^2 + (acc / a_brk)^2 <= 1 and acc <= a_acc (1 - ay^2).
        # 12/09: was (v / vl)^2, which under-counts where the steering limit binds; the written profile then broke
        # the OCP's combined constraints by up to 46% (s 28-36, 54 m on QUAL1201)
        return min(max(vv * vv * ak[i] / a.a_lat, ak[i] / kmax_of_v(vv, a.steer_margin)), 1.0)

    for _ in range(3):
        for i in range(1, 2 * n):  # accelerating out of k (the OCP applies the limit at the node, with its speed)
            j, k = i % n, (i - 1) % n
            ay = use(v[k], k)
            v[j] = min(v[j], np.sqrt(v[k] ** 2 + 2 * a.a_acc * (1 - ay * ay) * seg[k]))
        for i in range(2 * n - 2, -1, -1):  # braking at j into k = j + 1 (k is already final in this pass)
            j, k = i % n, (i + 1) % n
            vj = v[j]
            for _ in range(4):  # the OCP limits the braking at j with the friction use at j's own speed
                ay = use(vj, j)
                vj = min(v[j], np.sqrt(v[k] ** 2 + 2 * a.a_brk * np.sqrt(max(1 - ay * ay, 0.0)) * seg[j]))
            v[j] = vj
    over = np.abs(kappa) > kmax_of_v(v, a.steer_margin) + 1e-3
    return dict(xy=xy, kappa=kappa, v=v, seg=seg, T=float(np.sum(seg / v)), over=int(over.sum()))


def check_profile(xy, kappa, v, a, geo):
    """residuals of the written profile against the OCP constraints (1.0 = at the limit), checked at each node with
    the acceleration of the segment that starts there."""
    seg = np.hypot(*np.diff(np.vstack([xy, xy[:1]]), axis=0).T)
    ax = (np.roll(v, -1) ** 2 - v ** 2) / (2 * seg)
    ak = np.abs(kappa)
    u = np.maximum(v * v * ak / a.a_lat, ak / kmax_of_v(v, a.steer_margin))
    brake = u ** 2 + (np.minimum(ax, 0) / a.a_brk) ** 2
    acc = np.where(ax > 0, ax / (a.a_acc * np.maximum(1 - u ** 2, 1e-9)), 0.0)
    rate = np.abs(np.roll(kappa, -1) - kappa) / seg * v * WHEELBASE / a.steer_rate
    clear = geo.clearance(xy)
    out = dict(brake=float(brake.max()), accel=float(acc.max()), rate=float(rate.max()), use=float(u.max()),
               clear_min=float(clear.min()), n_bad=int(np.sum((brake > 1.01) | (acc > 1.01) | (rate > 1.01))))
    print('    check: braking+turning max %.3f, accelerating max %.3f, steering rate max %.3f, steering/lateral use max %.3f '
          '(1 = limit), points over 1.01: %d, wall clearance min %.3f m (margin %.2f)'
          % (out['brake'], out['accel'], out['rate'], out['use'], out['n_bad'], out['clear_min'], a.margin))
    return out


def report(name, r, geo):
    print(f'{name:>9}: lap {r["T"]:.2f} s, length {r["seg"].sum():.1f} m, speed {r["v"].min():.2f}-{r["v"].max():.2f} m/s, '
          f'max |kappa| {np.abs(r["kappa"]).max():.2f}, wall clearance min {geo.clearance(r["xy"]).min():.2f} m, '
          f'points over steering limit {r["over"]}')


def solve(ref, kr, nrm, lo, hi, a, init):
    N = len(ref); h = a.h
    opti = ca.Opti()
    n = opti.variable(N); xi = opti.variable(N); v = opti.variable(N)
    k = opti.variable(N); acc = opti.variable(N)
    eff = ca.interpolant('eff', 'linear', [EFF_V], EFF_S)

    def dyn(i):
        f = 1 - n[i] * kr[i]
        dt = f / (v[i] * ca.cos(xi[i]))
        return dt, ca.vertcat(f * ca.tan(xi[i]), k[i] * f / ca.cos(xi[i]) - kr[i], acc[i] * dt)

    T = 0
    for i in range(N):
        j = (i + 1) % N
        dti, fi = dyn(i); dtj, fj = dyn(j)
        xi_j = xi[j] + (2 * np.pi if False else 0)
        opti.subject_to(ca.vertcat(n[j], xi[j], v[j]) - ca.vertcat(n[i], xi[i], v[i]) == h / 2 * (fi + fj))
        T = T + h / 2 * (dti + dtj)
        # steering rate: |dk/ds| * v * wheelbase <= steer_rate
        opti.subject_to(opti.bounded(-a.steer_rate, (k[j] - k[i]) / h * v[i] * WHEELBASE, a.steer_rate))
    ay = v ** 2 * k / a.a_lat
    opti.subject_to(opti.bounded(lo, n, hi))
    opti.subject_to(opti.bounded(0.5, v, a.v_max))
    opti.subject_to(opti.bounded(-1.0, xi, 1.0))
    opti.subject_to(opti.bounded(-a.a_brk, acc, a.a_acc))
    opti.subject_to(ay ** 2 + (acc / a.a_brk) ** 2 <= 1)
    opti.subject_to(acc <= a.a_acc * (1 - ay ** 2))
    kmax = a.steer_margin * ca.tan(eff(v)) / WHEELBASE
    opti.subject_to(k <= kmax); opti.subject_to(-k <= kmax)
    # at full lock the front tyres already slide (only ~60% of the steering turns the car),
    # so steering use counts against the friction budget like lateral acceleration does
    ks = k / kmax
    opti.subject_to(ks ** 2 + (acc / a.a_brk) ** 2 <= 1)
    opti.subject_to(acc <= a.a_acc * (1 - ks ** 2))
    dk = k - ca.vertcat(k[1:], k[0]); da = acc - ca.vertcat(acc[1:], acc[0])
    opti.minimize(T + a.w_dk * ca.sumsqr(dk) + a.w_da * ca.sumsqr(da))
    for var, val in zip((n, xi, v, k, acc), init):
        opti.set_initial(var, val)
    opti.solver('ipopt', {'print_time': False}, {'max_iter': 3000, 'print_level': 0, 'tol': 1e-6, 'acceptable_tol': 1e-4})
    try:
        sol = opti.solve(); st = 'ok'
    except RuntimeError as e:
        sol = opti.debug; st = f'not converged ({e})'
    val = lambda x: np.array(sol.value(x)).ravel()
    return val(n), val(xi), val(v), val(k), val(acc), float(sol.value(T)), st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('maps_dir'); ap.add_argument('name')
    ap.add_argument('--margin', type=float, default=0.35, help='kept from walls (m): half width 0.15 + safety; 0.30 is 0.7 s faster on QUAL1201 but not robust in the sim check')
    ap.add_argument('--a_lat', type=float, default=6.0, help='lateral acceleration limit (m/s^2)')
    ap.add_argument('--a_acc', type=float, default=5.0, help='same as real_a_acc in configs/task/f1tenth.yaml')
    ap.add_argument('--a_brk', type=float, default=6.0, help='same as real_a_brk in configs/task/f1tenth.yaml')
    ap.add_argument('--v_max', type=float, default=8.0, help='top speed of the line (m/s), same as max_speed in configs/task/f1tenth.yaml')
    ap.add_argument('--steer_margin', type=float, default=1.0, help='fraction of the measured effective steering to plan with')
    ap.add_argument('--steer_rate', type=float, default=2.0, help='max steering rate (rad/s); sim sv_max 2.65')
    ap.add_argument('--h', type=float, default=0.2, help='grid step along the reference (m)')
    ap.add_argument('--w_dk', type=float, default=0.05); ap.add_argument('--w_da', type=float, default=0.002)
    ap.add_argument('--ds', type=float, default=0.1, help='output spacing (m)')
    ap.add_argument('--steer_table', default=None, help='configs/task/steer_<name>.yaml (eff_v / eff_s) instead of EFF_V / EFF_S')
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    if a.steer_table:
        from ruamel.yaml import YAML
        st = YAML().load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                           'configs', 'task', f'steer_{a.steer_table}.yaml')))
        EFF_V[:] = [float(x) for x in st['eff_v']]; EFF_S[:] = [float(x) for x in st['eff_s']]
        print('steering table', a.steer_table, list(zip(EFF_V, EFF_S)))

    d = os.path.join(a.maps_dir, a.name)
    cl = np.loadtxt(os.path.join(d, f'{a.name}_centerline.csv'), delimiter=',')
    ref, _ = closed_resample(cl[:, :2], 0.1)
    for _ in range(3):  # the centerline has a small kink where the mapping lap was closed
        ref, _ = closed_resample(smooth_closed_xy(ref, 9), 0.1)
    geo = MapGeo(d, a.name)
    report('mincurv', line_speed(min_curvature(ref.copy(), geo, a.margin, ds=0.1), a, a.ds), geo)

    ref, L = closed_resample(ref, a.h)
    a.h = L / len(ref)
    # reference heading, normals and curvature from one periodic spline, so the OCP's model of the
    # reference matches the geometry used to rebuild the line
    N = len(ref); sn = np.arange(N + 1) * a.h
    rs = CubicSpline(sn, np.vstack([ref, ref[:1]]), axis=0, bc_type='periodic')
    d1, d2 = rs.derivative(1)(sn[:-1]), rs.derivative(2)(sn[:-1])
    sp = np.linalg.norm(d1, axis=1)
    kr = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / sp ** 3
    tng = d1 / sp[:, None]; nrm = np.stack([-tng[:, 1], tng[:, 0]], 1)
    w = geo.widths(ref, nrm)
    lo, hi = -(w[:, 0] - a.margin), w[:, 1] - a.margin
    lim = 0.8 / np.maximum(np.abs(kr), 1e-3)  # never past the reference's centre of curvature
    hi = np.where(kr > 0, np.minimum(hi, lim), hi); lo = np.where(kr < 0, np.maximum(lo, -lim), lo)
    # neighbours: the wall can come closer between grid points
    lo = np.maximum.reduce([np.roll(lo, s) for s in (-1, 0, 1)]); hi = np.minimum.reduce([np.roll(hi, s) for s in (-1, 0, 1)])
    bad = lo > hi; mid = 0.5 * (lo + hi); lo[bad] = mid[bad] - 1e-3; hi[bad] = mid[bad] + 1e-3
    N = len(ref)
    v0 = np.minimum(a.v_max, np.minimum(np.sqrt(a.a_lat / np.maximum(np.abs(kr), 1e-3)), 2.0))
    print(f'grid {N} nodes, h {a.h:.3f} m, corridor after margin min {np.min(hi - lo):.2f} m')
    t0 = time.time()
    # continuation: a tight steering limit is hard to reach from the centerline, so solve with a
    # looser limit first and tighten it step by step, warm-starting from the previous solution
    target = a.steer_margin
    steps = [target] if target >= 0.9 else list(np.arange(0.9, target, -0.025)) + [target]
    init = (np.clip(0, lo, hi), np.zeros(N), v0, kr, np.zeros(N))
    for sm in steps:
        a.steer_margin = float(sm)
        n, xi, v, k, acc, T, st = solve(ref, kr, nrm, lo, hi, a, init)
        if len(steps) > 1: print(f'  steer_margin {sm:.3f}: {st[:20]} lap {T:.2f} s')
        if not st.startswith('ok'):
            break
        init = (n, xi, v, k, acc)
    a.steer_margin = target
    print(f'IPOPT {st}: lap {T:.2f} s in {time.time() - t0:.0f} s, speed {v.min():.2f}-{v.max():.2f}, '
          f'max |k| {np.abs(k).max():.2f}, offsets {n.min():.2f}..{n.max():.2f} m')

    # smooth reconstruction: periodic splines of the reference and the offsets, sampled at ds
    sn = np.arange(N + 1) * a.h
    per = lambda y: CubicSpline(sn, np.r_[y, y[:1]], axis=0, bc_type='periodic')
    sf = np.arange(0, N * a.h, a.ds)
    rf = per(ref)(sf); drf = per(ref).derivative()(sf)
    tf = drf / np.linalg.norm(drf, axis=1, keepdims=True); nf = np.stack([-tf[:, 1], tf[:, 0]], 1)
    nn = per(n)(sf)
    xy = rf + nn[:, None] * nf
    r = line_speed(xy, a, a.ds)
    report('ocp', r, geo)
    xy = r['xy']
    j0 = int(np.argmin(np.hypot(*(xy - ref[0]).T)))
    xy = np.roll(xy, -j0, 0); kappa = np.roll(r['kappa'], -j0)
    vo = np.roll(r['v'], -j0)  # speed profile recomputed on the final geometry with the same limits
    psi, _, _ = geometry(xy)
    seg = np.hypot(*np.diff(np.vstack([xy, xy[:1]]), axis=0).T)
    s = np.r_[0, np.cumsum(seg)[:-1]]
    ax = (np.roll(vo, -1) ** 2 - vo ** 2) / (2 * seg)
    print(f'written profile: lap {np.sum(seg / vo):.2f} s')
    check_profile(xy, kappa, vo, a, geo)
    out = os.path.join(d, a.out or f'{a.name}_raceline.csv')
    with open(out, 'w') as f:
        f.write(f'# min-time OCP line: margin {a.margin} m, a_lat {a.a_lat}, a_acc {a.a_acc}, a_brk {a.a_brk}, v_max {a.v_max}, '
                f'steer_margin {a.steer_margin}, steer_rate {a.steer_rate}, lap {np.sum(seg / vo):.2f} s\n')
        f.write('# s_m; x_m; y_m; psi_rad; kappa_radpm; vx_mps; ax_mps2\n')
        for row in zip(s, xy[:, 0], xy[:, 1], psi, kappa, vo, ax):
            f.write(';'.join(f'{x:.5f}' for x in row) + '\n')
    print('wrote', out)


if __name__ == '__main__':
    main()
