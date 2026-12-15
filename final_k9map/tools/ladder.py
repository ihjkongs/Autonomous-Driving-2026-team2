"""W011 teacher-speed ladder decisions (laptop-written, lab-run; rules fixed before any W011 result). Plain json, no sim.

  python ladder.py teachers PICK.json JOBS_PF10.json OUTDIR
        per teacher variant (tag ...varKu<11|12>v<65|70|75|80>): pass = gate >= 14/16 complete, PF 10 laps 2/2, min clearance >= 3 cm
        (osc and the pick rule are recorded, not judged). Writes OUTDIR/T_<var>.json ({name, combo, tp} as mzK_tsweep teacher) for every
        variant and OUTDIR/ladder.json: levels by vmax ascending, each with its passed variants ordered by PF 10-lap lap
        (Ku 0.12 first when within 0.03 s). Prints TEACHER rows and LEVEL lines.
  python ladder.py tcheck T_GATE.json            exit 0 when driver T has wall <= 2 (of 36) and stalled 0 (mzK_opp gate on dev2), else 1
        (W010 05:41: the 6.0 teacher touched the wall once at s 16.8 (-2.54, 5.2) braking for a standing car; rule relaxed 2026-12-16 05:50 KST)
  python ladder.py devpick RANK_USED.json DEV2_GATE.json CANDS.txt
        candidates = rank_used S_r labels (D1 order) present in dev2; REF = current deploy default, PREV = previous ladder model
        (absent at the first level: PREV = REF). eligible: dev2 wall 0, stalled <= REF, done >= REF done, dev D1 lap < PREV dev D1 lap.
        pick = fastest dev D1 lap, then more done, then D1 order. Prints SPICK <label> <ts> or SPICK none.
  python ladder.py stage STATE.json LEVEL LABEL TS PT JUDGE.json G2.json
        level pass = single judge passed (G1 D1 5/5 clr>=4 audit, G2 D2>=21/24, TM6>=5/6) AND judge2 n == 40, done >= REF done, wall 0,
        false_stop 0 AND judge D1 lap < PREV judge D1 lap (PREV = REF at the first level). On pass STATE.prev becomes this model.
        Appends to STATE.history. Prints STAGE_PASS / STAGE_FAIL with the reasons.
  python ladder.py init STATE.json REF.json       STATE = {ref, prev: ref, history: []}
  python ladder.py final STATE.json               DEPLOY <last passed label> faster | DEPLOY <REF name> keep
"""
import json
import re
import sys
from pathlib import Path


def _var(tag):
    m = re.search(r'varKu(\d\d)v(\d\d)$', tag)
    return (m.group(0)[3:], int(m.group(1)) / 100., int(m.group(2)) / 10.) if m else (None, None, None)


def teachers(pickf, jobsf, outdir):
    P = json.load(open(pickf)); out = Path(outdir); out.mkdir(parents=True, exist_ok=True)
    J = {j['label']: j for j in json.load(open(jobsf))}
    rows = []
    for r in P['rows']:
        var, ku, vmax = _var(r['tag'])
        if var is None: continue
        g, p = r['gate'], r['pf10']
        ok = g['n'] == 16 and g['done'] >= 14 and p['n'] == 2 and p['done'] == 2 and r['clr_cm'] is not None and r['clr_cm'] >= 3.
        job = J.get('PF|' + r['tag'])
        if job is None: raise SystemExit('[STOP] PF job for %s not in %s' % (r['tag'], jobsf))
        tp = job['pol']['tp']
        if abs(float(tp['vmax']) - vmax) > 1e-6 or abs(float(tp['plan_plant']['Ku']) - ku) > 1e-6:
            raise SystemExit('[STOP] tag %s does not match tp vmax %s Ku %s' % (r['tag'], tp['vmax'], tp['plan_plant']['Ku']))
        tf = out / ('T_%s.json' % var)
        json.dump(dict(name='T_%s = %s (W011 ladder)' % (var, r['tag']), combo='K9', tp=tp), open(tf, 'w'), indent=1, ensure_ascii=False)
        rows.append(dict(var=var, tag=r['tag'], Ku=ku, vmax=vmax, passed=ok, gate='%d/%d' % (g['done'], g['n']), pf10='%d/%d' % (p['done'], p['n']),
                         clr_cm=r['clr_cm'], pf_lap=r['pf_lap'], pf_osc=r['pf_osc'], osc_limit=r.get('osc_limit'), fails=g.get('fails', []) + p.get('fails', []),
                         file=str(tf)))
    levels = []
    for v in sorted({r['vmax'] for r in rows}):
        L = sorted([r for r in rows if r['vmax'] == v and r['passed'] and r['pf_lap'] is not None], key=lambda r: r['pf_lap'])
        if len(L) > 1 and L[1]['Ku'] > L[0]['Ku'] and L[1]['pf_lap'] - L[0]['pf_lap'] <= .03: L[0], L[1] = L[1], L[0]
        levels.append(dict(vmax=v, teachers=[r['var'] for r in L]))
    json.dump(dict(rule='pass = gate >= 14/16, PF10 2/2, clearance >= 3 cm; level order = PF10 lap (Ku 0.12 first within 0.03 s)', rows=rows, levels=levels), open(out / 'ladder.json', 'w'), indent=1, ensure_ascii=False)
    for r in sorted(rows, key=lambda r: (r['vmax'], r['Ku'])): print('TEACHER', json.dumps({k: v for k, v in r.items() if k != 'file'}, ensure_ascii=False))
    for l in levels: print('LEVEL', l['vmax'], ' '.join(l['teachers']) or '-')


