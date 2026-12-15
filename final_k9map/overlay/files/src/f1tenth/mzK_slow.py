"""2-car runs with the approach slow-down (mzK_approach.ApproachSlow) in front of the close-range stop (final_k9map orders/W014,
2026-12-16). mzK_opp.drive_opp is used unchanged: the ego policy is wrapped so that its speed output is capped by the rule on the
newest ego scan (obs[-1080:], the same frame CloseStop reads), with the policy steering for the path arc and the ego speed for the
distance check. When the cap lowers the command, the policy's own limiter state (P98.lim.v) is lowered too, so the command
re-accelerates from the capped value as the node's speed limiter would (node: cap before the speed limiter, like left_assist).

    python mzK_slow.py run OUT.json WORKERS LAPS SEEDS JOBS.json      jobs as mzK_opp plus optional 'slow': {ApproachSlow overrides}
    python mzK_slow.py table OUT_TXT RESULTS.json [REF_RESULTS.json]   per label: done/contact/wall/stall, false stop & false slow in 'none',
                                                                        lap_none, contacts by approach speed, slow engagements per scenario
Results add per run: n_slow (engagements), t_slow (s with the cap below the policy speed), slow_ev (first engagements).
"""
import json, math, os, sys, time, traceback
from pathlib import Path

import numpy as np

import mzK_opp as O
import mzK_approach as AP


class SlowWrap:
    def __init__(self, P, over):
        self.__dict__['P'] = P; self.__dict__['g'] = AP.ApproachSlow(**(over or {})); self.__dict__['n_cap'] = 0; self.__dict__['k'] = 0

    def __getattr__(self, k):
        return getattr(self.__dict__['P'], k)

    def bind(self, core, ctx):
        self.P.bind(core, ctx)

    def __call__(self, obs, vin, raw, ctx):
        steer, sp = self.P(obs, vin, raw, ctx)
        cap = self.g.update(np.asarray(obs, np.float64)[-1080:], vin, float(steer), self.k * .025); self.__dict__['k'] = self.k + 1
        if cap < sp:
            sp = cap; self.__dict__['n_cap'] = self.n_cap + 1
            lim = getattr(self.P, 'lim', None)
            if lim is not None and getattr(lim, 'v', None) is not None: lim.v = min(float(lim.v), cap)
        return steer, sp


def job(a):
    label, plant, pol, opp, stop, seed, laps, slow = a
    try:
        P = O.P98F(dict(pol, seed=seed)); W = SlowWrap(P, slow) if slow is not None else P
        kw = dict(O.H.S.REAL); kw.update(plant); kw.setdefault('cap', max(6., float(pol.get('limit', 6.))))
        r, _ = O.drive_opp(seed, W, opp=(dict(opp) if opp else None), stop=stop, laps=laps, max_steps=int(laps * 2600 + 2000), **kw)
        r.update(label=label, plant=plant, pol={k: v for k, v in pol.items() if k != 'tp'}, **O.H.S.metrics(P.log))
        if slow is not None: r.update(slow=slow, n_slow=W.g.n_engage, t_slow=round(W.n_cap * .025, 1), slow_ev=W.g.close()[:6])
        return r
    except Exception: return dict(label=label, seed=seed, outcome='error', tb=traceback.format_exc())


def run(jobs, workers, laps, seeds):
    from multiprocessing import get_context
    J = [(j['label'], j.get('plant', {}), j.get('pol', {}), j.get('opp'), j.get('stop', 'priv'), s, laps, j.get('slow')) for j in jobs for s in seeds]
    with get_context('fork').Pool(workers, maxtasksperchild=4) as pool: res = list(pool.imap_unordered(job, J))
    Sm = O.summarize(res); order = [j['label'] for j in jobs]; Sm.sort(key=lambda r: order.index(r['label']))
    for row in Sm:
        rr = [r for r in res if r['label'] == row['label']]
        row.update(n_slow=sum(r.get('n_slow', 0) for r in rr), t_slow=round(sum(r.get('t_slow', 0.) for r in rr), 1))
    return res, Sm


def _drv(label):
    p = label.split('|'); return p[1], p[2]


