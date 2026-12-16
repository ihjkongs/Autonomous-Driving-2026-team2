"""Second left corner (centreline s 13-16.5): is the inside faster? (a plan calculation, no driving simulation and no training)
The time-optimal line is solved again with the line forced to the inside of s 14-16, for several vehicles, and compared with the free optimum and with the line the R21 teacher follows.
usage: inner.py OUT.txt"""
import os, sys, numpy as np
os.environ['HJ98_COMBO'] = 'K3'
from multiprocessing import get_context
VEH = {'plan (k1.18 Ku.15 acc4 dec5)': dict(k=1.18, Ku=.15, acc=4., dec=5., vmax=7.), 'car as measured (Ku.12 acc2.6 dec5.5)': dict(k=1.18, Ku=.12, acc=2.6, dec=5.5, vmax=7.), 'car, hairpin-exit grip (k1.27 Ku.13 acc3.3 dec5.5)': dict(k=1.27, Ku=.13, acc=3.3, dec=5.5, vmax=7.), 'better grip and motor (k1.30 Ku.05 acc5 dec8)': dict(k=1.30, Ku=.05, acc=5., dec=8., vmax=8.)}
FORCE = {'free': None, 'inside >= 0.00': 0., 'inside >= +0.15': .15, 'inside >= +0.30': .30}
def setup(margin=.13):
    import hj_tline98a as T; from PIL import Image; from scipy import ndimage; B = T.B; M = 'FinalIsland_20261216_out'
    nar = np.asarray(Image.open('installation/maps/%s_n/%s_n_map.png' % (M, M)).convert('L'))[::-1] > 128; road, edt, spk, cl = B.load_road(False); road = road & nar; edt = ndimage.distance_transform_edt(road) * B.RES - B.RES / 2
    s, C, N, kr, L = B.reference(cl); lo, hi, bad = B.corridor(edt, C, N, kr, B.HALF_W + margin); return B, s, C, N, lo, hi
def one(a):
    v, f = a; B, s, C, N, lo, hi = setup(); V = B.Veh(b=-.011, sv=2.65, **VEH[v]); best = None; z = (s >= 14) & (s <= 16); lo = lo.copy()
    if FORCE[f] is not None: lo[z] = np.minimum(np.maximum(lo[z], FORCE[f]), hi[z] - .01)
    for st in ('mid', 'in', 'out'):
        n0 = np.clip(np.zeros(len(s)), lo, hi); g = (s > 12) & (s < 18); n0[g] = {'mid': n0[g], 'in': np.clip(hi[g] - .03, lo[g], hi[g]), 'out': np.clip(lo[g] + .03, lo[g], hi[g])}[st]; n = B.mincurv(C, N, lo, hi, n0, iters=150) if st == 'mid' else n0
        try: n = B.optimise_spline(C, N, lo, hi, V, n, iters=120)
        except Exception as e: continue
        t, inf, d = B.evaluate(C, N, n, V)
        if inf < .05 and (best is None or t < best[0]): best = (t, n, d, st)
    if best is None: return v, f, None
    t, n, d, st = best; dt = d['ds'] / np.maximum(d['v'], .1); return v, f, (t, dt[(s >= 8) & (s < 20)].sum(), [float(np.interp(x, s, n)) for x in range(8, 21)], [float(np.interp(x, s, d['v'])) for x in range(8, 21)], d['ds'][(s >= 8) & (s < 20)].sum(), st)
if __name__ == '__main__':
    J = [(v, f) for v in VEH for f in FORCE]; O = []
    B, s, C, N, lo, hi = setup(); P = lambda x: print(x, flush=True) or O.append(x); P('s                 ' + ' '.join('%5d' % x for x in range(8, 21))); P('room for the car centre (13 cm wall margin): left %s | right %s' % (' '.join('%+.2f' % np.interp(x, s, hi) for x in range(8, 21)), ' '.join('%+.2f' % np.interp(x, s, lo) for x in range(8, 21))))
    with get_context('fork').Pool(6, maxtasksperchild=1) as p:
        R = {(v, f): r for v, f, r in p.imap_unordered(one, J)}
    for v in VEH:
        P(v); b = R[(v, 'free')]
        for f in FORCE:
            r = R[(v, f)]
            if r is None: P('  %-16s no solution' % f); continue
            P('  %-16s lap %.2f (%+.2f) s 8-20 %.2f s (%+.2f), path there %.2f m [%s]\n      offset %s\n      speed  %s' % (f, r[0], r[0] - b[0], r[1], r[1] - b[1], r[4], r[5], ' '.join('%+5.2f' % x for x in r[2]), ' '.join('%5.2f' % x for x in r[3])))
    open(sys.argv[1], 'w').write('\n'.join(O) + '\n')
