"""W020 (final_k9map, 2026-12-16, sim only; nothing here is used by the node): a SHORTCUT policy trained the R19s way (DAgger from R19s, offset lead
cars), with a faster speed plan. Map FinalIsland_20261216_sc = narrow walls (design + worst case), variants _d (day) and _e (evening 19:58); the
hoses at the shortcut moved 10-25 cm during 12/16 (review/field_20261216/SHORTCUT.md), so students see all three in training and evaluation.
Why a faster plan: on the real straight R19s raises its command by about 2.4 m/s per second while the node allows 4 and the wheel follows the command
with about 0.4 s lag; its teacher planned acc 3 / dec 3.2.

CLI (cwd src/f1tenth, env MZK_MAP=FinalIsland_20261216_sc):
  python mzK_w020.py line OUT.npz [MARGIN]             race line on the narrow walls for the measured car (k 1.18 b -0.011, Ku 0.135), vmax 7, acc/dec 4/4
  python mzK_w020.py teachers OUTDIR LINE.npz          T0..T5 (see TV), prints NAME=teacher:FILE pairs
  python mzK_w020.py jobs OUT.json LIMITS NAME=TS|teacher:FILE ...     solo jobs on C1-C4 x the three wall sets, node close-range stop on (FOV 50)
  python mzK_w020.py run OUT.json WORKERS LAPS SEEDS JOBS.json
  python mzK_w020.py table OUT.txt RES.json
  python mzK_w020.py tpick OUT.txt RES.json T0,T1,T2   choose among the named teachers
  python mzK_w020.py cands ROUNDS.json MIN_ROUND N     last N rounds >= MIN_ROUND whose quick dev is complete (else the last 2, marked on stderr)
  python mzK_w020.py solo OUT.txt RES.json CANDS.txt   two fastest candidates that pass the solo rule -> line 'TWO NAME=TS ...'
  python mzK_w020.py pick OUT.txt SOLO.txt SC2.json
Rules were fixed before any W020 result.
"""
import json, os, sys, time, traceback

import numpy as np

import mzK_calib as C

MAP = 'FinalIsland_20261216_sc'
WALLS = {'n': MAP, 'd': MAP + '_d', 'e': MAP + '_e'}
ALL = ('C1', 'C2', 'C3', 'C4'); GATE = ('C3', 'C4')
STOP = dict(fov_deg=50.)
TV = [(1.5, 3.2 / 3., .15), (2.0, 3.2 / 3., .15), (2.0, 4. / 3., .15), (1.5, 3.2 / 3., .12), (2.0, 3.2 / 3., .12), (2.0, 4. / 3., .12)]      # facc, fdec, plan Ku
TP = dict(gamma=1.0, tpv=0.05, Lp=1.0, ff_acc=1.0, lag_adapt='tpv', steer_margin=1.0, Th=0.25, ff_win=0.15, ffw_v=0.2, smooth_v=0.0, smooth_v0=4.0, vmax=7.0)      # as T7 of W017 (R19s)
TEACH_CLR, SOLO_CLR = 6.0, 5.0      # cm of body clearance, smallest over every run; the channel leaves about 21 cm per side on the centreline (narrow walls)
ZONES = {'mouth': (4.4, 6.6), 'chan': (6.6, 8.6), 'exit': (8.6, 10.8), 'hp': (25., 34.)}


