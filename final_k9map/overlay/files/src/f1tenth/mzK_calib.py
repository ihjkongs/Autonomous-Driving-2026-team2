"""Field-calibrated plants and restart test (final_k9map W015b, 2026-12-16 11:2x KST; sim only, nothing here is used by the node).

Why: W015 c1 (lab 11:00) ran B on R16a/R16b (the 10:3x field fits) and B hit the hairpin wall at EVERY limit, also L2.0 / L2.2,
but on the real car B cap 2 drove 5 laps with 0 contacts (12/16 10:48 bag, moving clearance p1 17.8 cm). Laptop check of six
field bags (review/field_20261216/CALIB.md):
  * the curvature fit itself holds for the cap-2 bag (k 1.18, b -0.011, Ku 0.148 refit on six bags, hard-steer measured/predicted
    1.04 on cap 2); a lateral-acceleration saturation form does not fit better (exponent -> 1);
  * the real car loses speed when steering hard: ground/command 1.03-1.06 with |u| < 0.25 but 1.00-1.02 with |u| >= 0.38
    (caps 2 and 3), while the sim plant has a constant speed scale s 1.07 -> the sim takes the hairpin 5-7 % faster than the car,
    i.e. a ~5 % larger minimum radius, at a hairpin where the car has only a few cm of margin.
So the candidate plants below vary Ku and the speed model, and match() keeps those that reproduce all three field runs
(rules fixed before any result).  The field limiter is a4 d7 (bag names), so every job here uses acc 4 / dec 7.

Plants (k, b, Ku on the PF base: steer_delay 0, steer_tau 0.04, act real):
  C1  k 1.18 b -0.011 Ku 0.148  s 1.00                    C2  same, s 1.05 + hard-steer speed loss 4.5 %
  C3  k 1.18 b -0.011 Ku 0.12   s 1.00                    C4  same, s 1.05 + loss
  C5  k 1.18 b -0.011 Ku 0.10   s 1.00                    C6  same, s 1.05 + loss
  C7  k 1.03 b +0.019 Ku 0.111  s 1.00  (= R16b with s 1.00)
  'loss': the speed command reaching the vehicle is multiplied by g(|u|) = 1 (|u| <= 0.25) ... 0.955 (|u| >= 0.40), linear between
  (LossWrap, outermost wrapper: a plant effect, the policy's own limiter state is not touched).

Restart test (field 12/16 cap 2: after s, l did nothing; laptop bag analysis review/field_20261216/CAP2_RESTART.md): the car starts
from rest at poses along the centre line (every S_STEP m, lateral offsets LATS m, heading = track tangent), B at L2.0, 8 s, with the
close-stop variants in RESTART_VARIANTS.  CloseStopS = mzK_closestop.CloseStop + the two standing-start options of the candidate node
patch (review/closestop_startstraight.patch, NOT applied):
  start_straight_v  box straight until the speed passed to the rule first reaches this value (patch default 1.0)
  start_straight_m  box straight until the rule has seen this distance (sum of speed * 0.025 s) since it was created
  locked  = progress < 1.0 m after 8 s without a collision (the field symptom);  'off' (no stop) tells whether a lock was protective.

CLI (cwd src/f1tenth, env MZK_MAP set):
  python mzK_calib.py jobs_calib OUT.json 'B=TS'                       part A: plants C1-C7 x limits 2.0,2.2,2.5,3.0,5.0, sc none
  python mzK_calib.py run OUT.json WORKERS LAPS SEEDS JOBS.json        (parts A and B; same result format as mzK_steercap)
  python mzK_calib.py match OUT_TXT RESULTS.json                       CALIB_MATCH / CALIB_FALLBACK / CALIB_NONE (+ OUT_TXT.plants.json)
  python mzK_calib.py jobs_field OUT.json PLANTS.json 'B=TS'           part B on the matched plants (or exits 3 when there are none)
  python mzK_calib.py pick OUT_TXT RESULTS.json PLANTS.json            FIELD_PICK_NOCODE / FIELD_PICK_SC
  python mzK_calib.py jobs_restart OUT.json 'B=TS'                     part C
  python mzK_calib.py run_restart OUT.json WORKERS SEED JOBS.json
  python mzK_calib.py restart_table OUT_TXT RESULTS.json
W016 (real-plant DAgger from B, tools/w016_real.sh):
  python mzK_calib.py teacher_real OUTDIR BASE_TEACHER.json PLANTS.json   T_R0..T_R2 (plan_plant = conservative matched plant, Ku + 0/.03/.06)
  python mzK_calib.py plant_dr PLANTS.json                               CFG plant_dr JSON (see plant_dr_for)
  python mzK_calib.py jobs_eval OUT.json PLANTS.json LIMITS 'NAME=TS|teacher:T.json' ...
  python mzK_calib.py tcheck OUT_TXT RESULTS.json PLANTS.json            TCHOICE
  python mzK_calib.py rpick OUT_TXT RESULTS.json PLANTS.json W015b_res_AB.json   RPICK
"""
import json, math, os, sys, time, traceback

