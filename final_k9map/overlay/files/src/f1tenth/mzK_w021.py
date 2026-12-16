"""W021 (final_k9map, laptop, 2026-12-16; sim only, nothing here is used by the node): the fastest OUTER-route policy from R19s.
Runs on the user's laptop by the user's order of 21:09 KST ("이건 노트북에서 진행"). Same method as R19s (DAgger with offset lead cars), faster teacher.
Wall sets on FinalIsland_20261216_out: d = that map (day), e = _out_e (evening 19:58 walls), n = _out_n (free only where both are free).
The evaluation/rule helpers are those of mzK_w020 with the outer map put in.

CLI (cwd src/f1tenth, env MZK_MAP=FinalIsland_20261216_out):
  maps MAPS_DIR [MAPS_DIR2]                       write the _n and _e variants
  line OUT.npz MARGIN KU ACC DEC VMAX             race line on the narrow walls (car k 1.18 b -0.011)
  teachers OUTDIR NAME=LINE.npz,FACC,FDEC,KU,VMAX[,KEY:VALUE][,zS0:S1:KU] ...        prints NAME=teacher:FILE (z = planning zone)
  dagger 1 N CFG_JSON                             DAgger rounds (see dagger())
  two OUT.json WALL NAME=SPEC ... | run2 OUT.json WORKERS LAPS SEEDS JOBS.json | solo OUT.txt RES.json [N] | pick OUT.txt SOLO_RES.json TWO_RES.json
  jobs OUT.json LIMITS PLANTS WALLS NAME=SPEC ... | run OUT.json WORKERS LAPS SEEDS JOBS.json | table OUT.txt RES.json | rank OUT.txt RES.json
"""
import json, os, shutil, sys

import numpy as np

import mzK_calib as C
import mzK_w020 as W

MAP = 'FinalIsland_20261216_out'
W.MAP = MAP
W.WALLS = {'n': MAP + '_n', 'd': MAP, 'e': MAP + '_e'}
W.ZONES = {'bend': (9.0, 12.0), 'left': (1.5, 5.0), 'hp': (31., 44.)}
WALLS = dict(W.WALLS)
C.PLANTS.update(M1=dict(C.BASE, Ku=.135, s=1.00), M2=dict(C.BASE, Ku=.135, s=1.05, loss=.955))      # between C1/C2 (Ku 0.148) and C3/C4 (Ku 0.12); R17f drove 6+ laps on the car but fails on C1


LON = dict(acceleration=2.75, deceleration=5.5, time_constant=.30, delay=.04)      # measured 12/16 evening (R17s, R19s at limit 8): wheel follows the command with tau 0.29-0.34 s up / 0.22-0.24 s down,
#                                                                                   at most 2.5-2.6 m/s2 up / 4.9-5.9 down (wheel; ground is about 1.07 x); the K plant assumes 4 / 7, tau 0.18, delay 0.075


def patch():
    """teacher plan with zones: plan_plant = {k, b, Ku, zones: [[s0, s1, Ku], ...]} (centreline arc, m) uses another planning Ku between s0 and s1.
    Only the speed plan changes; a plan without zones is untouched."""
    import hj_sim94a as H
    import hj_teacher97b as T
    if getattr(T, '_w021', False): return
    v0, init0 = T.vlat_from_kappa, T.Teacher97.__init__

    def vlat(kap, k, b, Ku, vmax=8.):
        if np.ndim(Ku) == 0: return v0(kap, k, b, Ku, vmax)
        o = np.empty(len(kap))
        for q in np.unique(Ku): o[Ku == q] = v0(kap[Ku == q], k, b, float(q), vmax)
        return o

    def init(self, track, ctx, params=None):
        init0(self, track, ctx, params); pl = self.p['plan_plant']
        if isinstance(pl, dict) and pl.get('zones'):
            s = H.S.sof(self.XY); K = np.full(len(s), float(pl['Ku']))
            for a, b, q in pl['zones']: K[(s >= a) & (s <= b) if a <= b else (s >= a) | (s <= b)] = float(q)
            self._pk = (pl['k'], pl['b'], K)
    T.vlat_from_kappa = vlat; T.Teacher97.__init__ = init; T._w021 = True


