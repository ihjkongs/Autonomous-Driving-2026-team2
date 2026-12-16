"""How much could a model gain if it were trained for (and driven with) no command ramp limit? Plan calculation, not a driving simulation, no training.
A perfect driver on a fixed race line. The wheel follows the command like the measured car: a = (ratio*cmd - v)/tau, at most AMAX up and DMAX down (motor current limit), pure delay.
The driver knows the wheel's lag: command = plan + lag * planned acceleration, the lowest such value over the next LEAD seconds (brakes early, never accelerates early). The plan's acc/dec, its margin and LEAD are chosen
per limiter setting (= the best that retraining could learn), under the rule that the speed never exceeds the corner limit by more than OVER.
usage: nolimit.py LINES_DIR OUT.txt"""
import sys, numpy as np, itertools
from multiprocessing import Pool
import hj_teacher97b as T
DT = .0125; LE = np.arange(0, .61, .05); OVER = 1.05
def geom(P):
    Q = np.vstack([P[-3:], P, P[:3]]); d = np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1); dx = np.gradient(Q[:, 0])[3:-3]; dy = np.gradient(Q[:, 1])[3:-3]; h = np.unwrap(np.arctan2(dy, dx))
    kap = np.gradient(np.r_[h[-1] - 2 * np.pi * np.round((h[-1] - h[0]) / 2 / np.pi), h, h[0] + 2 * np.pi * np.round((h[-1] - h[0]) / 2 / np.pi)])[1:-1] / d; w = max(1, int(.25 / d.mean())); ker = np.hanning(2 * w + 3)[1:-1]; ker /= ker.sum()
    return d, np.convolve(np.r_[kap[-w:], kap, kap[:w]], ker, 'valid')
def drive(d, vl, vp, lead, la, ld, amax, dmax, tu, td, delay):
    s = np.r_[0, np.cumsum(d)]; L = s[-1]; sv = np.r_[s[:-1], L]; VP = np.r_[vp, vp[0]]; VL = np.r_[vl, vl[0]]; ap = (np.roll(vp, -1) ** 2 - vp ** 2) / (2 * d); w_ = vp + np.where(ap > 0, tu, td) * ap; WU = np.r_[w_, w_[0]]; nd = int(round(delay / DT)); x = 0.; v = c = float(vp[0]); q = [c] * (nd + 1); t = 0.; lap = []; ov = 0.; last = 0.
    while len(lap) < 3 and t < 60:
        h = x + v * (delay + LE[LE <= lead + 1e-9]); want = float(np.min(np.interp(h % L, sv, WU)))
        c = want if la is None else float(np.clip(want, c - ld * DT, c + la * DT)); q.append(c); u = q[-1 - nd]
        a = (u - v) / (tu if u > v else td); a = min(amax, max(-dmax, a)); v = max(.3, v + a * DT); x += v * DT; t += DT
        if lap: ov = max(ov, v / np.interp(x % L, sv, VL))
        if x >= L * (len(lap) + 1): lap.append(t - last); last = t
    return (lap[-1] if len(lap) == 3 else 99.), ov
def best(a):
    nm, P, k, Ku, la, ld, amax, dmax = a; d, kap = geom(P); vl = T.vlat_from_kappa(kap, k, -.011, Ku, 8.); r = (99., 0, 0, 0, 0)
    for pa, pd, lead in itertools.product((2.5, 3.3, 4.5, 6.), (4., 5., 6., 7., 8., 9.), (0., .1, .2, .3, .4)):
        for g in (.94, .97, 1., 1.03):
            vp = T.fb(d, g * vl, pa, pd); t, ov = drive(d, vl, vp, lead, la, ld, amax, dmax, .29, .16, .04)
            if ov <= OVER and t < r[0]: r = (t, pa, pd, lead, g)
    return a, r
if __name__ == '__main__':
    P = np.asarray(np.load(sys.argv[1] + '/F.npz')['P'], float); o = []; J = []
    for grip, k, Ku in (('cornering as measured (k 1.18 Ku .135)', 1.18, .135), ('hairpin exit grip (k 1.27 Ku .13)', 1.27, .13)):
        for mot, amax, dmax in (('motor as now (30 A)', 3.3, 8.), ('motor limit lifted', 6., 9.)):
            for ln, la, ld in (('4/7', 4., 7.), ('6/8', 6., 8.), ('8/8', 8., 8.), ('none', None, None)): J.append(((grip, mot, ln), P, k, Ku, la, ld, amax, dmax))
    with Pool(14) as p: R = p.map(best, J, chunksize=1)
    b = {}
    for a, r in R:
        g, m, l = a[0]; b.setdefault((g, m), r[0]); o.append('%-40s %-20s limiter %-5s lap %.2f (%+.2f)  plan acc %g dec %g lead %.1f margin %.2f' % (g, m, l, r[0], r[0] - b[(g, m)], *r[1:]))
    open(sys.argv[2], 'w').write('\n'.join(o) + '\nNOLIMIT_DONE\n'); print('\n'.join(o))