import numpy as np

import mzK_steercap as SC

BASE = dict(k=1.18, b=-0.011)
PLANTS = {'C1': dict(BASE, Ku=0.148, s=1.00), 'C2': dict(BASE, Ku=0.148, s=1.05, loss=0.955),
          'C3': dict(BASE, Ku=0.12, s=1.00), 'C4': dict(BASE, Ku=0.12, s=1.05, loss=0.955),
          'C5': dict(BASE, Ku=0.10, s=1.00), 'C6': dict(BASE, Ku=0.10, s=1.05, loss=0.955),
          'C7': dict(k=1.03, b=0.019, Ku=0.111, s=1.00)}
LOSS_U = (0.25, 0.40)
CALIB_LIMITS = (2.0, 2.2, 2.5, 3.0, 5.0)
FIELD_NONE = (2.0, 2.2, 2.4, 2.6)
FIELD_SC_LIMITS = (3.0, 4.0, 5.0)
FIELD_SC = ('sc16', 'sc18', 'sc20', 'sc18n', 'sc20n')
ACC, DEC = 4.0, 7.0
MINCLR_CM = 3.0
RESTART_VARIANTS = {'off': None, 'cs0': {}, 'ssv10': dict(start_straight_v=1.0), 'ssm05': dict(start_straight_m=0.5),
                    'ssm10': dict(start_straight_m=1.0)}
S_STEP = 1.0
LATS = (-0.2, 0.0, 0.2)
RESTART_PLANT = 'C1'
RESTART_LIMIT = 2.0
RESTART_STEPS = 320          # 8 s


def plant(pn):
    import mzK_opp as O
    q = dict(PLANTS[pn]); loss = q.pop('loss', None)
    return dict(O.H.GATE['PF'], **q), loss


def pol_field(spec, limit):
    import mzK_opp as O
    if spec.startswith('teacher:'):      # W016: privileged teacher as the driver (as mzK_opp._mk)
        p = O.S98.pol_combo('K9', 'PF', None); p.pop('model'); p.update(driver='teacher', tp=json.load(open(spec[8:]))['tp'], follow={})
    else: p = O.S98.pol_combo('K9', 'PF', spec)
    p['limit'] = float(limit); p['acc'] = ACC; p['dec'] = DEC
    p['lon'] = dict(p['lon'], acceleration=ACC, deceleration=DEC, command_acceleration=ACC, command_deceleration=DEC)
    return p


class LossWrap:
    """plant speed loss when steering hard: the command reaching the vehicle is multiplied by g(|steer|)."""
    def __init__(self, P, g_hard, u_lo=LOSS_U[0], u_hi=LOSS_U[1]):
        self.__dict__.update(P=P, g_hard=float(g_hard), u_lo=float(u_lo), u_hi=float(u_hi))

    def __getattr__(self, k):
        return getattr(self.__dict__['P'], k)

    def g(self, steer):
        a = abs(float(steer))
        if a <= self.u_lo: return 1.0
        if a >= self.u_hi: return self.g_hard
        return 1.0 + (self.g_hard - 1.0) * (a - self.u_lo) / (self.u_hi - self.u_lo)

    def bind(self, core, ctx):
        self.P.bind(core, ctx)

    def __call__(self, obs, vin, raw, ctx):
        steer, sp = self.P(obs, vin, raw, ctx)
        return steer, sp * self.g(steer)


