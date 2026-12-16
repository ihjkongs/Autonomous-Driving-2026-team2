"""W017 (final_k9map, 2026-12-16, sim only; nothing here is used by the node): corrected map -> field reproduction check -> new teacher line ->
DAgger from R16 -> pick. Why: on the same poses the 12/15 map makes R16 command 0.4-0.5 m/s less than the recorded LiDAR does (0.6-0.9 less at the
crash corner s 12-18); on the corrected map FinalIsland_20261216_out the difference is < 0.1 m/s on bags not used to build it
(review/field_20261216/MAP_GAP.md). The measured curvature response of R16 matches Ku 0.148 (C1/C2) at all speeds.

CLI (cwd src/f1tenth, env MZK_MAP=FinalIsland_20261216_out):
  python mzK_w017.py jobs_field OUT.json R16=TS B=TS            R16 limits 3/5/8, B limits 2/3/5 on C1-C4
  python mzK_w017.py run OUT_RES.json WORKERS LAPS SEEDS JOBS   mzK_calib.job + speeds in the hairpin and at the crash corner
  python mzK_w017.py plants OUT.json RES.json                   PLANTS for teacher and DAgger (rule in plants())
  python mzK_w017.py line OUT.npz BASE_LINE.npz                 raceline on the corrected map for the measured plant (hj_tline98a steps)
  python mzK_w017.py teachers OUTDIR BASE_TEACHER.json NEW_LINE.npz PLANTS.json
  python mzK_w017.py tpick OUT.txt RES.json PLANTS.json
  python mzK_w017.py plant_dr PLANTS.json
  python mzK_w017.py pick OUT.txt RES.json FIELD_RES.json
  python mzK_w017.py table OUT.txt RES.json
Rules were fixed before any W017 result.
"""
import json, math, os, sys, time

import numpy as np

import mzK_calib as C

NEW_MAP = 'FinalIsland_20261216_out'
ALL = ('C1', 'C2', 'C3', 'C4')
FIELD = {'R16': (3.0, 5.0, 8.0), 'B': (2.0, 3.0, 5.0)}
FIELD_REAL = {'R16@L3.0': '4 laps, 0 contacts, 11.9 cm, 16.3 s', 'R16@L5.0': '5.5 laps, 0 contacts, 5.0 cm (6.0 without close-stop), 12.0 s',
              'R16@L8.0': '7.5 laps, crash at s 15.7 (1.5-12.7 cm on the earlier passes), 11.5 s', 'B@L2.0': '5 laps, 0 contacts, 13.8 cm, 23 s',
              'B@L3.0': '5 laps, 13 hairpin scrapes', 'B@L5.0': 'crash, first at s 10-16'}
TV = [(p, v, d) for p in ('old', 'new') for v in (6.0, 7.0) for d in (0.0, 0.03)]
TEACH_CLR, PICK_CLR = 8.0, 8.0
HP = {'h1': (32., 35.8), 'h2': (35.8, 39.2), 'h3': (39.2, 43.), 'c10': (8., 11.5), 'c15': (13., 17.5)}


def _arc():
    import hj_eval_qual86 as E
    m = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'installation', 'maps', E.MAP, E.MAP + '_centerline.csv')
    p = np.loadtxt(m, delimiter=',')[:, :2]; d = np.hypot(*np.diff(np.r_[p, p[:1]], axis=0).T); return p, np.r_[0, np.cumsum(d)[:-1]]


def job(a):
    """mzK_calib.job with the policy log kept: median over laps 2.. of the lowest ground speed per window, hairpin time s 31-45, top speed."""
    import mzK_opp as O
    keep = {}; F0 = O.P98F
    class K(F0):
        def __init__(s, *x, **k): super().__init__(*x, **k); keep['p'] = s
    O.P98F = K
    try: r = C.job(a)
    finally: O.P98F = F0
    try: _vwin(r, keep)
    except Exception as e: r['vwin_error'] = repr(e)
    return r


def _vwin(r, keep):
    L = np.array(keep['p'].log) if 'p' in keep and len(keep['p'].log) else None
    if L is not None and len(L) > 400:
        p, S = _arc(); s = S[np.argmin(np.linalg.norm(p[None] - L[:, None, 1:3], axis=2), 1)]; t = L[:, 0] - L[0, 0]; o = {}
        for n, (lo, hi) in dict(HP, hair=(31., 45.)).items():
            ix = np.flatnonzero((s > lo) & (s < hi) & (t > 8.)); g = [q for q in np.split(ix, np.flatnonzero(np.diff(ix) > 20) + 1) if len(q) > 5]
            if g: o[n] = round(float(np.median([L[q, 5].min() for q in g])), 2) if n != 'hair' else round(float(np.median([t[q[-1]] - t[q[0]] for q in g])), 2)
        r['vwin'] = o


