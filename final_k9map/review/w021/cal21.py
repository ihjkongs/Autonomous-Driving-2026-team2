# R21 in the simulator against R21 on the car (12/16 23:31 limit 6, 23:33 limit 8) on the night walls: lap, time per stretch, speed at s 6, clearance at the first bend and the hairpin exit; vehicle and wheel response variants
import os, sys, itertools, numpy as np, mzK_w021 as X, mzK_calib as C, mzK_w023 as W
from multiprocessing import get_context
from scipy.ndimage import map_coordinates as mc
X.WALLS['x'] = X.MAP + '_x'; ST = [0, 5, 13, 19, 29, 41, 50.9]
REAL = {6.: dict(lap=11.79, st=[.80, 1.74, 1.32, 1.78, 3.86, 2.32], v6=5.17, bend=14.6, bmin=11.8, exit=16.2), 8.: dict(lap=11.72, st=[.72, 1.75, 1.37, 1.73, 3.88, 2.25], v6=5.49, bend=2.8, bmin=0., exit=19.2)}      # car: wheel speed at s 6, clearance median / min of the passes at speed
def job(a):
    nm, (k, b, Ku, sv, sd, st), (acc, dec, tau, dl, gain), cap, seed = a
    import mzK_opp as O
    p = dict(C.pol_field(TS, cap), map=X.WALLS['x']); p['lon'] = dict(p['lon'], acceleration=acc, deceleration=dec, time_constant=tau, delay=dl); P = O.P98F(dict(p, seed=seed)); kw = dict(O.H.S.REAL); kw.update(dict(O.H.GATE['PF'], k=k, b=b, Ku=Ku, s=sv, steer_delay=sd, steer_tau=st)); kw['cap'] = cap
    r, _ = O.drive_opp(seed, W.GainWrap(P, gain), opp=None, stop=dict(X.STOP2), laps=4, max_steps=12400, **kw); L = np.array(P.log); s = O.H.S.sof(L[:, 1:3]); D = W.field(X.WALLS['x']); c, sn = np.cos(L[:, 3]), np.sin(L[:, 3])
    g = np.min([mc(D, [(L[:, 2] + bx * sn + by * c - W.OY) / W.RES * 4 - .5, (L[:, 1] + bx * c - by * sn - W.OX) / W.RES * 4 - .5], order=1) for bx in np.linspace(-.29, .29, 9) for by in (-.155, 0, .155)], 0)
    u = np.unwrap(s * 2 * np.pi / 50.9) * 50.9 / 2 / np.pi; u = np.maximum.accumulate(u); q = np.r_[True, np.diff(u) > 1e-4]; T = []; B = []; V = []; E = []
    for n in range(1, int(u[-1] // 50.9) + 1):
        e = [n * 50.9 + x for x in ST]
        if u[0] <= e[0] and u[-1] >= e[-1]: T.append(np.diff(np.interp(e, u[q], L[q, 0])))
        z = lambda lo, hi: (u >= n * 50.9 + lo) & (u <= n * 50.9 + hi)
        if z(8.5, 12.).sum() > 5: B.append(100 * g[z(8.5, 12.)].min()); V.append(np.interp(n * 50.9 + 6, u[q], L[q, 5]) / sv)
        if z(41., 45.).sum() > 5: E.append(100 * g[z(41., 45.)].min())
    return nm, cap, r['outcome'], np.mean(r['lap_times_s'][1:]) if len(r.get('lap_times_s') or []) > 1 else np.nan, np.median(T, 0) if T else np.full(6, np.nan), B, V, E, float(s[-1])
if __name__ == '__main__':
    X.patch(); TS = sys.argv[1]; ONLY = sys.argv[2].split(',') if len(sys.argv) > 2 else None
    VE = {'C3': (1.18, -.011, .12, 1., 0, .04), 'E1': (1.26, -.0125, .128, 1., 0, .04), 'E3': (1.26, -.0125, .13, 1.05, 0, .04), 'N1': (1.09, -.0097, .096, 1., 0, .04), 'N2': (1.09, -.0097, .096, 1.07, 0, .04), 'N3': (1.09, -.0097, .096, 1.07, 1, .06), 'N4': (1.09, -.0097, .096, 1.07, 2, .06), 'N5': (1.14, -.0097, .112, 1.07, 1, .06)}
    LN = {'old': (2.75, 5.5, .30, .04, 1.), 'new': (3.3, 9., .28, .04, .94)}
    J = [('%s/%s' % (v, l), VE[v], LN[l], c, 302001) for v in VE for l in LN for c in (6., 8.) if not ONLY or '%s/%s' % (v, l) in ONLY]
    with get_context('fork').Pool(11, maxtasksperchild=4) as pool: R = pool.map(job, J, chunksize=1)
    f = lambda x: ' '.join('%.2f' % i for i in x)
    for c in (6., 8.): print('car limit %.0f  lap %.2f stretches %s | wheel at s6 %.2f | bend median %.1f min %.1f | hairpin exit min %.1f' % (c, REAL[c]['lap'], f(REAL[c]['st']), REAL[c]['v6'], REAL[c]['bend'], REAL[c]['bmin'], REAL[c]['exit']))
    for nm, c, oc, lap, st, B, V, E, se in R: print('%-7s limit %.0f %-9s lap %5.2f (%+.2f) stretches %s rms %.2f | wheel at s6 %.2f | bend median %5.1f min %5.1f | exit min %5.1f%s' % (nm, c, oc, lap, lap - REAL[c]['lap'], f(st), np.sqrt(np.nanmean((st - REAL[c]['st']) ** 2)), np.median(V) if V else np.nan, np.median(B) if B else np.nan, min(B or [np.nan]), min(E or [np.nan]), '' if oc == 'complete' else ' END s %.1f' % se))