def line(outp, margin=.11):
    if os.environ.get('MZK_MAP') != MAP: raise SystemExit('[STOP] MZK_MAP must be ' + MAP)
    margin = float(margin); os.environ['HJ98_COMBO'] = 'K3'
    import hj_tline98a as T
    B = T.B; V = B.Veh(k=C.BASE['k'], b=C.BASE['b'], Ku=.135, vmax=7., acc=4., dec=4., sv=2.65); T.VEH = lambda: V; T.straight_hp = lambda *a, **k: []
    road, edt, spk, cl = B.load_road(False); s, Cc, N, kr, L = B.reference(cl); lo, hi, bad = B.corridor(edt, Cc, N, kr, B.HALF_W + margin)
    if bad: raise SystemExit('[STOP] corridor closed at %d points' % bad)
    n = B.mincurv(Cc, N, lo, hi, np.clip(np.zeros(len(Cc)), lo, hi)); n = B.optimise_spline(Cc, N, lo, hi, V, n); t0, inf, d = B.evaluate(Cc, N, n, V)
    base = outp.replace('.npz', '_base.npz'); np.savez(base, P=d['P'], v=d['v'], ds=d['ds'], kap=d['kap'], v2lim=d['v2lim'], n=n)
    tmp = outp.replace('.npz', '_lam02.npz'); os.environ['HJ98_VMARGIN'] = '%g,0.02,%s' % (margin - .04, base); T.main(base, margin, .02, tmp); T.straighten(tmp, margin, outp, .7)
    z = np.load(outp); k = np.abs(z['kap']); P = z['P']
    print('LINE lap %.2f path %.2f tightest radius %.2f m, in the channel part %.2f m' % (B.evaluate(Cc, N, z['n'], V)[0], z['ds'].sum(), 1 / k.max(), 1 / k[(P[:, 0] > -4.5) & (P[:, 1] < 5.5)].max()))


def teachers(outdir, linef):
    os.makedirs(outdir, exist_ok=True); o = []
    for i, (fa, fd, ku) in enumerate(TV):
        tp = dict(TP, path=os.path.abspath(linef), facc=fa, fdec=fd, plan_plant=dict(k=C.BASE['k'], b=C.BASE['b'], Ku=ku))
        f = os.path.join(outdir, 'T%d.json' % i); json.dump(dict(name='T%d shortcut, plan acc %.1f dec %.1f Ku %.2f (W020)' % (i, 2 * fa, 3 * fd, ku), combo='K9', tp=tp), open(f, 'w'), indent=1); o.append('T%d=teacher:%s' % (i, f))
    print(' '.join(o))


def jobs(out, limits, drivers):
    J = []
    for dn, spec in drivers:
        for pn in ALL:
            q, loss = C.plant(pn)
            for wk, wn in WALLS.items():
                for lim in limits: J.append(dict(label='%s|%s@L%s|%s' % (pn, dn, lim, wk), plant=q, loss=loss, pol=dict(C.pol_field(spec, lim), map=wn)))
    json.dump(J, open(out, 'w'), indent=1); print(len(J), 'jobs', [d for d, _ in drivers], limits)


def job(a):
    label, pl, loss, pol, seed, laps = a
    try:
        import mzK_opp as O
        P = O.P98F(dict(pol, seed=seed)); W = C.LossWrap(P, loss) if loss else P; kw = dict(O.H.S.REAL); kw.update(pl); kw.setdefault('cap', max(6., float(pol.get('limit', 6.))))
        r, _ = O.drive_opp(seed, W, opp=None, stop=dict(STOP), laps=laps, max_steps=int(laps * 2600 + 2000), **kw); r.update(label=label)
        L = np.array(P.log)
        if len(L) > 200:
            r['v_p95'] = round(float(np.percentile(L[:, 5], 95)), 2); s = O.H.S.sof(L[:, 1:3]); o = {}
            for n, (lo, hi) in ZONES.items():
                ix = np.flatnonzero((s > lo - .46) & (s < hi - .46) & (L[:, 0] > 6.)); g = [q for q in np.split(ix, np.flatnonzero(np.diff(ix) > 20) + 1) if len(q) > 4]
                if g: o[n] = (round(float(np.median([L[q, 5].min() for q in g])), 2), round(float(np.median([L[q[-1], 0] - L[q[0], 0] for q in g])), 2))
            r['zones'] = o
        return r
    except Exception: return dict(label=label, seed=seed, outcome='error', tb=traceback.format_exc())