def tcheck(f):
    d = json.load(open(f))['drivers'].get('T')
    ok = d is not None and d['wall'] <= 2 and d['stalled'] == 0
    print('TCHECK', 'ok' if ok else 'fail', json.dumps({k: d.get(k) for k in ('n', 'done', 'contact', 'wall', 'stalled', 'fails')} if d else None, default=str))
    sys.exit(0 if ok else 1)


def devpick(rankf, gatef, candf):
    g = json.load(open(gatef))['drivers']; u = json.load(open(rankf))
    c = dict(l.strip().split('=', 1) for l in open(candf) if '=' in l)
    lap = {w['label']: w.get('d1_lap') for w in u['rows']}
    L = [l for l in u['d1_ranking'] if l.startswith('S_r') and l in g and l in c]
    ref = g.get('REF'); prev = 'PREV' if 'PREV' in g else 'REF'; pl = lap.get(prev) or 99.
    for l in L: print('CAND', l, 'd1_lap', lap.get(l), 'done', g[l]['done'], 'n', g[l]['n'], 'contact', g[l]['contact'], 'wall', g[l]['wall'], 'stalled', g[l]['stalled'])
    for l in ('REF', 'PREV'):
        if l in g: print(l, 'd1_lap', lap.get(l), 'done', g[l]['done'], 'n', g[l]['n'], 'contact', g[l]['contact'], 'wall', g[l]['wall'], 'stalled', g[l]['stalled'])

    def ok(l):
        x = g[l]; t = lap.get(l)
        return ref is not None and t is not None and x['wall'] == 0 and x['stalled'] <= ref['stalled'] and x['done'] >= ref['done'] and t < pl
    E = sorted([l for l in L if ok(l)], key=lambda l: (lap[l], -g[l]['done'], L.index(l)))
    print('SPICK', (E[0] + ' ' + c[E[0]]) if E else 'none')


def init(statef, reff):
    ref = json.load(open(reff))
    st = dict(ref=ref, prev=dict(label=ref['name'], ts=ref['ts'], pt=ref['pt'], d1_lap=ref['d1_lap'], level=None), history=[])
    json.dump(st, open(statef, 'w'), indent=1, ensure_ascii=False); print('STATE', json.dumps(st['prev'], ensure_ascii=False))


def stage(statef, level, label, ts, pt, judgef, g2f):
    st = json.load(open(statef)); ref = st['ref']; prev = st['prev']
    j = {r['label']: r for r in json.load(open(judgef))['rows']}.get(label, {}) if Path(judgef).is_file() else {}
    g = json.load(open(g2f))['drivers'].get(label, {}) if Path(g2f).is_file() else {}
    why = []
    if not j.get('passed'): why.append('judge %s d1 %s d1_clr %s d2 %s tm6 %s' % (j.get('passed'), j.get('d1'), j.get('d1_clr'), j.get('d2'), j.get('tm6')))
    if g.get('n') != 40: why.append('judge2 n %s' % g.get('n'))
    if g.get('done', -1) < ref['done']: why.append('judge2 done %s < REF %s' % (g.get('done'), ref['done']))
    if g.get('wall', 1) != 0: why.append('judge2 wall %s' % g.get('wall'))
    if g.get('false_stop', 1) != 0: why.append('judge2 false_stop %s' % g.get('false_stop'))
    if j.get('d1_lap') is None or not j['d1_lap'] < prev['d1_lap']: why.append('d1_lap %s not < PREV %s %s' % (j.get('d1_lap'), prev['label'], prev['d1_lap']))
    rec = dict(level=level, label=label, ts=ts, pt=pt, passed=not why, why=why, d1_lap=j.get('d1_lap'), d1_clr=j.get('d1_clr'), d2=j.get('d2'), tm6=j.get('tm6'),
               hp_rms=j.get('hp_rms'), judge2=dict((k, g.get(k)) for k in ('n', 'done', 'contact', 'wall', 'stalled', 'false_stop', 'lap_none', 'passed')),
               prev=prev['label'])
    st['history'].append(rec)
    if not why: st['prev'] = dict(label=label, ts=ts, pt=pt, d1_lap=j['d1_lap'], level=level)
    json.dump(st, open(statef, 'w'), indent=1, ensure_ascii=False)
    print('STAGE_PASS' if not why else 'STAGE_FAIL', level, label, json.dumps(rec, ensure_ascii=False, default=str))


def final(statef):
    st = json.load(open(statef)); p = st['prev']
    for h in st['history']: print('LEVEL', h['level'], h['label'], 'passed' if h['passed'] else 'failed', h['d1_lap'], h['judge2'], '; '.join(h['why']))
    print('DEPLOY %s faster' % p['label'] if p['level'] is not None else 'DEPLOY %s keep' % st['ref']['name'])


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['teachers'] and len(a) == 4: teachers(*a[1:])
    elif a[:1] == ['tcheck'] and len(a) == 2: tcheck(a[1])
    elif a[:1] == ['devpick'] and len(a) == 4: devpick(*a[1:])
    elif a[:1] == ['init'] and len(a) == 3: init(*a[1:])
    elif a[:1] == ['stage'] and len(a) == 8: stage(*a[1:])
    elif a[:1] == ['final'] and len(a) == 2: final(a[1])
    else: raise SystemExit(__doc__)