def table(outf, resf, reff=None):
    R = json.load(open(resf))['results']
    if reff: R = R + [r for r in json.load(open(reff))['results'] if _drv(r['label'])[0] not in {_drv(x['label'])[0] for x in R}]
    D = {}
    for r in R:
        dn, sn = _drv(r['label']); d = D.setdefault(dn, dict(n=0, done=0, contact=0, contact_stop=0, wall=0, stall=0, error=0, false_stop=0,
                                                            false_slow=0, lap_none=[], n_slow=0, t_slow=0., cv=[], scen={}))
        d['n'] += 1; o = r['outcome']; d['done'] += o == 'complete'; d['wall'] += o == 'collision'; d['stall'] += o in ('stalled', 'timeout')
        d['error'] += o == 'error'; c = o == 'collision_car'; d['contact'] += c
        opp = r.get('opp') or {}; standing = opp.get('kind') in ('stop', 'wait', 'stopgo')
        if c:
            d['contact_stop'] += standing; d['cv'].append(float((r.get('cloc') or {}).get('v', 0.)))
        d['n_slow'] += int(r.get('n_slow', 0)); d['t_slow'] += float(r.get('t_slow', 0.))
        if sn == 'none':
            d['false_stop'] += int(r.get('n_stop', 0)); d['false_slow'] += int(r.get('n_slow', 0))
            if o == 'complete': d['lap_none'] += r['lap_times_s'][1:]
        s = d['scen'].setdefault(sn, [0, 0, 0, 0]); s[0] += 1; s[1] += o == 'complete'; s[2] += c; s[3] += int(r.get('n_slow', 0))
    ref = None
    L = ['label | done/n | contact (standing) | v>2.0 / v<=2.0 at contact | wall | stall | error | false_stop(none) | false_slow(none) | lap_none | n_slow | t_slow s']
    for dn in sorted(D):
        d = D[dn]; ln = round(float(np.median(d['lap_none'])), 2) if d['lap_none'] else None
        if dn.endswith('@g05') and ref is None: ref = ln
        L.append('%s | %d/%d | %d (%d) | %d / %d | %d | %d | %d | %d | %d | %s | %d | %.1f' % (dn, d['done'], d['n'], d['contact'], d['contact_stop'],
                 sum(v > 2. for v in d['cv']), sum(v <= 2. for v in d['cv']), d['wall'], d['stall'], d['error'], d['false_stop'], d['false_slow'], ln, d['n_slow'], d['t_slow']))
    # rule fixed before W014 results: among NAME@a* labels, false_stop 0, false_slow 0, error 0, lap_none <= 1.01 x NAME@g05, wall <= NAME@g05,
    # then fewest standing-car contacts, then fewest contacts, then shortest lap_none
    def ln(d): return float(np.median(d['lap_none'])) if d['lap_none'] else None
    for base in sorted({dn.split('@')[0] for dn in D}):
        g05 = D.get(base + '@g05'); ok = []
        for dn in sorted(D):
            d = D[dn]
            if not dn.startswith(base + '@a') or g05 is None: continue
            why = []
            if d['false_stop'] or d['false_slow']: why.append('false stop/slow %d/%d' % (d['false_stop'], d['false_slow']))
            if d['error']: why.append('error %d' % d['error'])
            if ln(d) is None or ln(g05) is None or ln(d) > 1.01 * ln(g05): why.append('lap_none %s vs g05 %s' % (ln(d), ln(g05)))
            if d['wall'] > g05['wall']: why.append('wall %d > g05 %d' % (d['wall'], g05['wall']))
            L.append('CHECK %s %s' % (dn, 'ok' if not why else '; '.join(why)))
            if not why: ok.append((d['contact_stop'], d['contact'], ln(d), dn))
        b = min(ok) if ok else None
        L.append('SLOW_BEST %s %s' % (base, 'none' if b is None else '%s standing %d contact %d (g05 standing %d contact %d)' % (
            b[3], b[0], b[1], g05['contact_stop'], g05['contact'])))
    sc = sorted({s for d in D.values() for s in d['scen']})
    L.append(''); L.append('scenario x label: done/n contact n_slow'); L.append('scen | ' + ' | '.join(sorted(D)))
    for s in sc: L.append(s + ' | ' + ' | '.join('%d/%d %d %d' % tuple(D[dn]['scen'].get(s, [0, 0, 0, 0])[i] for i in (1, 0, 2, 3)) for dn in sorted(D)))
    L.append('')
    for r in sorted(R, key=lambda r: (r['label'], r['seed'])):
        if r['outcome'] not in ('complete',):
            cl = r.get('cloc') or {}
            L.append('FAIL %s %s %s s %s v %s gap %s n_slow %s' % (r['label'], r['seed'], r['outcome'], cl.get('s'), cl.get('v'), cl.get('gap'), r.get('n_slow')))
    Path(outf).write_text('\n'.join(L) + '\n'); print('\n'.join(L[:len(D) + 1]))


if __name__ == '__main__':
    if not os.environ.get('MZK_MAP'): raise SystemExit('[STOP] MZK_MAP not set')
    if len(sys.argv) == 7 and sys.argv[1] == 'run':
        out, workers, laps = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); seeds = [int(x) for x in sys.argv[5].split(',')]
        assert workers <= 4, 'workers <= 4'
        jobs = json.loads(Path(sys.argv[6]).read_text()); t0 = time.time()
        res, Sm = run(jobs, workers, laps, seeds)
        for r in res:
            if r['outcome'] == 'error': print(r['tb'])
        Path(out).write_text(json.dumps(dict(summary=Sm, results=res, wall=time.time() - t0), indent=1, default=str))
        for r in Sm: print(json.dumps(r, ensure_ascii=False, default=str))
        print('wall', round(time.time() - t0))
    elif len(sys.argv) in (4, 5) and sys.argv[1] == 'table':
        table(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) == 5 else None)
    else: raise SystemExit(__doc__)