def run(out, workers, laps, seeds, jf):
    from multiprocessing import get_context
    t0 = time.time(); J = [(j['label'], j['plant'], j.get('loss'), j['pol'], s, laps) for j in json.load(open(jf)) for s in seeds]
    with get_context('fork').Pool(workers, maxtasksperchild=4) as pool: R = list(pool.imap_unordered(job, J))
    json.dump(dict(results=R), open(out, 'w'), indent=1, default=str); print('done', len(R), 'runs', round(time.time() - t0, 1), 's', 'errors', sum(r['outcome'] == 'error' for r in R))
    for r in [r for r in R if r['outcome'] == 'error'][:3]: print(r['label'], r['tb'][-900:])


def _by(resf):
    D = {}
    for r in json.load(open(resf))['results']:
        pn, dn, w = r['label'].split('|'); D.setdefault(dn, {}).setdefault((pn, w), []).append(r)
    return D


def _row(rr):
    ok = [r for r in rr if r['outcome'] == 'complete']; lp = [x for r in ok for x in r.get('lap_times_s', [])[1:]]
    return dict(n=len(rr), ok=len(ok), lap=float(np.median(lp)) if lp else None, clr=min([100 * float(r.get('min_clearance_m') or 0.) for r in rr] or [0.]), stops=sum(int(r.get('n_stop') or 0) for r in rr),
                end=[(r['outcome'][:5], (r.get('cloc') or {}).get('s')) for r in rr if r['outcome'] != 'complete'])


def _q(d, clr):
    """(slowest cell's median lap, smallest clearance) over C3/C4 x the three wall sets when every run is complete and clearance >= clr; else None. False close-range
    stops are printed, not judged (each one costs lap time anyway)."""
    R = [_row(d.get((p, w), [])) for p in GATE for w in WALLS]
    return None if any(not r['n'] or r['ok'] < r['n'] or r['lap'] is None or r['clr'] < clr for r in R) else (max(r['lap'] for r in R), min(r['clr'] for r in R))


def table(outf, resf):
    D = _by(resf); o = []
    for dn in sorted(D):
        for key in sorted(D[dn]):
            q = _row(D[dn][key]); z = [r.get('zones') or {} for r in D[dn][key]]
            zs = ' '.join('%s %.2fm/s %.2fs' % (n, np.median([x[n][0] for x in z if n in x]), np.median([x[n][1] for x in z if n in x])) for n in ZONES if any(n in x for x in z))
            o.append('%-14s %s %s done %d/%d lap %s clr %5.1f cm stops %d at %s ends %s | %s' % (dn, *key, q['ok'], q['n'], '%.2f' % q['lap'] if q['lap'] else '-', q['clr'], q['stops'],
                     sorted({round(float(r['min_clearance_at'][2]), 1) for r in D[dn][key] if r.get('min_clearance_at')})[:3], q['end'], zs))
    open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))


def cands(rounds_json, minr, n):
    T = [t for t in json.load(open(rounds_json)) if t['round'] >= int(minr)]; ok = []; base = os.path.dirname(os.path.abspath(rounds_json))
    for t in T:
        dq = t.get('devq') or {}
        if dq and all(str(v[0]).split('/')[0] == str(v[0]).split('/')[1] for v in dq.values()): ok.append(t['round'])
    if not ok: print('NO complete quick dev: last two rounds used', file=sys.stderr); ok = [t['round'] for t in T][-2:]
    for r in ok[-int(n):]: print('S_r%d=%s' % (r, os.path.join(base, 'ts', 'S_r%d.ts' % r)))


def tpick(outf, resf, names):
    """TCHOICE = fastest teacher that passes _q with TEACH_CLR; else the one with the most complete C3/C4 runs, then clearance (flag RELAXED; needs all but 2 complete); else none."""
    D = _by(resf); o = []; c = []; alt = []
    for dn in sorted(d for d in D if d.split('@')[0] in names.split(',')):
        q = _q(D[dn], TEACH_CLR); R = [_row(D[dn].get((p, w), [])) for p in GATE for w in WALLS]; n, k = sum(r['n'] for r in R), sum(r['ok'] for r in R)
        o.append('%s %s | C3/C4 %d/%d clr %.1f stops %d' % (dn, 'pass lap %.2f clr %.1f' % q if q else 'fail', k, n, min(r['clr'] for r in R), sum(r['stops'] for r in R)))
        if q: c.append((q[0], dn))
        elif k >= n - 2: alt.append((-k, -min(r['clr'] for r in R), dn))
    ch = min(c)[1] if c else min(alt)[2] if alt else 'none'; o.append('TCHOICE %s%s' % (ch.split('@')[0], '' if c or not alt else ' RELAXED')); open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))


