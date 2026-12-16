"""W023: what do other node acceleration / deceleration limits give R19s? (user request 2026-12-17: "847이 기준이니까 857 856 등 등 다양한 조합으로 검토해줘")  Solo laps on the outer route, no training.
Wheel response from the car's recordings (review/field_20261216/accel_limit.txt, scripts/wheel_response.py): the wheels reach 0.94 of the command, tau 0.26 s, delay 0.04 s, and the motor current stops at about
30 A, which is 3.3 m/s2 of wheel acceleration however large the command gap is.  actuator 'car' = that; 'amp' = the same with the acceleration ceiling at 6.5 (if the motor current limit were raised).
usage: jobs OUT NAME=TS ... | run OUT WORKERS LAPS SEEDS JOBS | table OUTTXT RES"""
import json, os, sys, traceback
import numpy as np
COMBOS = [(3., 8.)] + [(a, d) for a in (4., 5., 6., 8.) for d in (6., 7., 8., 10.)]
ACT = {'car': dict(acceleration=3.3, deceleration=9., time_constant=.26, delay=.04), 'amp': dict(acceleration=6.5, deceleration=9., time_constant=.26, delay=.04)}
PL = {'E1': dict(k=1.18, b=-.011, Ku=.135, s=1.00), 'E2': dict(k=1.18, b=-.011, Ku=.135, s=1.05), 'E3': dict(k=1.26, b=-.011, Ku=.13, s=1.05)}      # evening steering fits; s = ground / wheel speed
GAIN, RES, OX, OY = .94, .05, -19.275, -2.025
ZONES = {'bend': (8.5, 12.), 'c15': (13., 17.5), 'exit': (41., 45.)}
BASE = (4., 7.)


class GainWrap:
    """the command reaching the vehicle is GAIN x the node's; the policy's own limiter state is not touched (as mzK_calib.LossWrap)"""
    def __init__(self, P, g): self.__dict__.update(P=P, gg=float(g))
    def __getattr__(self, k): return getattr(self.__dict__['P'], k)
    def bind(self, core, ctx): self.P.bind(core, ctx)
    def __call__(self, obs, vin, raw, ctx):
        steer, sp = self.P(obs, vin, raw, ctx); return steer, sp * self.gg


def field(m):
    from PIL import Image
    from scipy.ndimage import distance_transform_edt as edt
    g = np.asarray(Image.open('installation/maps/%s/%s_map.png' % (m, m)).convert('L'))[::-1] > 128; return edt(np.kron(g, np.ones((4, 4), bool))) * RES / 4


def jobs(out, *drv):
    J = [dict(name=n, ts=os.path.abspath(t), act=x, acc=a, dec=d, plant=p, wall=w) for n, t in (y.split('=', 1) for y in drv) for x in ACT for a, d in COMBOS for p in PL for w in 'nde']
    json.dump(J, open(out, 'w')); print(len(J), 'jobs')


def job(a):
    j, seed, laps = a
    try:
        import mzK_opp as O, mzK_calib as C, mzK_w021 as X
        from scipy.ndimage import map_coordinates as mc
        m = X.WALLS[j['wall']]; p = dict(C.pol_field(j['ts'], 8.), map=m); p['acc'], p['dec'] = j['acc'], j['dec']; p['lon'] = dict(p['lon'], command_acceleration=j['acc'], command_deceleration=j['dec'], **ACT[j['act']])
        P = O.P98F(dict(p, seed=seed)); kw = dict(O.H.S.REAL); kw.update(dict(O.H.GATE['PF'], **PL[j['plant']])); kw['cap'] = 8.
        r, _ = O.drive_opp(seed, GainWrap(P, GAIN), opp=None, stop=dict(X.STOP2), laps=laps, max_steps=int(laps * 2600 + 2000), **kw); L = np.array(P.log); s = O.H.S.sof(L[:, 1:3]); D = field(m); c, sn = np.cos(L[:, 3]), np.sin(L[:, 3]); g = []
        for bx in np.linspace(-.29, .29, 9):
            for by in (-.155, 0, .155): x = L[:, 1] + bx * c - by * sn; y = L[:, 2] + bx * sn + by * c; g.append(mc(D, [(y - OY) / RES * 4 - .5, (x - OX) / RES * 4 - .5], order=1))
        g = np.min(g, 0); ok = L[:, 0] > 3; z = lambda f, v, lo, hi: float(f(v[ok & (s >= lo) & (s < hi)])) if (ok & (s >= lo) & (s < hi)).any() else None
        return dict(j, seed=seed, outcome=r['outcome'], end_s=float(s[-1]), laps=(r.get('lap_times_s') or [])[1:], clr=100 * float(g[ok].min()) if ok.any() else None, v6=z(np.median, L[:, 5], 5.5, 6.5), vtop=z(np.max, L[:, 5], 0., 99.), **{'clr_' + n: (lambda q: None if q is None else 100 * q)(z(np.min, g, *r2)) for n, r2 in ZONES.items()})
    except Exception: return dict(j, seed=seed, outcome='error', tb=traceback.format_exc())