def _closestop_base():
    import mzK_closestop as CSM
    return getattr(CSM, '_CloseStopBase', CSM.CloseStop)


def make_closestop_s():
    """CloseStopS: mzK_closestop.CloseStop + start_straight_v / start_straight_m (defaults 0 = the base rule exactly)."""
    Base = _closestop_base()

    class CloseStopS(Base):
        def __init__(self, start_straight_v=0., start_straight_m=0., frame_dt=0.025, **over):
            super().__init__(**over)
            self.ssv = float(start_straight_v); self.ssm = float(start_straight_m); self.frame_dt = float(frame_dt)
            self.rolled = False; self.dist = 0.

        def straight(self):
            return (self.ssv > 0 and not self.rolled) or (self.ssm > 0 and self.dist < self.ssm)

        def update(self, scan, v_prev, steer=0.):
            p = self.p; self.sh.append(float(steer)); del self.sh[:-int(p['steer_avg'])]
            if self.ssv > 0 and v_prev >= self.ssv: self.rolled = True
            self.dist += max(0., float(v_prev)) * self.frame_dt
            hit = self.hits(scan, 0. if self.straight() else float(np.mean(self.sh))) >= p['min_beams']
            self.run = self.run + 1 if hit else 0
            if self.active:
                self.clear = 0 if hit else self.clear + 1
                if self.clear >= p['release']: self.active = False
            elif self.run >= p['frames'] and v_prev <= p['vmax']:
                self.active = True; self.clear = 0; self.n_engage += 1
            self.n_frames += int(self.active)
            return self.active
    return CloseStopS


def _labels(pn, dn, lim, sc):
    return '%s|%s@L%s@%s|none' % (pn, dn, lim, sc)


def mkjobs_calib(out, drivers, plants=tuple(PLANTS), limits=CALIB_LIMITS):
    J = []
    for dn, spec in drivers:
        for pn in plants:
            pl, loss = plant(pn)
            for lim in limits:
                J.append(dict(label=_labels(pn, dn, lim, 'none'), plant=pl, loss=loss, pol=pol_field(spec, lim), sc=None))
    json.dump(J, open(out, 'w'), indent=1); print(len(J), 'jobs', list(plants), list(limits), [d for d, _ in drivers], 'acc/dec', ACC, DEC)


def mkjobs_field(out, plants_json, drivers):
    pl_names = json.load(open(plants_json))['plants']
    if not pl_names:
        print('NO_PLANTS (CALIB_NONE): part B skipped'); sys.exit(3)
    J = []
    for dn, spec in drivers:
        for pn in pl_names:
            pl, loss = plant(pn)
            for lim in FIELD_NONE:
                J.append(dict(label=_labels(pn, dn, lim, 'none'), plant=pl, loss=loss, pol=pol_field(spec, lim), sc=None))
            for lim in FIELD_SC_LIMITS:
                for sc in FIELD_SC:
                    J.append(dict(label=_labels(pn, dn, lim, sc), plant=pl, loss=loss, pol=pol_field(spec, lim), sc=SC.VARIANTS[sc]))
    json.dump(J, open(out, 'w'), indent=1); print(len(J), 'jobs', pl_names, 'none', list(FIELD_NONE), 'sc', list(FIELD_SC), list(FIELD_SC_LIMITS))