def dagger(first, last, cfg):
    """mzK_dagger.rounds with three changes made here, in memory: the zone plan; node limits 8/4/7 in training (as on the car) instead of 8/4/4; CFG lon_real_p of the
    real-car episodes use the measured speed response (ranges around LON). CFG n_workers replaces the cap of 8 workers."""
    import mzK_dagger as A
    patch(); cfg = json.loads(cfg); pr = float(cfg.pop('lon_real_p', .6)); nw = int(cfg.pop('n_workers', 8)); A.CFG.update(cfg); A.S98.COMBOS['K9'] = (8., 4., 7.); A.workers = lambda: nw; s0 = A._sample_real

    def samp(rng, cap, ac, dc):
        o = s0(rng, cap, ac, dc)
        if o['fam'] == 'R' and rng.rand() < pr:
            u = lambda x, y: float(rng.uniform(x, y)); o['lon'] = dict(A.LONC(), acceleration=u(2.3, 3.5), deceleration=u(4.5, 7.), time_constant=u(.20, .38), delay=u(0., .08))
        return o
    A._sample_real = samp; (A.WD() / 'dagger.pid').write_text(str(os.getpid())); A.log('W021 rounds %s-%s lon_real_p %g workers %d CFG %s' % (first, last, pr, nw, json.dumps(A.CFG))); A.rounds(int(first), int(last))


def maps(*dirs):
    from PIL import Image
    from scipy.ndimage import label
    base = dirs[0]; rd = lambda n: np.asarray(Image.open('%s/%s/%s_map.png' % (base, n, n)).convert('L')) > 128
    day, eve = rd(MAP), rd('FinalIsland_20261216_sc_e'); lb, k = label(day & eve); c = np.bincount(lb[day & eve], minlength=k + 1); c[0] = 0; nar = lb == c.argmax()
    for d in dirs:
        for sfx, m in (('_n', nar), ('_e', eve)):
            n = MAP + sfx; o = '%s/%s' % (d, n); os.makedirs(o, exist_ok=True); Image.fromarray(np.where(m, 255, 0).astype(np.uint8)).save('%s/%s_map.png' % (o, n))
            for x in ('_centerline.csv', '_route.png'): shutil.copyfile('%s/%s/%s%s' % (base, MAP, MAP, x), '%s/%s%s' % (o, n, x))
            open('%s/%s_map.yaml' % (o, n), 'w').write(open('%s/%s/%s_map.yaml' % (base, MAP, MAP)).read().replace(MAP, n))
            json.dump(dict(name=n, tool='final_k9map/overlay mzK_w021.py maps', walls='free in day AND evening' if sfx == '_n' else 'evening 12/16 19:58 (= FinalIsland_20261216_sc_e)', day=MAP), open('%s/provenance.json' % o, 'w'), indent=1)
    print('narrow: cells free by day but not here', int((day & ~nar).sum()), '| evening: wall->free', int((eve & ~day).sum()), 'free->wall', int((day & ~eve).sum()))


def line(outp, margin, ku, acc, dec, vmax):
    margin, ku, acc, dec, vmax = map(float, (margin, ku, acc, dec, vmax)); os.environ['HJ98_COMBO'] = 'K3'
    import hj_tline98a as T
    from PIL import Image
    from scipy import ndimage
    B = T.B; V = B.Veh(k=C.BASE['k'], b=C.BASE['b'], Ku=ku, vmax=vmax, acc=acc, dec=dec, sv=2.65); T.VEH = lambda: V; T.straight_hp = lambda *a, **k: []; load0 = B.load_road
    nar = np.asarray(Image.open('installation/maps/%s_n/%s_n_map.png' % (MAP, MAP)).convert('L'))[::-1] > 128

    def load_road(*a, **k):      # plan where the day AND the evening walls leave room
        road, edt, spk, cl = load0(*a, **k); road = road & nar; return road, ndimage.distance_transform_edt(road) * B.RES - B.RES / 2, spk, cl
    B.load_road = load_road
    road, edt, spk, cl = B.load_road(False); s, Cc, N, kr, L = B.reference(cl); lo, hi, bad = B.corridor(edt, Cc, N, kr, B.HALF_W + margin)
    if bad: raise SystemExit('[STOP] corridor closed at %d points' % bad)
    n = B.mincurv(Cc, N, lo, hi, np.clip(np.zeros(len(Cc)), lo, hi)); n = B.optimise_spline(Cc, N, lo, hi, V, n); t0, inf, d = B.evaluate(Cc, N, n, V)
    base = outp.replace('.npz', '_base.npz'); np.savez(base, P=d['P'], v=d['v'], ds=d['ds'], kap=d['kap'], v2lim=d['v2lim'], n=n)
    tmp = outp.replace('.npz', '_lam02.npz'); os.environ['HJ98_VMARGIN'] = '%g,0.02,%s' % (margin - .04, base); T.main(base, margin, .02, tmp); T.straighten(tmp, margin, outp, .7)
    z = np.load(outp); print('LINE %s margin %g Ku %g acc %g dec %g vmax %g: lap %.2f path %.2f tightest radius %.2f' % (os.path.basename(outp), margin, ku, acc, dec, vmax, B.evaluate(Cc, N, z['n'], V)[0], z['ds'].sum(), 1 / np.abs(z['kap']).max()))


