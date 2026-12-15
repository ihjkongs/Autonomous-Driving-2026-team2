"""mzK teacher tools (final_k9map). Job generator = copy of .local/hj/disposable/261207/99d/mk_tsweep.py (99d; hj_sim99da /
hj_tsim99da), plus an X9 baseline job and the fixed teacher selection rule of W004. Run hj_tsim99da.py on the jobs.

  python mzK_tsweep.py jobs OUT.json COMBO PLANTS BASE_TEACHER.json 'GRID json' [X9=path.ts]
        GRID: {"path": {"tag": "/abs/line.npz", ...}, "fdec0": [...], "facc": [...], ...}; PLANTS comma list or 'all' (8 gate plants)
        tp = hj_tsim99da.tp_combo(base tp with path, COMBO, fdec0) then the other grid keys override (as 99d)
        "plan": ["ep", "PF", "PF_Ku0.12"] (W004b) sets tp plan_plant: 'ep' = 'episode' (Teacher97 default: the speed plan uses
        the episode plant's steering limit); a gate plant name = that plant's fixed k/b/Ku for every episode (one speed plan for
        all plants; the steering inverse stays per episode); '_Ku0.12' / '_k1.25' / '_b-0.03' override single values
        (Ku above the plant's = planned steering margin that grows with speed, straights keep vmax)
        "var": {"name": {"gamma": 0.9, "plan": "ep"}, ...} (W004b): named override sets instead of a full product
  python mzK_tsweep.py pick OUT.json SCREEN.json [GATE.json PF10.json X9PF10.json]
        screen only (one file): rank = completions desc, then min clearance >= 3 cm, then PF lap; prints the ranking
        full (3 files after the screen): pass = 8 plants x 2 seeds x 3 laps all complete AND PF 10 laps x 2 seeds complete
        AND min harness clearance >= 3 cm (all those runs) AND PF osc_rms (10 laps) <= 1.5 x X9 PF osc_rms (same seeds);
        choice = fastest PF 10-lap lap among passers; if none passes: most completions, then clearance >= 3 cm, then PF lap
        (flagged 'teacher_rule_not_met': the teacher is only a label source; the student gate decides)
  python mzK_tsweep.py filter IN_JOBS.json OUT_JOBS.json RANKING.json N     keep the jobs of the top N screen tags (+ X9 jobs)
  python mzK_tsweep.py teacher OUT_TEACHER.json JOBS.json PICK.json          write {name, combo, tp} of the chosen tag (PF job's tp)
"""
import itertools
import json
import sys
from pathlib import Path


def _plan_plant(tag, H):
    if tag == 'ep': return 'episode'
    name, *mods = tag.split('_')
    if name not in H.GATE: raise SystemExit('[STOP] unknown plan %r (ep or a gate plant name)' % tag)
    pk = {k: float(H.GATE[name][k]) for k in ('k', 'b', 'Ku')}
    for m in mods:
        k = 'Ku' if m.startswith('Ku') else m[:1]
        if k not in pk: raise SystemExit('[STOP] unknown plan override %r in %r' % (m, tag))
        pk[k] = float(m[len(k):])
    return pk


def jobs(out, combo, plants, base, grid, x9=None):
    import hj_sim99da as S98
    import hj_tsim99da as T98
    import hj_sim94a as H
    if plants == ['all']: plants = list(H.GATE)
    tp0 = json.load(open(base))['tp']
    paths = grid.pop('path'); keys = list(grid)
    J = []
    for tag, path in paths.items():
        assert Path(path).is_file(), path
        for vals in itertools.product(*[grid[k] for k in keys]):
            ov = dict(zip(keys, vals))
            if 'var' in ov: ov.update(grid['var'][ov['var']]); ov.pop('var')
            fd0 = ov.pop('fdec0', None)
            if 'plan' in ov: ov['plan_plant'] = _plan_plant(ov.pop('plan'), H)
            tp = T98.tp_combo(dict(tp0, path=str(path)), combo, fdec0=fd0); tp.update(ov)
            lab = tag + '_' + '_'.join(f'{k}{v}' for k, v in zip(keys, vals))
            for pn in plants:
                p = S98.pol_combo(combo, pn, None); p.pop('model'); p.update(driver='teacher', tp=tp)
                J.append(dict(label=f'{pn}|{lab}', plant=H.GATE[pn], pol=p))
    if x9:
        for pn in plants:
            J.append(dict(label=f'{pn}|X9', plant=H.GATE[pn], pol=S98.pol_combo(combo, pn, str(x9))))
    json.dump(J, open(out, 'w'), indent=1); print(len(J), 'jobs', 'combo', combo, 'plants', plants)


def _rows(f):
    return {r['label']: r for r in json.load(open(f))['summary']}


def _res(f):
    return json.load(open(f))['results']


def _teachers(res):
    T = {}
    for r in res:
        if r.get('outcome') == 'error': raise SystemExit('[STOP] error run in results: %s' % r.get('tb', '')[-300:])
        pn, tag = r['label'].split('|', 1)
        if tag == 'X9': continue
        T.setdefault(tag, []).append(r)
    return T