def run(out, workers, laps, seeds, jf):
    from multiprocessing import get_context
    t0 = time.time(); J = [(j['label'], j['plant'], j.get('loss'), j['pol'], s, laps, j.get('sc')) for j in json.load(open(jf)) for s in seeds]
    with get_context('fork').Pool(workers, maxtasksperchild=4) as pool: R = list(pool.imap_unordered(job, J))
    json.dump(dict(results=R), open(out, 'w'), indent=1, default=str); print('done', len(R), 'runs', round(time.time() - t0, 1), 's', 'errors', sum(r['outcome'] == 'error' for r in R))
    for r in [r for r in R if r['outcome'] == 'error'][:3]: print(r['label'], r['tb'][-600:])


def jobs_field(out, drivers):
    J = []
    for dn, spec in drivers:
        for pn in ALL:
            q, loss = C.plant(pn)
            for lim in FIELD[dn]: J.append(dict(label=C._labels(pn, dn, lim, 'none'), plant=q, loss=loss, pol=C.pol_field(spec, lim), sc=None))
    json.dump(J, open(out, 'w'), indent=1); print(len(J), 'jobs', [j['label'] for j in J][:4], '...')


def _row(rr):
    ok = [r for r in rr if r['outcome'] == 'complete']; lp = [x for r in ok for x in r.get('lap_times_s', [])[1:]]; w = [r.get('vwin') or {} for r in rr]
    med = lambda k: np.median([x[k] for x in w if k in x]) if any(k in x for x in w) else float('nan')
    end = [(round(float((r.get('cloc') or {}).get('s') or -1), 1), r.get('laps_done')) for r in rr if r['outcome'] != 'complete']
    at = [round(float(r['min_clearance_at'][2]), 1) for r in rr if r.get('min_clearance_at')]
    return dict(n=len(rr), ok=len(ok), lap=float(np.median(lp)) if lp else None, clr=C._mc(rr) if rr else 0., end=end, at=at, v=' '.join('%s %.2f' % (k, med(k)) for k in list(HP) + ['hair']))


def table(outf, resf):
    D = C._by(json.load(open(resf))['results']); o = []
    for dn in sorted({d for p in D for d in D[p]}):
        for pn in sorted(D):
            rr = D[pn].get(dn)
            if rr: q = _row(rr); o.append('%-26s %s done %d/%d lap %s minclr %5.1f cm at s %s ends(s,laps) %s | vmin %s' % (dn, pn, q['ok'], q['n'], '%.2f' % q['lap'] if q['lap'] else '-', q['clr'], q['at'], q['end'], q['v']))
    o += ['FIELD %s: %s' % x for x in FIELD_REAL.items()] if any(d.startswith('B@') for p in D for d in D[p]) else []
    open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))


def plants(outf, resf):
    """Plants used for teacher check and DAgger. C1/C2 (Ku 0.148, measured) are used when they reproduce the two clean field runs on the corrected
    map (B limit 2 and R16 limit 5: every run completes). Otherwise the members of C3/C4 that do. None: STOP. REPRO lines say whether the crash of
    R16 limit 8 near s 13-18 is reproduced (a run ends there or min clearance < 5 cm there); this is reported, it does not change the choice."""
    D = C._by(json.load(open(resf))['results']); ok = {}
    for pn in ALL:
        g = lambda d: D.get(pn, {}).get(d, []); f = lambda d: bool(g(d)) and all(r['outcome'] == 'complete' for r in g(d)); ok[pn] = f('B@L2.0@none') and f('R16@L5.0@none')
        r8 = g('R16@L8.0@none'); hit = [r for r in r8 if (r['outcome'] == 'collision' and 12.5 < float((r.get('cloc') or {}).get('s') or -1) < 18.5) or (r.get('min_clearance_at') and 12.5 < float(r['min_clearance_at'][2]) < 18.5 and float(r['min_clearance_m']) < .05)]
        print('REPRO %s clean field runs %s, R16@8 tight/crash at s 13-18 in %d/%d' % (pn, ok[pn], len(hit), len(r8)))
    ch = [p for p in ('C1', 'C2') if ok[p]] or [p for p in ('C3', 'C4') if ok[p]]; json.dump(dict(tag='W017', plants=ch), open(outf, 'w')); print('PLANTS', ' '.join(ch) or 'none')


def line(outp, basep):
    """hj_tline98a on the corrected map, vehicle = measured plant (k 1.18, b -0.011, Ku 0.148), vmax 7, acc 3, dec 4 (combo K3 as W004), margin
    10 cm or 5 cm + 3 cm per m/s: lap-time step (lam 0.02), then the straight-smoothing step (vfrac 0.7)."""
    if os.environ.get('MZK_MAP') != NEW_MAP: raise SystemExit('[STOP] MZK_MAP must be ' + NEW_MAP)
    os.environ['HJ98_COMBO'] = 'K3'; os.environ['HJ98_VMARGIN'] = '0.05,0.03,' + basep
    import hj_tline98a as T
    T.VEH = lambda: T.B.Veh(k=C.BASE['k'], b=C.BASE['b'], Ku=.148, vmax=7., acc=3., dec=4., sv=2.65)
    tmp = outp.replace('.npz', '_lam02.npz'); T.main(basep, .10, .02, tmp); T.straighten(tmp, .10, outp, .7)
    z, b = np.load(outp), np.load(basep); p, S = _arc()
    for n, q in (('base line', b), ('new line', z)):
        s = S[np.argmin(np.linalg.norm(p[None] - q['P'][:, None], axis=2), 1)]; k = np.abs(q['kap'])
        print('LINE %-9s tightest radius m: %s' % (n, '  '.join('%s %.2f' % (w, 1 / max(float(k[(s > lo) & (s < hi)].max()), 1e-6)) for w, (lo, hi) in HP.items())))


