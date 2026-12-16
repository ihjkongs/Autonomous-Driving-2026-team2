"""Steering-linked speed cap (final_k9map W015, 2026-12-16): the real car turns less than every gate plant (field bags 12/14-12/16:
kappa*L = tan(k*u + b) / (1 + Ku*v^2) with k ~1.03-1.18, Ku ~0.11-0.15 vs PF k 1.30, Ku 0.09), so B enters the left-end hairpin
(R 0.79-0.93 m) at 2.2-2.6 m/s and the front corners touch the outer hose every lap at cap 3.  Rule (node side, before the speed
limiter, like left_assist / ApproachSlow): from the policy steering u,

    a = |u|;  cap(a) = inf (a <= u0),  vtop + (vmin - vtop) * (a - u0) / (u1 - u0)  (u0 < a < u1),  vmin (a >= u1)
    held: the applied cap is the minimum cap of the last `hold` seconds (keeps the speed down through the hairpin S).

Sim use: mzK_opp.drive_opp unchanged; the ego policy is wrapped (as mzK_slow.SlowWrap): when the cap lowers the command the policy's
own limiter state (P98.lim.v) is lowered too, so the command re-accelerates from the capped value as the node's limiter would.

    python mzK_steercap.py jobs OUT.json PLANTS LIMITS 'NAME=TS' ... [SC=tag,...]     solo ('none' scenario) jobs, label PLANT|NAME@L<limit>@<sc>
    python mzK_steercap.py run OUT.json WORKERS LAPS SEEDS JOBS.json
    python mzK_steercap.py table OUT_TXT RESULTS.json
    python mzK_steercap.py pick OUT_TXT RESULTS.json                                    PLANT_CHECK / REAL_PICK (rules in pick())

Plants: H.GATE names plus REAL_PLANTS below (fixed 2026-12-16 10:5x KST from the field bags, before any W015 result).
"""
import json, os, sys, time, traceback
from collections import deque

import numpy as np

DEFAULT = dict(u0=0.30, u1=0.42, vtop=3.0, vmin=1.8, hold=0.6)
VARIANTS = {'none': None,
            'sc18': dict(DEFAULT),
            'sc16': dict(DEFAULT, vmin=1.6),
            'sc20': dict(DEFAULT, vmin=2.0),
            'sc18h0': dict(DEFAULT, hold=0.0),
            'sc18w': dict(DEFAULT, u0=0.25, vtop=3.5),
            'sc18n': dict(DEFAULT, u0=0.36, u1=0.45),
            'sc20n': dict(DEFAULT, u0=0.36, u1=0.45, vmin=2.0)}
REAL_PLANT_PARAMS = {'R16a': dict(k=1.18, b=-0.011, Ku=0.151),     # pooled fit: survey 12/15 + K9 12/14 + 838 12/15 + B cap3 12/16
                     'R16b': dict(k=1.03, b=0.019, Ku=0.111)}      # today's B bags only (cap 3 + cap 5)


class SteerCap:
    def __init__(self, u0=DEFAULT['u0'], u1=DEFAULT['u1'], vtop=DEFAULT['vtop'], vmin=DEFAULT['vmin'], hold=DEFAULT['hold']):
        if not (0.0 <= u0 < u1 <= 0.48 and 0.0 < vmin <= vtop and hold >= 0.0):
            raise ValueError('bad SteerCap parameters')
        self.u0, self.u1, self.vtop, self.vmin, self.hold = float(u0), float(u1), float(vtop), float(vmin), float(hold)
        self.q = deque(); self.n_engage = 0; self.active = False

    def raw(self, steer):
        a = abs(float(steer))
        if not np.isfinite(a) or a >= self.u1:
            return self.vmin
        if a <= self.u0:
            return float('inf')
        return self.vtop + (self.vmin - self.vtop) * (a - self.u0) / (self.u1 - self.u0)

    def update(self, steer, t):
        c = self.raw(steer)
        while self.q and self.q[0][0] < t - self.hold:
            self.q.popleft()
        if np.isfinite(c):
            self.q.append((float(t), c))
        cap = min([c] + [x for _, x in self.q])
        on = np.isfinite(cap)
        if on and not self.active:
            self.n_engage += 1
        self.active = on
        return cap

    def reset(self):
        self.q.clear(); self.active = False