def job(a):
    label, pl, loss, pol, seed, laps, sc = a
    try:
        import mzK_opp as O
        P = O.P98F(dict(pol, seed=seed)); W = SC.CapWrap(P, sc) if sc is not None else P
        W2 = LossWrap(W, loss) if loss else W
        kw = dict(O.H.S.REAL); kw.update(pl); kw.setdefault('cap', max(6., float(pol.get('limit', 6.))))
        r, _ = O.drive_opp(seed, W2, opp=None, stop=None, laps=laps, max_steps=int(laps * 2600 + 2000), **kw)
        r.update(label=label, plant=dict(pl, loss=loss), pol={k: v for k, v in pol.items() if k != 'tp'}, **O.H.S.metrics(P.log))
        Lg = np.array(P.log)
        if len(Lg): r['v_p95'] = round(float(np.percentile(Lg[:, 5], 95)), 2)
        if sc is not None: r.update(sc=sc, n_sc=W.g.n_engage, t_sc=round(W.n_cap * .025, 1))
        return r
    except Exception: return dict(label=label, seed=seed, outcome='error', tb=traceback.format_exc())


def run(jobs, workers, laps, seeds):
    from multiprocessing import get_context
    J = [(j['label'], j['plant'], j.get('loss'), j['pol'], s, laps, j.get('sc')) for j in jobs for s in seeds]
    with get_context('fork').Pool(workers, maxtasksperchild=4) as pool: return list(pool.imap_unordered(job, J))


def _by(R):
    D = {}
    for r in R:
        pn, dn, _ = r['label'].split('|'); D.setdefault(pn, {}).setdefault(dn, []).append(r)
    return D


def _mc(rr):
    return min(float(r.get('min_clearance_m') or 0.) for r in rr) * 100


def match(outf, resf, driver='B'):
    """Rules fixed 2026-12-16 11:2x KST before any W015b result. Field 12/16 (B, a4 d7): cap 2 -> 5 laps, 0 contacts; cap 3 -> 5 laps
    but the front corners touched the hairpin hose 13 times; cap 5 -> crash and stop.  Per plant (error runs ignored, 3 seeds):
      a) B@L2.0: every run complete and min clearance >= 3 cm
      b) B@L3.0: at least 2 runs with a collision or min clearance < 3 cm
      c) B@L5.0: at least 2 runs with a collision
    CALIB_MATCH = plants with a), b), c).  When none: CALIB_FALLBACK = plants with a) and the most L3.0 runs failing b)'s test
    (the least optimistic plants that still reproduce the clean cap-2 run).  When no plant has a): CALIB_NONE (part B skipped)."""
    D = _by(json.load(open(resf))['results']); out = []; okA = {}; nb = {}; full = []
    for pn in sorted(D):
        g = lambda lim: [r for r in D[pn].get('%s@L%s@none' % (driver, lim), []) if r['outcome'] != 'error']
        r2, r3, r5 = g(2.0), g(3.0), g(5.0)
        a = bool(r2) and all(r['outcome'] == 'complete' for r in r2) and _mc(r2) >= MINCLR_CM
        b3 = sum(r['outcome'] == 'collision' or float(r.get('min_clearance_m') or 0.) * 100 < MINCLR_CM for r in r3)
        c5 = sum(r['outcome'] == 'collision' for r in r5)
        okA[pn] = a; nb[pn] = b3
        if a and b3 >= 2 and c5 >= 2: full.append(pn)
        row = []
        for lim in CALIB_LIMITS:
            rr = g(lim); comp = [r for r in rr if r['outcome'] == 'complete']; lp = [x for r in comp for x in r.get('lap_times_s', [])[1:]]
            row.append('L%s %d/%d %s %s' % (lim, len(comp), len(rr), ('%.1fcm' % _mc(rr)) if rr else '-', ('%.2fs' % np.median(lp)) if lp else '-'))
        out.append('PLANT %s %s | a %s b %d/%d c %d/%d | %s' % (pn, json.dumps(PLANTS.get(pn), sort_keys=True), a, b3, len(r3), c5, len(r5), ' ; '.join(row)))
    if full: tag, chosen = 'CALIB_MATCH', full
    elif any(okA.values()):
        m = max(nb[p] for p in okA if okA[p]); tag, chosen = 'CALIB_FALLBACK', [p for p in sorted(okA) if okA[p] and nb[p] == m]
    else: tag, chosen = 'CALIB_NONE', []
    out.append('%s %s' % (tag, ' '.join(chosen) or '-'))
    txt = '\n'.join(out); open(outf, 'w').write(txt + '\n'); print(txt)
    json.dump(dict(tag=tag, plants=chosen), open(outf + '.plants.json', 'w'))


