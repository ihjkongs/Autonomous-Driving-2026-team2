"""W024 (final_k9map, 2026-12-17; simulation only, nothing here is used by the node): how fast a policy laps when the limits kept so far are lifted.
User 2026-12-17 01:43 KST: "bc 및 가감속 최대 속도 상한에 얽매이지 말고, 논문을 조사하든 뭘 하든 해서 시도해볼만한 모든걸 적용해보고 시뮬레이션 상에서 어떻게든 9초~8초의 모델을
만들어봐. 학습은 연구실걸로 시키자."; 02:0x: "시뮬레이터가 8이상에서 못자르게 해야하는거 아닌가? 더 빠를수도 있자너".
Lifted here, all in memory (no package file is changed):
  * speed cap 8 -> W24_CAP (10): the guard "cap above 8" is taken out of mzK_opp.drive_opp, hj_sim99da.drive98 and hj_env99da.Env97s.reset; students decode speed on [1, cap]
    and the teacher's corner-speed table (hj_teacher97b.vlat_from_kappa, default top 8) is extended to the cap
  * node ramp limits 4/7 -> W24_RAMP (12/9: the command is practically not ramp-limited; the wheel still is, by the motor)
  * vehicle = the fit to the car's drives of 12/16 (W023b: steering N, E, C3; ground speed = 1.02 x 0.94 x command; wheel deceleration 9, tau 0.28 s, delay 0.04 s);
    motor W24_ACT: car = 3.3 m/s2 (30 A limit, the car as it is), amp = 6.5 m/s2 (if the VESC motor current limit were raised)
  * teacher: plan acceleration up to the motor's, harder braking, less grip margin (sweep); DAgger and its plant randomisation are centred on the fitted car. The teacher divides
    by the plant's speed scale, so the student learns to command 1 / 0.96 of the plan speed: the 0.94 wheel gain is compensated by the model, not by the ERPM gain.
  * beyond imitation: residual SAC (hj_sac99da, unchanged; reward = progress) on the best student with the fitted plants, both motors and the lifted limits
Routes: MZK_MAP=FinalIsland_20261216_out (line w024_F.npz = line F of W021, the line of R21) or FinalIsland_20261216_sc (shortcut, lines w022_*).

CLI (cwd src/f1tenth):
  check | teachers OUTDIR | jobs OUT.json WALLS NAME=SPEC ... | run OUT.json WORKERS LAPS SEEDS JOBS.json | pick OUT.txt TAG car=RES.json amp=RES.json | dagger 1 N CFG_JSON
  two OUT.json WALL NAME=SPEC ... | run2 OUT.json WORKERS LAPS SEEDS JOBS.json      (mzK_w021 / mzK_w022 2-car sets on the fitted plants, node speed limit 8; report only)
  vprof TEACHER.json OUT.npz | sac_cfg OUT.json TEMPLATE.json BASE.ts TEACHER.json VPROF.npz HOURS | sac_train CFG.json OUTDIR | sac_export CK.pt OUT.ts [NOTE]
The rule of pick() was fixed 2026-12-17 02:1x KST, before any W024 result.
"""
import inspect, json, os, re, sys

import numpy as np

SC = os.environ.get('MZK_MAP', '').endswith('_sc')
import mzK_w021 as X
if SC: import mzK_w022 as Y      # puts the shortcut map, its wall sets and zones into mzK_w021 / mzK_w020

W, C = X.W, X.C
VCAP = float(os.environ.get('W24_CAP', '10'))
RA, RD = map(float, os.environ.get('W24_RAMP', '12,9').split(','))
ACT = {'car': 3.3, 'amp': 6.5}
A0 = os.environ.get('W24_ACT', 'car')
S0, G0 = 1.02, .94               # W023b fit: ground / wheel, wheel / command at ERPM gain 3350
FIT = {'FN': dict(k=1.09, b=-.0097, Ku=.096), 'FE': dict(k=1.26, b=-.0125, Ku=.13), 'FC': dict(k=1.18, b=-.011, Ku=.12)}      # = tools/w023b_cond.json N, E, C3
LONF = dict(deceleration=9., time_constant=.28, delay=.04)
VPLAN = 9.5                      # plan top speed: the command (<= cap 10) x 0.96 reaches 9.59
KU0, ZO = .12, ((6, 13, .135), (19, 28, .15), (35, 40.5, .1275), (40.5, 45, .17))      # plan of R21's teacher (line F): Ku and the zones first bend, back section, hairpin, hairpin exit
QS, DECS, ACCS = (1., .92, .85), (5., 7., 8.5), (3.3, 6.5)      # grip margin (x plan Ku: smaller = faster), plan deceleration, plan acceleration
SC_LINES, SC_CHAN, SC_REST, SC_DECS = 'ABCDFG', (.17, .24), (.12, .135), (5., 7.5)      # shortcut: lines of W022, plan Ku s 2-11 (channel) and elsewhere, plan acceleration 6.5
CLR = 5.                         # cm
GUARD = re.compile(r"^[ \t]*if [^\n]*raise ValueError\('cap above 8'\)[^\n]*\n", re.M)


