# R21 in the simulator against R21 on the car (12/16 23:31 limit 6, 23:33 limit 8) on the night walls: lap, time per stretch, speed at s 6, clearance at the first bend and the hairpin exit; vehicle and wheel response variants
import os, sys, itertools, numpy as np, mzK_w021 as X, mzK_calib as C, mzK_w023 as W
from multiprocessing import get_context
from scipy.ndimage import map_coordinates as mc
X.WALLS['x'] = X.MAP + '_x'; ST = [0, 5, 13, 19, 29, 41, 50.9]
REAL = {6.: dict(lap=11.79, st=[.80, 1.74, 1.32, 1.78, 3.86, 2.32], v6=5.17, bend=14.6, bmin=11.8, exit=16.2), 8.: dict(lap=11.72, st=[.72, 1.75, 1.37, 1.73, 3.88, 2.25], v6=5.49, bend=2.8, bmin=0., exit=19.2)}      # car: wheel speed at s 6, clearance median / min of the passes at speed
class BT:      # less turning while braking: steer x (1 - c * brake gap), gap = wheel speed - command, up to 1 m/s
    def __init__(self, P, c): self.__dict__.update(P=P, c=float(c))
    def __getattr__(self, k): return getattr(self.__dict__['P'], k)
    def bind(self, core, ctx): self.P.bind(core, ctx)
    def __call__(self, obs, vin, raw, ctx):
        st, sp = self.P(obs, vin, raw, ctx); return st * (1 - self.c * float(np.clip(float(np.ravel(vin)[0]) - sp, 0, 1.))), sp
def job(a):
    nm, (k, b, Ku, sv, sd, st, bt), (acc, dec, tau, dl, gain), cap, seed = a
    import mzK_opp as O
    p = dict(C.pol_field(TS, cap), map=X.WALLS['x']); p['lon'] = dict(p['lon'], acceleration=acc, deceleration=dec, time_constant=tau, delay=dl); P = O.P98F(dict(p, seed=seed)); kw = dict(O.H.S.REAL); kw.update(dict(O.H.GATE['PF'], k=k, b=b, Ku=Ku, s=sv, steer_delay=sd, steer_tau=st)); kw['cap'] = cap
    r, _ = O.drive_opp(seed, BT(W.GainWrap(P, gain), bt), opp=None, stop=dict(X.STOP2), laps=4, max_steps=12400, **kw); L = np.array(P.log); s = O.H.S.sof(L[:, 1:3]); D = W.field(X.WALLS['x']); c, sn = np.cos(L[:, 3]), np.sin(L[:, 3])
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
    import json
    X.patch(); ST0 = {'C3': (1.18, -.011, .12), 'N': (1.09, -.0097, .096), 'E': (1.26, -.0125, .13)}; LN = (3.3, 9., .28, .04, .94); D = sys.argv[1]
    VE = {'%s d%d s%.2f' % (n, d, v): (*q, v, d, .04, 0.) for n, q in ST0.items() for d in (0, 1) for v in (1.02, 1.045, 1.07)}
    DR = [('R21L6', sys.argv[2], 6., 'x', 11.79), ('R21L8', sys.argv[2], 8., 'x', 11.72), ('R19s', D + '/final_out_R19s_S_r4.ts', 8., 'e', 11.79), ('R17s', D + '/final_out_R17s_S_r4.ts', 8., 'e', 11.83), ('R17f', D + '/final_out_R17f_S_r5.ts', 8., 'e', 11.77)]
    J = [(d, v, sd) for v in VE for d in DR for sd in (302001, 302002)]
    global one
    def one(a):
        global TS
        (n, ts, cap, w, lap), v, sd = a; TS = ts; X.WALLS['x'] = X.MAP + '_' + w; return n, v, lap, job((v, VE[v], LN, cap, sd))
    with get_context('fork').Pool(11, maxtasksperchild=4) as pool: R = pool.map(one, J, chunksize=1)
    O = []
    for v in VE:
        q = [r for r in R if r[1] == v]; e = [r[3][3] - r[2] for r in q if r[3][2] == 'complete']; bad = sum(r[3][2] != 'complete' for r in q); t = ' '.join('%s %s' % (d[0], '/'.join(('%+.2f' % (r[3][3] - r[2])) if r[3][2] == 'complete' else 'X%.0f' % r[3][8] for r in q if r[0] == d[0])) for d in DR); O.append((bad, np.sqrt(np.mean(np.square(e))) if e else 9., v, np.mean(e) if e else np.nan, t))
    for b, rm, v, m, t in sorted(O): print('%-11s crashes %d/10 lap error rms %.2f mean %+.2f | %s' % (v, b, rm, m, t))