def pick(outf, resf, plants_json, driver='B'):
    """Rules fixed 2026-12-16 11:2x KST before any W015b result. A (limit, sc) qualifies when on EVERY plant in PLANTS.json all runs
    complete (5 laps), error 0 and min clearance >= 3 cm; ranked by the slower of the per-plant median laps (laps 2..). FIELD_PICK_NOCODE
    = sc 'none' (only the --speed limit changes on the car), FIELD_PICK_SC = steer-cap variants (needs the node patch, separate approval).
    Each line lists up to three, fastest first, with the per-plant min clearance."""
    pl = json.load(open(plants_json))['plants']; D = _by(json.load(open(resf))['results']); cand = []
    labels = sorted({dn for pn in pl for dn in D.get(pn, {}) if dn.startswith(driver + '@')})
    for dn in labels:
        laps = []; mcs = []; ok = True
        for pn in pl:
            rr = D.get(pn, {}).get(dn, [])
            if not rr or any(r['outcome'] != 'complete' for r in rr) or _mc(rr) < MINCLR_CM: ok = False; break
            lp = [x for r in rr for x in r.get('lap_times_s', [])[1:]]
            if not lp: ok = False; break
            laps.append(float(np.median(lp))); mcs.append(_mc(rr))
        if ok: cand.append((max(laps), dn, laps, mcs))
    cand.sort(); out = ['PLANTS %s' % ' '.join(pl)]
    for grp, f in (('NOCODE', lambda d: d.endswith('@none')), ('SC', lambda d: not d.endswith('@none'))):
        c = [x for x in cand if f(x[1])]
        out.append('FIELD_PICK_%s %s' % (grp, ' '.join('%s(%.2f s; minclr %s cm)' % (d, m, '/'.join('%.1f' % x for x in mc)) for m, d, l, mc in c[:3]) or 'none'))
    out.append('QUALIFIED %d of %d' % (len(cand), len(labels)))
    txt = '\n'.join(out); open(outf, 'w').write(txt + '\n'); print(txt)