def _stat(rr):
    comp = [r for r in rr if r['outcome'] == 'complete']
    clr = min(r.get('min_clearance_m', 0.) for r in rr)
    pf = [x for r in rr if r['label'].startswith('PF|') and r['outcome'] == 'complete' for x in r['lap_times_s'][1:]]
    pfo = [r.get('osc_rms') for r in rr if r['label'].startswith('PF|') and r.get('osc_rms') is not None]
    return dict(n=len(rr), done=len(comp), clr_cm=round(100 * clr, 2), pf_lap=round(sorted(pf)[len(pf) // 2], 3) if pf else None,
                pf_osc=round(max(pfo), 5) if pfo else None,
                fails=[(r['label'].split('|')[0], r['seed'], r.get('end_s')) for r in rr if r['outcome'] != 'complete'])


def pick(out, files):
    if len(files) == 1:
        T = _teachers(_res(files[0])); rows = []
        for tag, rr in T.items(): rows.append(dict(tag=tag, **_stat(rr)))
        rows.sort(key=lambda r: (-r['done'], not (r['clr_cm'] >= 3.), r['pf_lap'] if r['pf_lap'] is not None else 1e9))
        json.dump(dict(stage='screen', ranking=rows), open(out, 'w'), indent=1)
        for r in rows: print(json.dumps(r, ensure_ascii=False))
        return
    gate, pf10, x9 = files
    TG = _teachers(_res(gate)); TP = _teachers(_res(pf10))
    xo = [r.get('osc_rms') for r in _res(x9) if r['label'].endswith('|X9') and r.get('osc_rms') is not None]
    if not xo: raise SystemExit('[STOP] no X9 PF osc_rms in %s' % x9)
    xlim = 1.5 * max(xo)
    rows = []
    for tag in TG:
        g = _stat(TG[tag]); p = _stat(TP.get(tag, []))
        ok = (g['done'] == g['n'] == 16 and p['done'] == p['n'] == 2 and min(g['clr_cm'], p['clr_cm']) >= 3. and p['pf_osc'] is not None
              and p['pf_osc'] <= xlim)
        rows.append(dict(tag=tag, passed=ok, gate=g, pf10=p, done_all=g['done'] + p['done'], clr_cm=min(g['clr_cm'], p['clr_cm']),
                         pf_lap=p['pf_lap'], pf_osc=p['pf_osc'], osc_limit=round(xlim, 5)))
    P = sorted([r for r in rows if r['passed']], key=lambda r: r['pf_lap'] if r['pf_lap'] is not None else 1e9)
    if P: choice = dict(tag=P[0]['tag'], rule='passed: fastest PF 10-lap lap')
    else:
        R = sorted(rows, key=lambda r: (-r['done_all'], not (r['clr_cm'] >= 3.), r['pf_lap'] if r['pf_lap'] is not None else 1e9))
        choice = dict(tag=R[0]['tag'], rule='teacher_rule_not_met: most completions, clearance >= 3 cm, PF lap')
    json.dump(dict(stage='full', x9_pf_osc=max(xo), osc_limit=round(xlim, 5), rows=rows, choice=choice), open(out, 'w'), indent=1)
    for r in rows: print(json.dumps(r, ensure_ascii=False))
    print('CHOICE', json.dumps(choice, ensure_ascii=False))


def filt(inp, out, ranking, n):
    top = [r['tag'] for r in json.load(open(ranking))['ranking'][:n]]
    J = [j for j in json.load(open(inp)) if j['label'].split('|', 1)[1] in top or j['label'].endswith('|X9')]
    json.dump(J, open(out, 'w'), indent=1); print(len(J), 'jobs, tags', top)


def teacher(out, jobsf, pickf):
    ch = json.load(open(pickf))['choice']
    J = [j for j in json.load(open(jobsf)) if j['label'] == 'PF|' + ch['tag']]
    if len(J) != 1: raise SystemExit('[STOP] PF job for %s not found once (%d)' % (ch['tag'], len(J)))
    tp = J[0]['pol']['tp']; assert Path(tp['path']).is_file(), tp['path']
    json.dump(dict(name='T_out = ' + ch['tag'] + ' (' + ch['rule'] + ')', combo='K9', tp=tp), open(out, 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(dict(out=out, tag=ch['tag'], rule=ch['rule'], tp=tp), ensure_ascii=False))


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'jobs':
        x9 = None
        extra = [a for a in sys.argv[7:] if a.startswith('X9=')]
        if extra: x9 = extra[0][3:]; assert Path(x9).is_file(), x9
        jobs(sys.argv[2], sys.argv[3], sys.argv[4].split(','), sys.argv[5], json.loads(sys.argv[6]), x9)
    elif len(sys.argv) > 3 and sys.argv[1] == 'pick':
        pick(sys.argv[2], sys.argv[3:])
    elif len(sys.argv) == 6 and sys.argv[1] == 'filter':
        filt(sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]))
    elif len(sys.argv) == 5 and sys.argv[1] == 'teacher':
        teacher(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        raise SystemExit(__doc__)