def _unguard(mod, name, attr=None):
    """remove the one line that refuses a speed cap above 8 from a function / class of a package module (re-compiled in memory; the file is untouched). Returns 1 when changed."""
    o = getattr(mod, name); f = getattr(o, attr) if attr else o
    if 'cap above 8' not in f.__code__.co_consts: return 0
    src, k = GUARD.subn('', inspect.getsource(o))
    if k != 1: raise SystemExit('[STOP] cap guard of %s.%s: %d matches' % (mod.__name__, name, k))
    exec(compile(src, mod.__file__, 'exec'), mod.__dict__); return 1


def setup():
    import mzK_opp as O
    import hj_sim99da as S9
    n = _unguard(O, 'drive_opp') + _unguard(S9, 'drive98')
    for k, q in FIT.items(): C.PLANTS[k] = dict(q, s=round(S0 * G0, 4), steer_delay=1, steer_tau=.04)
    if not SC: X.WALLS['x'] = X.MAP + '_x'      # night walls of 12/16 23:33
    X.LON.clear(); X.LON.update(LONF, acceleration=ACT[A0]); C.ACC, C.DEC = RA, RD; X.patch()
    import hj_teacher97b as T
    if not getattr(T, '_w024', False):      # the plan's corner-speed table ends at 8 m/s by default (argument vmax=8. that the teacher never passes): extend it to the cap
        v1 = T.vlat_from_kappa; T.vlat_from_kappa = lambda kap, k, b, Ku, vmax=None: v1(kap, k, b, Ku, max(8., VCAP) if vmax is None else vmax); T._w024 = True
    return n


def env():
    import hj_env99da as V
    _unguard(V, 'Env97s', 'reset'); return V


def lon_draw(rng, p_car=.5):
    u = lambda a, b: float(rng.uniform(a, b)); return dict(acceleration=u(3.0, 3.6) if u(0, 1) < p_car else u(5.5, 7.0), deceleration=u(7.5, 9.5), time_constant=u(.22, .34), delay=u(0., .08))


def check():
    """settings and in-memory changes; nothing is driven"""
    import mzK_opp as O
    import hj_sim99da as S9
    V = env(); left = sum('cap above 8' in f.__code__.co_consts for f in (O.drive_opp, S9.drive98, V.Env97s.reset)); q, loss = C.plant('FN'); g = np.random.RandomState(1); L = [lon_draw(g) for _ in range(400)]
    print('W024_CHECK map %s cap %g ramp %g/%g act %s | guards left %d | FN %s loss %s | walls %s | LON %s | draw acc %.2f-%.2f dec %.2f-%.2f' % (
        X.MAP, VCAP, RA, RD, A0, left, json.dumps({k: q[k] for k in ('k', 'b', 'Ku', 's', 'steer_delay', 'steer_tau')}), loss, ','.join(sorted(X.WALLS)), json.dumps(X.LON, sort_keys=True),
        min(x['acceleration'] for x in L), max(x['acceleration'] for x in L), min(x['deceleration'] for x in L), max(x['deceleration'] for x in L)))


def teachers(outdir):
    if SC: sp = ['%s%d%d%d=installation/maps/%s/w022_%s.npz,%g,%g,%g,%g,z2:11:%g' % (l, i, j, m, X.MAP, l, 6.5 / 2., d / 3., q, VPLAN, c) for l in SC_LINES for i, c in enumerate(SC_CHAN) for j, q in enumerate(SC_REST) for m, d in enumerate(SC_DECS)]
    else: sp = ['T%s%d%d=installation/maps/%s/w024_F.npz,%g,%g,%g,%g,%s' % ('ab'[i], j, m, X.MAP, a / 2., d / 3., KU0 * q, VPLAN, ','.join('z%g:%g:%g' % (s0, s1, ku * q) for s0, s1, ku in ZO)) for i, a in enumerate(ACCS) for j, q in enumerate(QS) for m, d in enumerate(DECS)]
    X.teachers(outdir, *sp)


def jobs(out, walls, *drv):
    """solo jobs at node speed limit = cap on the three fitted plants with the fitted speed response (motor W24_ACT)"""
    X.jobs(out, '%g' % VCAP, ','.join(k + 'r' for k in FIT), walls, *drv)


