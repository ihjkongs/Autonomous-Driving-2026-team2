"""Fair version of nolimit.py: the time-optimal speed control on a fixed race line for each command ramp limit (dynamic programming), so every limiter setting gets its own best driver. Plan calculation only; no driving simulation, no training.
State: wheel speed v and lead g = command - v. Wheel: a = g/tau (tau up / down), limited to AMAX / DMAX (motor). Control: ramp rate of the command within [-LD, LA]. Pure delay is assumed to be compensated. Corner limit = same as the plans (soft wall just above it).
JUMP = largest command change within one 25 ms scan that the optimal driver uses.      usage: nolimit_dp.py LINE.npz OUT.txt"""
import sys, numpy as np
from multiprocessing import Pool
import hj_teacher97b as T
from nolimit import geom
VG = np.arange(1.2, 8.31, .05); GG = np.arange(-1.6, 1.81, .08); NU = 9
def look(F, v, g):
    i = np.clip((v - VG[0]) / .05, 0, len(VG) - 1.001); j = np.clip((g - GG[0]) / .08, 0, len(GG) - 1.001); a = i.astype(int); b = j.astype(int); i = i - a; j = j - b
    return F[a, b] * (1 - i) * (1 - j) + F[a + 1, b] * i * (1 - j) + F[a, b + 1] * (1 - i) * j + F[a + 1, b + 1] * i * j
def step(v, g, u, ds, p):
    tu, td, am, dm = p; a = np.clip(np.where(g > 0, g / tu, g / td), -dm, am); dt = ds / np.maximum(v + .5 * a * ds / v, .5); v1 = v + a * dt
    return v1, g + u * dt - (v1 - v), dt
def solve(J):
    nm, d, vl, la, ld, p = J; V, G = np.meshgrid(VG, GG, indexing='ij'); n = len(d); W = np.zeros((n + 1,) + V.shape, np.float32); U = np.r_[np.linspace(-ld, 0, NU), np.linspace(0, la, NU)[1:]]; lo, hi = -p[3] * p[1] - .05, p[2] * p[0] + .05
    def cost(i, v, g, dt): return dt + 4. * np.maximum(v / vl[i % n] - 1., 0) * dt / .02 * .25 + 5. * dt * (np.maximum(g - hi, 0) + np.maximum(lo - g, 0))
    F = np.zeros(V.shape)
    for lap in range(3):
        for i in range(n - 1, -1, -1):
            b = None
            for u in U:
                v1, g1, dt = step(V, G, u, d[i], p); c = cost(i + 1, v1, g1, dt) + look(F, v1, g1); b = c if b is None else np.minimum(b, c)
            F = b; W[i] = F
        W[n] = W[0]; F = F - F.min() if lap < 2 else F
    F0 = W[0] - W[0].min(); off = W[0].min(); W[n] = F0; v, g = float(vl[0] * .8), 0.; ts = []; ov = jump = 0.; up = dn = 0.
    for lap in range(3):
        t = 0.
        for i in range(n):
            X = [(cost(i + 1, *step(v, g, u, d[i], p)) + look(W[i + 1], *map(np.asarray, step(v, g, u, d[i], p)[:2])), u) for u in U]; u = min(X)[1]; v1, g1, dt = step(v, g, u, d[i], p)
            if lap: ov = max(ov, v1 / vl[(i + 1) % n]); dn = min(dn, u); up = max(up, u); jump = max(jump, abs(u) * .025)
            v, g, t = float(v1), float(g1), t + float(dt)
        ts.append(t)
    return nm, ts[-1], ov, jump
if __name__ == '__main__':
    P = np.asarray(np.load(sys.argv[1])['P'], float); d, kap = geom(P); J = []; o = []
    for gn, k, Ku in (('measured grip', 1.18, .135), ('hairpin-exit grip', 1.27, .13)):
        vl = T.vlat_from_kappa(kap, k, -.011, Ku, 8.)
        for mn, p in (('tau .29/.16, 3.3/8', (.29, .16, 3.3, 8.)), ('tau .45/.16, 3.3/8', (.45, .16, 3.3, 8.)), ('tau .29/.16, 6/9', (.29, .16, 6., 9.))):
            o.append('%s | %s | instant accel and brake (plan) %.2f' % (gn, mn, (d / T.fb(d, vl, p[2], p[3])).sum()))
            for ln, la, ld in (('4/7', 4, 7), ('5/7', 5, 7), ('6/8', 6, 8), ('8/8', 8, 8), ('8/12', 8, 12), ('20/20', 20, 20), ('80/80', 80, 80)): J.append(((gn, mn, ln), d, vl, float(la), float(ld), p))
    with Pool(14) as q: R = q.map(solve, J, chunksize=1)
    b = {}
    for (g, m, l), t, ov, ju in R: b.setdefault((g, m), t); o.append('%-18s %-20s ramp %-6s lap %.2f (%+.2f)  over corner limit %.3f  command step per scan %.2f m/s' % (g, m, l, t, t - b[(g, m)], ov, ju))
    open(sys.argv[2], 'w').write('\n'.join(o) + '\nNOLIMIT_DP_DONE\n'); print('\n'.join(o))