def teachers(outdir, base_json, newline, plants_json):
    """8 teachers: W016's base tp with path old/new line x vmax 6/7 x plan Ku +0/+0.03 over the most conservative chosen plant."""
    q = min((C.PLANTS[p] for p in json.load(open(plants_json))['plants']), key=C._kmax); base = json.load(open(base_json)); os.makedirs(outdir, exist_ok=True); o = []
    for i, (pa, v, d) in enumerate(TV):
        tp = dict(base['tp'], path=base['tp']['path'] if pa == 'old' else os.path.abspath(newline), vmax=v, plan_plant=dict(k=q['k'], b=q['b'], Ku=round(q['Ku'] + d, 4)))
        f = os.path.join(outdir, 'T%d.json' % i); json.dump(dict(name='T%d %s line, vmax %g, plan Ku %.3f (W017)' % (i, pa, v, q['Ku'] + d), combo='K9', tp=tp), open(f, 'w'), indent=1); o.append('T%d=teacher:%s' % (i, f)); print('TEACHER T%d %s vmax %g Ku %.3f' % (i, pa, v, q['Ku'] + d), file=sys.stderr)
    print(' '.join(o))


def _q(D, pl, dn, clr):
    R = [_row(D.get(p, {}).get(dn, [])) for p in pl]
    return None if any(not r['n'] or r['ok'] < r['n'] or r['lap'] is None or r['clr'] < clr for r in R) else (max(r['lap'] for r in R), min(r['clr'] for r in R))


def tpick(outf, resf, plants_json):
    """TCHOICE = fastest teacher (slower plant's median lap) with every run complete and min clearance >= 8 cm on every chosen plant; none -> none."""
    pl = json.load(open(plants_json))['plants']; D = C._by(json.load(open(resf))['results']); o = []; c = []
    for i, t in enumerate(TV):
        dn = 'T%d@L8.0@none' % i; q = _q(D, pl, dn, TEACH_CLR); o.append('T%d %s %s' % (i, t, 'pass lap %.2f clr %.1f' % q if q else 'fail')); c += [(q[0], 'T%d' % i)] if q else []
    o.append('TCHOICE %s' % (min(c)[1] if c else 'none')); open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))


def plant_dr(plants_json):
    pl = json.load(open(plants_json))['plants']; ku = [C.PLANTS[p]['Ku'] for p in pl]
    print(json.dumps(dict(k=[1.11, 1.25], Ku=[round(min(ku) - .04, 3), round(max(ku) + .03, 3)], b=[-.03, .02], s=[1.0, 1.07], steer_tau=[.03, .07], p_delay=.3, loss=[.94, 1.0], p_loss=.7), sort_keys=True))


def pick(outf, resf, fieldf):
    """PICK = fastest student setting (slowest plant's median lap, any evaluated limit) with every run complete and min clearance >= 8 cm on all of C1-C4. Also printed: the
    same numbers for R16 on this map (limits 5 and 8, stage A). A pick must be faster than R16 limit 5 here, else PICK none."""
    D = C._by(json.load(open(resf))['results']); F = C._by(json.load(open(fieldf))['results']); o = []; c = []; ref = None
    for d in ('R16@L5.0@none', 'R16@L8.0@none'):
        R = [_row(F.get(p, {}).get(d, [])) for p in ALL]; lp = [r['lap'] for r in R if r['lap']]; o.append('REF %s done %d/%d lap %s minclr %.1f' % (d, sum(r['ok'] for r in R), sum(r['n'] for r in R), '%.2f' % max(lp) if lp else '-', min(r['clr'] for r in R)))
        if d.startswith('R16@L5') and lp: ref = max(lp)
    for dn in sorted({d for p in D for d in D[p]}):
        q = _q(D, ALL, dn, PICK_CLR); o.append('CAND %-22s %s' % (dn, 'qualified lap %.2f minclr %.1f' % q if q else 'not qualified')); c += [(q[0], dn)] if q and (ref is None or q[0] < ref) else []
    o.append('PICK %s' % ('%s %.2f' % (min(c)[1], min(c)[0]) if c else 'none')); open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    if a[0] == 'jobs_field': jobs_field(a[1], C._drivers(a[2:]))
    elif a[0] == 'run': run(a[1], int(a[2]), int(a[3]), [int(x) for x in a[4].split(',')], a[5])
    elif a[0] in ('plants', 'line', 'table'): globals()[a[0]](a[1], a[2])
    elif a[0] == 'teachers': teachers(*a[1:5])
    elif a[0] in ('tpick', 'pick'): globals()[a[0]](*a[1:4])
    elif a[0] == 'plant_dr': plant_dr(a[1])
    else: sys.exit(__doc__)