def _score(files):
    S = {}
    for act, f in files.items():
        for dn, d in W._by(f).items():
            G = {}
            for (p, w), rr in d.items(): G.setdefault(p, []).extend(rr)
            R = {p: W._row(v) for p, v in sorted(G.items())}; lp = [r['lap'] for r in R.values() if r['lap']]
            S.setdefault(dn.split('@')[0], {})[act] = dict(n=sum(r['n'] for r in R.values()), ok=sum(r['ok'] for r in R.values()), clr=min(r['clr'] for r in R.values()), lap=float(np.mean(lp)) if lp and len(lp) == len(R) else 99.,
                                                           cell=' '.join('%s %d/%d %s %.1fcm' % (p, r['ok'], r['n'], '%.2f' % r['lap'] if r['lap'] else '-', r['clr']) for p, r in R.items()))
    return S


def pick(outf, tag, *files):
    """Rule (fixed before any result). Each driver runs on the fitted plants FN, FE, FC x the wall sets x the seeds, once per motor (car, amp). For one motor it PASSES when every run
    is complete and the smallest body clearance is >= 5 cm; its lap = the mean over the three plants of the median lap. score = mean of the two motors' laps.
    CHOICE = the driver passing with both motors with the smallest score. If nobody does: for students (TAG not T) the fastest driver passing with the car's motor, else with the
    raised motor (ONLY_car / ONLY_amp); else the driver complete in every run with the largest clearance (RELAXED); else none. Names starting with 'ref' are references, never chosen."""
    S = _score(dict(f.split('=', 1) for f in files)); o = []; acts = sorted({a for e in S.values() for a in e}); ok = lambda v: v['ok'] == v['n'] and v['clr'] >= CLR
    full = lambda e: len(e) == len(acts); sc = lambda e: float(np.mean([e[a]['lap'] for a in acts])) if full(e) else 99.; ps = lambda e: full(e) and all(ok(v) for v in e.values())
    for k, e in sorted(S.items(), key=lambda x: (not ps(x[1]), sc(x[1]))):
        o.append('%s %-9s %s score %5.2f | ' % (tag, k, 'pass' if ps(e) else 'fail', sc(e)) + ' | '.join('%s lap %5.2f complete %d/%d clearance %4.1f cm (%s)' % (a, v['lap'], v['ok'], v['n'], v['clr'], v['cell']) for a, v in sorted(e.items())))
    D = {k: e for k, e in S.items() if not k.startswith('ref') and full(e)}; both = [(sc(e), k) for k, e in D.items() if ps(e)]; one = {a: [(e[a]['lap'], k) for k, e in D.items() if ok(e[a])] for a in acts}
    rel = [(-min(v['clr'] for v in e.values()), k) for k, e in D.items() if all(v['ok'] == v['n'] for v in e.values())]; ch, how = (min(both)[1], '') if both else (None, '')
    for a in acts: o.append('%sBEST_%s %s' % (tag, a, '%s %.2f' % min(one[a])[::-1] if one[a] else 'none'))
    if ch is None and tag != 'T':
        for a in [a for a in ('car', 'amp') if a in acts]:
            if one[a]: ch, how = min(one[a])[1], ' ONLY_' + a; break
    if ch is None and rel: ch, how = min(rel)[1], ' RELAXED'
    o.append('%sCHOICE %s%s' % (tag, ch or 'none', how)); open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))


def dagger(first, last, cfg):
    """mzK_dagger.rounds with, in memory: the zone plan; speed range and node limits (cap, ramp) = (W24_CAP, W24_RAMP); every real-car episode drives with the fitted speed response,
    CFG p_car of them with the motor of the car as it is and the rest with the raised current limit. CFG n_workers replaces the cap of 8 workers."""
    import mzK_dagger as A
    cfg = json.loads(cfg); nw = int(cfg.pop('n_workers', 4)); pc = float(cfg.pop('p_car', .5)); A.CFG.update(cfg); A.S98.COMBOS['K9'] = (VCAP, RA, RD); A.workers = lambda: nw; s0 = A._sample_real

    def samp(rng, cap, ac, dc):
        o = s0(rng, cap, ac, dc)
        if o['fam'] == 'R': o['lon'] = dict(A.LONC(), **lon_draw(rng, pc))
        return o
    A.dev_quick = lambda ts, tag: {}      # the per-round quick check runs hj_sim99da in a new process, where the cap guard is still in place; W024 evaluates the students itself
    A._sample_real = samp; (A.WD() / 'dagger.pid').write_text(str(os.getpid())); A.log('W024 rounds %s-%s cap %g ramp %g/%g p_car %g workers %d CFG %s' % (first, last, VCAP, RA, RD, pc, nw, json.dumps(A.CFG))); A.rounds(int(first), int(last))