def teachers(outdir, *specs):
    os.makedirs(outdir, exist_ok=True); o = []
    for sp in specs:
        nm, r = sp.split('=', 1); lf, fa, fd, ku, vm, *more = r.split(','); ex = {}; zn = []
        for m in more:      # KEY:VALUE teacher parameter, or zA:B:KU planning zone
            if m[0] == 'z' and m.count(':') == 2: zn.append([float(x) for x in m[1:].split(':')])
            else: ex[m.split(':')[0]] = float(m.split(':')[1])
        tp = dict(W.TP, path=os.path.abspath(lf), facc=float(fa), fdec=float(fd), vmax=float(vm), plan_plant=dict(k=C.BASE['k'], b=C.BASE['b'], Ku=float(ku))); tp.update(ex); f = os.path.join(outdir, nm + '.json')
        if zn: tp['plan_plant']['zones'] = zn
        json.dump(dict(name='%s outer, line %s, plan acc %.2f dec %.2f Ku %s vmax %s (W021)' % (nm, os.path.basename(lf), 2 * float(fa), 3 * float(fd), ku, vm), combo='K9', tp=tp), open(f, 'w'), indent=1); o.append('%s=teacher:%s' % (nm, f))
    print(' '.join(o))


def jobs(out, limits, plants, walls, *drv):      # plant name + 'r' = the measured longitudinal response
    J = []
    for dn, spec in C._drivers(list(drv)):
        for pn in plants.split(','):
            q, loss = C.plant(pn.rstrip('r'))
            for w in walls.split(','):
                for lim in limits.split(','):
                    p = dict(C.pol_field(spec, float(lim)), map=WALLS[w])
                    if pn.endswith('r'): p['lon'] = dict(p['lon'], **LON)
                    J.append(dict(label='%s|%s@L%s|%s' % (pn, dn, float(lim), w), plant=q, loss=loss, pol=p))
    json.dump(J, open(out, 'w'), indent=1); print(len(J), 'jobs')


def rank(outf, resf):
    D = W._by(resf); o = []
    for dn in D:
        G = {}
        for (p, w), rr in D[dn].items(): G.setdefault(p, []).extend(rr)
        R = {p: W._row(G[p]) for p in sorted(G)}; done = all(r['ok'] == r['n'] for r in R.values()); lp = [r['lap'] for r in R.values() if r['lap']]
        o.append((not done, max(lp) if lp else 99., '%-16s %s slowest lap %5.2f | ' % (dn, 'ok  ' if done else 'FAIL', max(lp) if lp else 99.) + ' '.join('%s %d/%d %s clr %.1f st%d%s' % (p, r['ok'], r['n'], '%.2f' % r['lap'] if r['lap'] else '-', r['clr'], r['stops'], (' at ' + ','.join(sorted({'%.0f' % float(e[1]) for e in r['end'] if e[1] is not None}))) if r['end'] else '') for p, r in R.items())))
    o = [x[2] for x in sorted(o)]; open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))


STOP2 = dict(fov_deg=50.)
MOVING = ('pp2', 'pp3', 'pp45', 'oL20', 'oR20', 'oL28', 'oR28', 'oL35', 'oR35')


def two(out, wall, *drv):
    """2-car jobs: the moving and standing lead cars of sets dev2 and off2 on the measured car (C3r, C4r), node close-range stop FOV 50."""
    import mzK_opp as O
    J = []
    for dn, spec in C._drivers(list(drv)):
        for pn in ('C3r', 'C4r'):
            q, loss = C.plant(pn[:2]); p = dict(C.pol_field(spec, 8.), map=WALLS[wall]); p['lon'] = dict(p['lon'], **LON)
            if p.get('driver') == 'teacher': p['follow'] = dict(lat_max=1.2)
            for sn, o in O.SETS['dev2'] + O.SETS['off2'][1:]: J.append(dict(label='%s|%s|%s' % (pn, dn, sn), plant=q, loss=loss, pol=p, opp=dict(o, shape='ta') if o else None, stop=STOP2))
    json.dump(J, open(out, 'w'), indent=1); print(len(J), '2-car jobs')


def job2(a):
    label, pl, loss, pol, opp, stop, seed, laps = a
    import traceback
    try:
        import mzK_opp as O
        P = O.P98F(dict(pol, seed=seed)); w = C.LossWrap(P, loss) if loss else P; kw = dict(O.H.S.REAL); kw.update(pl); kw['cap'] = 8.
        r, _ = O.drive_opp(seed, w, opp=dict(opp) if opp else None, stop=dict(stop), laps=laps, max_steps=int(laps * 2600 + 2000), **kw); r.update(label=label); return r
    except Exception: return dict(label=label, seed=seed, outcome='error', tb=traceback.format_exc())