def solo(outf, resf, candf):
    """a candidate passes at limit 8 when _q holds with SOLO_CLR. TWO = the two fastest passing candidates (limit 8)."""
    D = _by(resf); P = dict(l.strip().split('=', 1) for l in open(candf) if '=' in l); o = []; c = []
    for n in P:
        for dn in sorted(d for d in D if d.startswith(n + '@')):
            q = _q(D[dn], SOLO_CLR); R = [_row(D[dn].get((p, w), [])) for p in ALL for w in WALLS]; o.append('SOLO %s %s | all plants %d/%d clr %.1f stops %d' % (dn, 'pass lap %.2f clr %.1f' % q if q else 'fail', sum(r['ok'] for r in R), sum(r['n'] for r in R), min(r['clr'] for r in R), sum(r['stops'] for r in R)))
            if q and dn.endswith('@L8.0'): c.append((q[0], n))
    o.append('TWO ' + ' '.join('%s=%s' % (n, P[n]) for _, n in sorted(c)[:2])); open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))


def pick(outf, solof, resf):
    """2-car rule on set sc2 (sg3a is reported only): eligible = at most 2 incomplete runs; PICK = fewest incomplete, then the faster solo lap; none when nobody is eligible."""
    o = open(solof).read().splitlines(); lap = {l.split()[1].split('@')[0]: float(l.split(' lap ')[1].split()[0]) for l in o if l.startswith('SOLO') and '@L8.0 pass' in l}; S = {}
    for r in json.load(open(resf))['results']:
        pn, dn, sn = r['label'].split('|'); S.setdefault(dn, {}).setdefault(sn, []).append(r)
    c = []
    for dn in sorted(S):
        bad = sum(r['outcome'] != 'complete' for sn, rr in S[dn].items() if sn != 'sg3a' for r in rr); n = sum(len(rr) for sn, rr in S[dn].items() if sn != 'sg3a')
        for sn, rr in S[dn].items():
            lp = [x for r in rr if r['outcome'] == 'complete' for x in r['lap_times_s'][1:]]; mg = [float(r['mingap']) for r in rr if r.get('mingap') is not None]
            o.append('SC2 %s %-5s done %d/%d contact %d wall %d lap %s closest %s m lead hit a wall %d ends %s' % (dn, sn, sum(r['outcome'] == 'complete' for r in rr), len(rr), sum(bool(r.get('contact')) for r in rr), sum(r['outcome'] == 'collision' for r in rr),
                     '%.2f' % np.median(lp) if lp else '-', '%.2f' % min(mg) if mg else '-', sum(bool(r.get('opp_dead')) for r in rr), [(r['outcome'][-5:], (r.get('cloc') or {}).get('s')) for r in rr if r['outcome'] != 'complete']))
        o.append('CAND2 %s incomplete %d/%d %s' % (dn, bad, n, 'eligible' if bad <= 2 else 'not eligible')); c += [(bad, lap.get(dn, 99.), dn)] if bad <= 2 else []
    o.append('PICK %s' % (min(c)[2] if c else 'none')); open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    if a[0] == 'line': line(*a[1:3])
    elif a[0] == 'teachers': teachers(a[1], a[2])
    elif a[0] == 'jobs': jobs(a[1], [float(x) for x in a[2].split(',')], C._drivers(a[3:]))
    elif a[0] == 'run': run(a[1], int(a[2]), int(a[3]), [int(x) for x in a[4].split(',')], a[5])
    elif a[0] == 'table': table(a[1], a[2])
    elif a[0] in ('solo', 'pick', 'tpick', 'cands'): globals()[a[0]](*a[1:4])
    else: sys.exit(__doc__)