def two(out, wall, *drv):
    """the 2-car sets of mzK_w021 (outer: dev2 + off2) / mzK_w022 (shortcut: sc2) at node speed limit 8, on the fitted car: their plant names C3r / C4r are given the fitted plants FC / FE
    here, in memory (the W024 students command 1 / 0.96 of the plan speed, so the unfitted C3 / C4 would run them 4-9 % too fast). Report only."""
    C.PLANTS['C3'], C.PLANTS['C4'] = dict(C.PLANTS['FC']), dict(C.PLANTS['FE']); (Y.two if SC else X.two)(out, wall, *drv)


def vprof(teacher, out):
    """start-speed profile for the SAC workers: the plan speed of the teacher's race line against the centreline arc of the map"""
    V = env(); z = np.load(json.load(open(teacher))['tp']['path']); P = np.asarray(z['P'], float)[:, :2]; s = V.ARC[np.linalg.norm(V.CL[None] - P[:, None], axis=2).argmin(1)]; i = np.argsort(s, kind='stable'); s, v = s[i], np.asarray(z['v'], float)[i]
    k = np.r_[True, np.diff(s) > 0]; np.savez(out, s=s[k], v=np.minimum(v[k], VCAP)); print('VPROF %d points s %.1f-%.1f of %.1f v %.2f-%.2f' % (k.sum(), s[k][0], s[k][-1], V.TL, v[k].min(), v[k].max()))


def sac_cfg(out, tpl, base_ts, teacher, vp, hours):
    """the K9 99d recipe (A7 without its warm start, as W013) on a W024 base: speed cap and base decode range from the base model, three workers, checkpoints every 10 min"""
    import torch
    c = json.load(open(tpl)); ex = {'metadata.json': ''}; torch.jit.load(base_ts, map_location='cpu', _extra_files=ex); vb = float(json.loads(ex['metadata.json'])['max_speed'])
    for k in ('init_actor', 'init_critic'): c.pop(k, None)
    c.update(seed=301780, seed_lo=301700, seed_n=240, workers=3, hours=float(hours), ck_s=600, log_s=120, gpu_frac=.25, cap=VCAP, base_vmax=vb, combo='K9', base_ts=os.path.abspath(base_ts), teacher_json=os.path.abspath(teacher),
             vprof=os.path.abspath(vp), teacher_over={}, lon_wide_p=0., dr_wide=0.)
    json.dump(c, open(out, 'w'), indent=1); print('SAC_CFG base_vmax %g cap %g hours %g workers %d reward %s' % (vb, VCAP, c['hours'], c['workers'], json.dumps(c.get('rw'))))


def _sampler(V):
    names = sorted(FIT)

    def sample_plant(rng, pf_w=.3, tm_w=.1):
        n = names[int(rng.integers(0, len(names)))]; q = FIT[n]; u = lambda a, b: float(rng.uniform(a, b))
        pl = dict(V.PF, k=q['k'] + u(-.03, .03), b=q['b'] + u(-.01, .01), Ku=q['Ku'] + u(-.01, .01), s=S0 * G0 * u(.98, 1.02), steer_delay=1, steer_tau=u(.03, .06))
        if u(0, 1) < .25: pl['delay'] = 2
        return n, pl, dict(V.S98.lon_combo('K9'), **lon_draw(rng))
    return sample_plant


def sac_train(cfgf, out):
    """hj_sac99da.train with, in memory: the lifted cap and ramp; every episode on a fitted plant (steering N / E / C3 with a small spread, ground speed 0.96 x command +-2 %) and the fitted
    speed response (lon_draw: half of the episodes with the car's motor, half with the raised one)."""
    import hj_sac99da as M
    V = env(); M.S98C.COMBOS['K9'] = (VCAP, RA, RD)
    if V.S98.COMBOS['K9'] != (VCAP, RA, RD): raise SystemExit('[STOP] the environment uses another limits table')
    V.sample_plant = _sampler(V); M.train(json.loads(open(cfgf).read()), out)


def sac_export(ck, out, note=''):
    import hj_sac99da as M
    env(); M.S98C.COMBOS['K9'] = (VCAP, RA, RD); print(M.export(ck, out, 'W024 cap %g ramp %g/%g. %s' % (VCAP, RA, RD, note)))


if __name__ == '__main__':
    a = sys.argv[1:]
    if os.environ.get('MZK_MAP') != X.MAP: sys.exit('[STOP] MZK_MAP must be FinalIsland_20261216_out or FinalIsland_20261216_sc')
    if not a or a[0] not in ('check', 'teachers', 'jobs', 'run', 'pick', 'dagger', 'two', 'run2', 'vprof', 'sac_cfg', 'sac_train', 'sac_export'): sys.exit(__doc__)
    setup()
    if a[0] == 'run': W.run(a[1], int(a[2]), int(a[3]), [int(x) for x in a[4].split(',')], a[5])
    elif a[0] == 'run2': X.run2(*a[1:])
    else: globals()[a[0]](*a[1:])