def run2(out, workers, laps, seeds, jf):
    from multiprocessing import get_context
    J = [(j['label'], j['plant'], j['loss'], j['pol'], j['opp'], j['stop'], int(s), int(laps)) for j in json.load(open(jf)) for s in seeds.split(',')]
    with get_context('fork').Pool(int(workers), maxtasksperchild=4) as pool: R = list(pool.imap_unordered(job2, J))
    json.dump(dict(results=R), open(out, 'w'), indent=1, default=str); print('done', len(R), '2-car runs, errors', sum(r['outcome'] == 'error' for r in R))
    for r in [r for r in R if r['outcome'] == 'error'][:2]: print(r['label'], r['tb'][-700:])


def _solo(resf):
    """SOLO rule (fixed 2026-12-16 21:4x KST before any student result), limit 8, walls n / d / e: every run on C3, C4, C3r, C4r, M1r, M2r complete; smallest clearance >= 5 cm on C3, C4, C3r, C4r and
    >= 3 cm on M1r, M2r. Score = mean of the median laps on C3r and C4r (the measured car)."""
    D = W._by(resf); S = {}
    for dn in D:
        G = {}
        for (p, w), rr in D[dn].items(): G.setdefault(p, []).extend(rr)
        R = {p: W._row(v) for p, v in G.items()}; done = all(r['ok'] == r['n'] for r in R.values()); ok = done and all(r['clr'] >= (3. if p[0] == 'M' else 5.) for p, r in R.items())
        lp = [R[p]['lap'] for p in ('C3r', 'C4r') if R.get(p) and R[p]['lap']]; S[dn.split('@')[0]] = dict(ok=ok, done=done, score=float(np.mean(lp)) if len(lp) == 2 else 99., R=R)
    return S


def solo(outf, resf, n='2'):
    S = _solo(resf); o = []
    for k, v in sorted(S.items(), key=lambda x: (not x[1]['ok'], x[1]['score'])):
        o.append('SOLO %-9s %-4s score %.2f | ' % (k, 'pass' if v['ok'] else 'fail', v['score']) + ' '.join('%s %d/%d %s clr %.1f st%d' % (p, r['ok'], r['n'], '%.2f' % r['lap'] if r['lap'] else '-', r['clr'], r['stops']) for p, r in sorted(v['R'].items())))
    c = [k for k, v in sorted(S.items(), key=lambda x: x[1]['score']) if v['ok'] and k != 'R19s'][:int(n)]; o.append('TWO ' + ' '.join(c)); open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))


def pick(outf, solof, twof, ref='R19s'):
    """PICK = best solo score among the solo-passing candidates whose incomplete runs with a MOVING lead car are at most those of R19s in the same evaluation + 1; standing cars are reported only."""
    S = _solo(solof); T = {}; o = []
    for r in json.load(open(twof))['results']:
        pn, dn, sn = r['label'].split('|'); g = 'none' if sn == 'none' else 'move' if sn in MOVING else 'stand'; d = T.setdefault(dn, {}).setdefault(g, dict(n=0, bad=0, contact=0, lap=[], gap=[], at=[]))
        d['n'] += 1; d['bad'] += r['outcome'] != 'complete'; d['contact'] += bool(r.get('contact')); d['lap'] += r.get('lap_times_s', [])[1:] if r['outcome'] == 'complete' else []
        if r['outcome'] != 'complete': d['at'].append('%s/%s:%s' % (pn, sn, (r.get('cloc') or {}).get('s')))
    lim = T[ref]['move']['bad'] + 1
    for k in sorted(T, key=lambda k: S[k]['score'] if k in S else 99.): o.append('TWO %-9s ' % k + ' | '.join('%s incomplete %d/%d contact %d%s%s' % (g, d['bad'], d['n'], d['contact'], ' lap %.2f' % np.median(d['lap']) if d['lap'] else '', ' ' + ','.join(d['at'][:6]) if g == 'move' and d['at'] else '') for g, d in sorted(T[k].items())))
    c = [(S[k]['score'], k) for k in T if k != ref and k in S and S[k]['ok'] and T[k]['move']['bad'] <= lim]; o.append('PICK %s (R19s score %.2f, moving-car limit %d)' % (min(c)[1] if c else 'none', S[ref]['score'], lim)); open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))


if __name__ == '__main__':
    a = sys.argv[1:]
    if os.environ.get('MZK_MAP') != MAP: sys.exit('[STOP] MZK_MAP must be ' + MAP)
    if not a: sys.exit(__doc__)
    if a[0] == 'run': patch(); W.run(a[1], int(a[2]), int(a[3]), [int(x) for x in a[4].split(',')], a[5])
    elif a[0] in ('table', 'cands'): getattr(W, a[0])(*a[1:])
    elif a[0] in ('maps', 'line', 'teachers', 'jobs', 'rank', 'dagger', 'two', 'run2', 'solo', 'pick'): patch(); globals()[a[0]](*a[1:])
    else: sys.exit(__doc__)