class CapWrap:
    def __init__(self, P, over):
        self.__dict__['P'] = P; self.__dict__['g'] = SteerCap(**(over or {})); self.__dict__['n_cap'] = 0; self.__dict__['k'] = 0

    def __getattr__(self, k):
        return getattr(self.__dict__['P'], k)

    def bind(self, core, ctx):
        self.P.bind(core, ctx)

    def __call__(self, obs, vin, raw, ctx):
        steer, sp = self.P(obs, vin, raw, ctx)
        cap = self.g.update(float(steer), self.k * .025); self.__dict__['k'] = self.k + 1
        if cap < sp:
            sp = cap; self.__dict__['n_cap'] = self.n_cap + 1
            lim = getattr(self.P, 'lim', None)
            if lim is not None and getattr(lim, 'v', None) is not None: lim.v = min(float(lim.v), cap)
        return steer, sp


def plant(pn):
    import mzK_opp as O
    if pn in REAL_PLANT_PARAMS:
        return dict(O.H.GATE['PF'], **REAL_PLANT_PARAMS[pn])
    return dict(O.H.GATE[pn])


def mkjobs(out, plants, limits, drivers, scs=('none',)):
    import mzK_opp as O
    J = []
    for dn, spec in drivers:
        for pn in plants:
            for lim in limits:
                for sc in scs:
                    p = O.S98.pol_combo('K9', 'TM' if pn == 'TM' else 'PF', spec); p['limit'] = float(lim)
                    J.append(dict(label='%s|%s@L%s@%s|none' % (pn, dn, lim, sc), plant=plant(pn), pol=p, opp=None, stop=None, sc=VARIANTS[sc]))
    json.dump(J, open(out, 'w'), indent=1); print(len(J), 'jobs', plants, limits, [d for d, _ in drivers], list(scs))


def job(a):
    label, pl, pol, seed, laps, sc = a
    try:
        import mzK_opp as O
        P = O.P98F(dict(pol, seed=seed)); W = CapWrap(P, sc) if sc is not None else P
        kw = dict(O.H.S.REAL); kw.update(pl); kw.setdefault('cap', max(6., float(pol.get('limit', 6.))))
        r, _ = O.drive_opp(seed, W, opp=None, stop=None, laps=laps, max_steps=int(laps * 2600 + 2000), **kw)
        r.update(label=label, plant=pl, pol={k: v for k, v in pol.items() if k != 'tp'}, **O.H.S.metrics(P.log))
        Lg = np.array(P.log)
        if len(Lg):
            r['v_p95'] = round(float(np.percentile(Lg[:, 5], 95)), 2)
        if sc is not None: r.update(sc=sc, n_sc=W.g.n_engage, t_sc=round(W.n_cap * .025, 1))
        return r
    except Exception: return dict(label=label, seed=seed, outcome='error', tb=traceback.format_exc())


def run(jobs, workers, laps, seeds):
    from multiprocessing import get_context
    J = [(j['label'], j['plant'], j['pol'], s, laps, j.get('sc')) for j in jobs for s in seeds]
    with get_context('fork').Pool(workers, maxtasksperchild=4) as pool: res = list(pool.imap_unordered(job, J))
    return res


def table(outf, resf):
    R = json.load(open(resf))['results']; D = {}
    for r in R: D.setdefault(r['label'], []).append(r)
    rows = []
    for l in sorted(D, key=lambda x: (x.split('|')[1], x.split('|')[0])):
        rr = D[l]; comp = [r for r in rr if r['outcome'] == 'complete']
        laps = [x for r in comp for x in r.get('lap_times_s', [])[1:]]
        wall = [r for r in rr if r['outcome'] == 'collision']; err = [r for r in rr if r['outcome'] == 'error']
        mc = [r.get('min_clearance_m') for r in rr if r.get('min_clearance_m') is not None]
        rows.append('%-34s %-6s done %d/%d wall %d err %d lap %s minclr %s cm t_sc %s ends %s' % (
            l.split('|')[1], l.split('|')[0], len(comp), len(rr), len(wall), len(err),
            '%.2f' % np.median(laps) if laps else '-', '%.1f' % (100 * min(mc)) if mc else '-',
            '%.1f' % sum(r.get('t_sc', 0.) for r in rr), [(r['outcome'], (r.get('cloc') or {}).get('s')) for r in rr if r['outcome'] != 'complete'][:3]))
    txt = '\n'.join(rows); open(outf, 'w').write(txt + '\n'); print(txt)