def mkjobs_restart(out, drivers):
    import mzK_opp as O
    closed, arc = O._closed(); L = float(arc[-1]); J = []
    pl, loss = plant(RESTART_PLANT)
    for dn, spec in drivers:
        pol = pol_field(spec, RESTART_LIMIT)
        for vn, st in RESTART_VARIANTS.items():
            for s0 in np.arange(0., L - 1e-6, S_STEP):
                for lat in LATS:
                    J.append(dict(label='%s|%s@L%s|%s' % (RESTART_PLANT, dn, RESTART_LIMIT, vn), plant=pl, loss=loss, pol=pol, stop=st,
                                  s0=round(float(s0), 2), lat=float(lat)))
    json.dump(J, open(out, 'w'), indent=1); print(len(J), 'jobs', list(RESTART_VARIANTS), 'poses', len(J) // max(1, len(RESTART_VARIANTS) * len(drivers)), 'track', round(L, 1))


def job_restart(a):
    label, pl, loss, pol, stop, s0, lat, seed = a
    try:
        import mzK_opp as O
        import mzK_closestop as CSM
        if not hasattr(CSM, '_CloseStopBase'): CSM._CloseStopBase = CSM.CloseStop
        CSM.CloseStop = make_closestop_s()            # this worker only; defaults 0 = the base rule
        closed, arc = O._closed()
        P = O.P98F(dict(pol, seed=seed)); W = LossWrap(P, loss) if loss else P
        kw = dict(O.H.S.REAL); kw.update(pl); kw.setdefault('cap', max(6., float(pol.get('limit', 6.))))
        r, _ = O.drive_opp(seed, W, opp=None, stop=(dict(stop) if stop is not None else None), laps=1, max_steps=RESTART_STEPS,
                           start_pose=lambda p: np.array(O._place(closed, arc, s0, lat)), **kw)
        r.update(label=label, s0=s0, lat=lat, stop=stop)
        r['locked'] = bool(r['outcome'] != 'collision' and r['progress_m'] < 1.0)
        return r
    except Exception: return dict(label=label, s0=s0, lat=lat, seed=seed, outcome='error', tb=traceback.format_exc())


def run_restart(jobs, workers, seed):
    from multiprocessing import get_context
    J = [(j['label'], j['plant'], j.get('loss'), j['pol'], j['stop'], j['s0'], j['lat'], seed) for j in jobs]
    with get_context('fork').Pool(workers, maxtasksperchild=8) as pool: return list(pool.imap_unordered(job_restart, J))


def restart_table(outf, resf):
    """per variant: poses, errors, collisions within 8 s, locked (progress < 1 m, no collision), engaged at all, and for locked poses
    whether 'off' (no stop) collided there (protective lock) or drove >= 1 m clean (false lock). RESTART_BEST = the variant with
    the fewest false locks among those whose collisions do not exceed cs0's; ties -> fewer locks, then the order in RESTART_VARIANTS."""
    R = json.load(open(resf))['results']; V = {}
    for r in R: V.setdefault(r['label'].split('|')[2], {})[(r['s0'], r['lat'])] = r
    off = V.get('off', {}); out = []; score = []
    for vn in RESTART_VARIANTS:
        rr = V.get(vn, {})
        if not rr: continue
        err = sum(r['outcome'] == 'error' for r in rr.values()); col = sum(r['outcome'] == 'collision' for r in rr.values())
        lk = [k for k, r in rr.items() if r.get('locked')]; eng = sum(int(r.get('n_stop', 0) > 0) for r in rr.values())
        prot = [k for k in lk if off.get(k, {}).get('outcome') == 'collision']
        false = [k for k in lk if off.get(k, {}).get('outcome') not in ('collision', 'error', None) and off[k]['progress_m'] >= 1.0]
        out.append('VARIANT %-6s poses %d err %d collision %d locked %d (protective %d, false %d) engaged %d  false_at %s' % (
            vn, len(rr), err, col, len(lk), len(prot), len(false), eng, sorted(false)[:12]))
        if vn != 'off': score.append((len(false), len(lk), list(RESTART_VARIANTS).index(vn), vn, col))
    c0 = next((x[4] for x in score if x[3] == 'cs0'), None)
    ok = sorted(x for x in score if c0 is None or x[4] <= c0)
    out.append('RESTART_BEST %s' % (ok[0][3] if ok else 'none'))
    txt = '\n'.join(out); open(outf, 'w').write(txt + '\n'); print(txt)


# ---------------------------------------------------------------- W016 (real-plant DAgger from B), rules fixed 2026-12-16 11:4x KST
TEACHER_DKU = (0.0, 0.03, 0.06)          # T_R0 / T_R1 / T_R2: plan Ku = conservative matched plant's Ku + this
EVAL_LIMITS = (8.0, 5.0, 3.0)
RPICK_GAIN = 0.97                        # a new model must be >= 3 % faster than B's best field setting on the matched plants


def _kmax(q, v=2.5):
    return math.tan(q['k'] * .48 + q['b']) / (1 + q['Ku'] * v * v)


def teacher_real(outdir, base_json, plants_json):
    """T_R0..T_R2 = base teacher tp (B's teacher W005c T_out) with plan_plant = (k, b, Ku + dKu) of the most conservative matched plant
    (smallest full-lock curvature at 2.5 m/s). Everything else (path, vmax 6, gamma, fdec, facc ...) stays."""
    pl = json.load(open(plants_json))['plants']
    if not pl: print('NO_PLANTS'); sys.exit(3)
    q = min((PLANTS[p] for p in pl), key=_kmax); base = json.load(open(base_json)); os.makedirs(outdir, exist_ok=True)
    for i, dku in enumerate(TEACHER_DKU):
        tp = dict(base['tp'], plan_plant=dict(k=q['k'], b=q['b'], Ku=round(q['Ku'] + dku, 4)))
        json.dump(dict(name='T_R%d = %s with plan_plant %s (W016)' % (i, base.get('name', '?').split(' ')[0], tp['plan_plant']), combo='K9', tp=tp),
                  open(os.path.join(outdir, 'T_R%d.json' % i), 'w'), indent=1)
        print('TEACHER T_R%d plan_plant %s vmax %s' % (i, json.dumps(tp['plan_plant'], sort_keys=True), tp.get('vmax')))


def plant_dr_for(plants_json):
    """W016 DAgger plant randomisation (mzK_dagger CFG plant_dr) around the matched plants: k [min - .07, max + .07], Ku [min - .03,
    max + .03] clipped to [.07, .18], b [-.03, .02], s [1.00, 1.07], steer_tau [.03, .07], p_delay .3, hard-steer loss [.94, 1.0]
    with probability .7 (field: ground/command 1.00-1.02 when steering hard vs 1.03-1.06 straight)."""
    pl = json.load(open(plants_json))['plants']
    if not pl: print('NO_PLANTS'); sys.exit(3)
    ks = [PLANTS[p]['k'] for p in pl]; kus = [PLANTS[p]['Ku'] for p in pl]
    dr = dict(k=[round(min(ks) - .07, 3), round(max(ks) + .07, 3)], Ku=[round(max(.07, min(kus) - .03), 3), round(min(.18, max(kus) + .03), 3)],
              b=[-.03, .02], s=[1.00, 1.07], steer_tau=[.03, .07], p_delay=.3, loss=[.94, 1.0], p_loss=.7)
    print(json.dumps(dr, sort_keys=True)); return dr


def mkjobs_eval(out, plants_json, limits, drivers):
    pl_names = json.load(open(plants_json))['plants']
    if not pl_names: print('NO_PLANTS'); sys.exit(3)
    J = []
    for dn, spec in drivers:
        for pn in pl_names:
            pq, loss = plant(pn)
            for lim in limits:
                J.append(dict(label=_labels(pn, dn, lim, 'none'), plant=pq, loss=loss, pol=pol_field(spec, lim), sc=None))
    json.dump(J, open(out, 'w'), indent=1); print(len(J), 'jobs', pl_names, list(limits), [d for d, _ in drivers])


def _qual(D, pl, dn):
    laps = []; mcs = []
    for pn in pl:
        rr = [r for r in D.get(pn, {}).get(dn, [])]
        if not rr or any(r['outcome'] != 'complete' for r in rr) or _mc(rr) < MINCLR_CM: return None
        lp = [x for r in rr for x in r.get('lap_times_s', [])[1:]]
        if not lp: return None
        laps.append(float(np.median(lp))); mcs.append(_mc(rr))
    return max(laps), laps, mcs


def tcheck(outf, resf, plants_json):
    """teacher T_Rk passes when on every matched plant all runs (5 laps, 3 seeds, limit 8) complete with min clearance >= 3 cm.
    TCHOICE = the first passing in the order T_R0, T_R1, T_R2 (least conservative first); none -> TCHOICE none."""
    pl = json.load(open(plants_json))['plants']; D = _by(json.load(open(resf))['results']); out = []; ch = None
    for i in range(len(TEACHER_DKU)):
        dn = 'T_R%d@L8.0@none' % i; q = _qual(D, pl, dn)
        rows = [(pn, [(r['outcome'], round(float(r.get('min_clearance_m') or 0.) * 100, 1), (r.get('cloc') or {}).get('s')) for r in D.get(pn, {}).get(dn, [])]) for pn in pl]
        out.append('TEACHER T_R%d %s %s' % (i, 'pass lap %.2f minclr %s' % (q[0], '/'.join('%.1f' % x for x in q[2])) if q else 'fail', rows))
        if q and ch is None: ch = 'T_R%d' % i
    out.append('TCHOICE %s' % (ch or 'none'))
    txt = '\n'.join(out); open(outf, 'w').write(txt + '\n'); print(txt)


def rpick(outf, resf, plants_json, ref_resf, driver_ref='B'):
    """W016 pick (fixed 2026-12-16 11:4x KST before any W016 result). REF = B's best qualified setting in W015b (ref_resf = W015b
    res_AB.json, sc 'none' only, the same qualification: every matched plant, all runs complete, min clearance >= 3 cm; ranked by the
    slower per-plant median lap). A (candidate, limit) qualifies on the same rule; RPICK = the fastest qualified with lap <=
    RPICK_GAIN x REF lap (none when REF is missing: then RPICK = fastest qualified, flagged no_ref)."""
    pl = json.load(open(plants_json))['plants']
    Dr = _by(json.load(open(ref_resf))['results']) if ref_resf and os.path.exists(ref_resf) else {}
    refs = sorted((q[0], dn) for dn in {d for p in pl for d in Dr.get(p, {})} if dn.startswith(driver_ref + '@') and dn.endswith('@none')
                  for q in [_qual(Dr, pl, dn)] if q)
    D = _by(json.load(open(resf))['results']); out = ['PLANTS %s' % ' '.join(pl), 'REF %s' % ('%s %.2f' % (refs[0][1], refs[0][0]) if refs else 'none')]
    cand = []
    for dn in sorted({d for p in pl for d in D.get(p, {})}):
        q = _qual(D, pl, dn)
        if q: cand.append((q[0], dn, q[2]))
        out.append('CAND %-22s %s' % (dn, ('qualified lap %.2f minclr %s' % (q[0], '/'.join('%.1f' % x for x in q[2]))) if q else 'not qualified'))
    cand.sort(); lim = refs[0][0] * RPICK_GAIN if refs else None
    ok = [c for c in cand if not c[1].startswith(driver_ref + '@') and (lim is None or c[0] <= lim)]
    out.append('RPICK %s' % (('%s %.2f%s' % (ok[0][1], ok[0][0], '' if refs else ' no_ref')) if ok else 'none'))
    txt = '\n'.join(out); open(outf, 'w').write(txt + '\n'); print(txt)


def _drivers(args):
    return [tuple(a.split('=', 1)) for a in args if '=' in a]


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'jobs_calib': mkjobs_calib(sys.argv[2], _drivers(sys.argv[3:]))
    elif cmd == 'jobs_field': mkjobs_field(sys.argv[2], sys.argv[3], _drivers(sys.argv[4:]))
    elif cmd == 'jobs_restart': mkjobs_restart(sys.argv[2], _drivers(sys.argv[3:]))
    elif cmd == 'run':
        out, workers, laps, seeds, jf = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), [int(s) for s in sys.argv[5].split(',')], sys.argv[6]
        t0 = time.time(); res = run(json.load(open(jf)), workers, laps, seeds)
        json.dump(dict(results=res), open(out, 'w'), indent=1, default=str)
        print('done', len(res), 'runs', round(time.time() - t0, 1), 's', 'errors', sum(r['outcome'] == 'error' for r in res))
        for r in res:
            if r['outcome'] == 'error': print(r['label'], r['tb'][-600:])
    elif cmd == 'run_restart':
        out, workers, seed, jf = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
        t0 = time.time(); res = run_restart(json.load(open(jf)), workers, seed)
        json.dump(dict(results=res), open(out, 'w'), indent=1, default=str)
        print('done', len(res), 'runs', round(time.time() - t0, 1), 's', 'errors', sum(r['outcome'] == 'error' for r in res))
        for r in res[:3]:
            if r['outcome'] == 'error': print(r['label'], r['tb'][-600:])
    elif cmd == 'match': match(sys.argv[2], sys.argv[3])
    elif cmd == 'pick': pick(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == 'table': SC.table(sys.argv[2], sys.argv[3])
    elif cmd == 'restart_table': restart_table(sys.argv[2], sys.argv[3])
    elif cmd == 'plant_dr': plant_dr_for(sys.argv[2])
    elif cmd == 'teacher_real': teacher_real(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == 'jobs_eval': mkjobs_eval(sys.argv[2], sys.argv[3], [float(x) for x in sys.argv[4].split(',')], _drivers(sys.argv[5:]))
    elif cmd == 'tcheck': tcheck(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == 'rpick': rpick(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5] if len(sys.argv) > 5 else None)
    else: sys.exit(__doc__)