def run(out, workers, laps, seeds, jf):
    from multiprocessing import get_context
    J = [(j, int(s), int(laps)) for j in json.load(open(jf)) for s in seeds.split(',')]
    with get_context('fork').Pool(int(workers), maxtasksperchild=8) as pool: R = list(pool.imap_unordered(job, J))
    json.dump(dict(results=R), open(out, 'w'), indent=1, default=str); e = [r for r in R if r['outcome'] == 'error']; print('done', len(R), 'runs, errors', len(e)); [print(r['tb'][-900:]) for r in e[:2]]


def table(outf, resf):
    """Rule fixed before any result: a setting is SAFE when every run completes and its smallest clearance (all places, and the bend s 8.5-12) is at most 1 cm below that of 4/7 with the same actuator."""
    R = [r for r in json.load(open(resf))['results'] if r['outcome'] != 'error']; o = []
    for n in sorted({r['name'] for r in R}):
        for x in ACT:
            T = {}
            for a, d in COMBOS:
                q = [r for r in R if r['name'] == n and r['act'] == x and r['acc'] == a and r['dec'] == d]
                if not q: continue
                lp = lambda w: [np.median([np.median(r['laps']) for r in q if r['plant'] == p and r['laps'] and r['wall'] in w] or [np.nan]) for p in PL]; mn = lambda k: min([r[k] for r in q if r.get(k) is not None] or [-99.]); me = lambda k: float(np.mean([r[k] for r in q if r.get(k) is not None] or [np.nan]))
                T[a, d] = dict(ok=sum(r['outcome'] == 'complete' for r in q), n=len(q), lap=float(np.mean(lp('nde'))), e=float(np.mean(lp('e'))), clr=mn('clr'), bend=mn('clr_bend'), c15=mn('clr_c15'), exit=mn('clr_exit'), v6=me('v6'), top=me('vtop'), bad=sorted({'%.0f' % r['end_s'] for r in q if r['outcome'] != 'complete'}))
            if not T: continue
            b = T.get(BASE); o.append('%s actuator %s (wheel acceleration ceiling %.1f m/s2)' % (n, x, ACT[x]['acceleration'])); S = []
            for c, t in sorted(T.items(), key=lambda i: i[1]['lap']):
                safe = b and t['ok'] == t['n'] and t['clr'] >= b['clr'] - 1. and t['bend'] >= b['bend'] - 1.; S += [(t['lap'], c)] if safe else []
                o.append('  8/%g/%-2g complete %2d/%d lap %5.2f (%+.2f vs 8/4/7) evening walls %5.2f | clearance min %5.1f bend %5.1f c15 %5.1f hairpin exit %5.1f cm | speed at s 6 %.2f top %.2f | %s%s' % (*c, t['ok'], t['n'], t['lap'], t['lap'] - b['lap'] if b else np.nan, t['e'], t['clr'], t['bend'], t['c15'], t['exit'], t['v6'], t['top'], 'SAFE' if safe else '-', ' stopped at s ' + ','.join(t['bad']) if t['bad'] else ''))
            o.append('FASTEST_SAFE %s %s %s' % (n, x, '8/%g/%g %.2f s' % (*min(S)[1], min(S)[0]) if S else 'none'))
    open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))


if __name__ == '__main__': globals()[sys.argv[1]](*sys.argv[2:])