def pick(outf, resf, plants=('R16a', 'R16b'), minclr_cm=3.0):
    """Rules fixed 2026-12-16 10:4x KST before any W015 result.
    PLANT_CHECK: B@L3.0@none (field 12/16: front-corner contact twice a lap at cap 3) on each real plant -> 'consistent' when the run set
      has a collision or min clearance < minclr_cm, else 'too_good' (the real-plant sim is still optimistic; add margin to any pick).
    REAL_PICK: a (driver, limit, sc) qualifies when on EVERY plant in `plants` all runs complete, wall 0, error 0 and min clearance
      >= minclr_cm; ranked by the slower of the per-plant median laps (laps 2..). Printed separately for sc 'none' (no code change)
      and for steer-cap variants."""
    R = json.load(open(resf))['results']; D = {}
    for r in R:
        pn, dn, _ = r['label'].split('|'); D.setdefault(dn, {}).setdefault(pn, []).append(r)
    out = []
    for dn in ('B@L3.0@none', 'B@L5.0@none'):
        for pn in plants:
            rr = [r for r in D.get(dn, {}).get(pn, []) if r['outcome'] != 'error']
            if not rr: out.append('PLANT_CHECK %s %s missing' % (dn, pn)); continue
            col = sum(r['outcome'] == 'collision' for r in rr); mc = min(float(r.get('min_clearance_m') or 0.) for r in rr) * 100
            out.append('PLANT_CHECK %s %s %s collision %d/%d minclr %.1f cm' % (dn, pn, 'consistent' if (col or mc < minclr_cm) else 'too_good', col, len(rr), mc))
    cand = []
    for dn, per in D.items():
        ok = True; laps = []
        for pn in plants:
            rr = per.get(pn, [])
            if not rr or any(r['outcome'] != 'complete' for r in rr) or min(float(r.get('min_clearance_m') or 0.) for r in rr) * 100 < minclr_cm:
                ok = False; break
            lp = [x for r in rr for x in r.get('lap_times_s', [])[1:]]
            if not lp: ok = False; break
            laps.append(float(np.median(lp)))
        if ok: cand.append((max(laps), dn, laps))
    cand.sort()
    for grp, f in (('NOCODE', lambda d: d.endswith('@none')), ('SC', lambda d: not d.endswith('@none'))):
        c = [x for x in cand if f(x[1])]
        out.append('REAL_PICK_%s %s' % (grp, ' '.join('%s(%.2f; %s)' % (d, m, '/'.join('%.2f' % x for x in l)) for m, d, l in c[:3]) or 'none'))
    out.append('QUALIFIED %d of %d' % (len(cand), len(D)))
    txt = '\n'.join(out); open(outf, 'w').write(txt + '\n'); print(txt)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'jobs':
        out, plants, limits = sys.argv[2], sys.argv[3].split(','), [float(x) for x in sys.argv[4].split(',')]
        drv = [tuple(a.split('=', 1)) for a in sys.argv[5:] if '=' in a and not a.startswith('SC=')]
        scs = next((a[3:].split(',') for a in sys.argv[5:] if a.startswith('SC=')), ['none'])
        mkjobs(out, plants, limits, drv, scs)
    elif cmd == 'run':
        out, workers, laps, seeds, jf = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), [int(s) for s in sys.argv[5].split(',')], sys.argv[6]
        t0 = time.time(); res = run(json.load(open(jf)), workers, laps, seeds)
        json.dump(dict(results=res), open(out, 'w'), indent=1, default=str)
        print('done', len(res), 'runs', round(time.time() - t0, 1), 's', 'errors', sum(r['outcome'] == 'error' for r in res))
        for r in res:
            if r['outcome'] == 'error': print(r['label'], r['tb'][-600:])
    elif cmd == 'table':
        table(sys.argv[2], sys.argv[3])
    elif cmd == 'pick':
        pick(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
