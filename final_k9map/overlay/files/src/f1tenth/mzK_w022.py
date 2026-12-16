"""W022 (final_k9map, 2026-12-16; sim only, nothing here is used by the node): the SHORTCUT policy again, with more room at the channel.
W020's students drove every lap but came within 1.2 cm of the wall at the channel exit (s 9.2) and its teachers within 1-4 cm at s 3.3 / 8.5. Changes: race lines with 13-16 cm
planned margin, a slower plan only between s 2 and 11 (planning zones of mzK_w021), the measured speed response of the car (mzK_w021.LON) in training and evaluation, node limits
8/4/7 in training, start from W020 S_r8 (it already takes the shortcut). Helpers and the DAgger wrapper are those of mzK_w021 / mzK_w020 with the shortcut map put in.

CLI (cwd src/f1tenth, env MZK_MAP=FinalIsland_20261216_sc):
  teachers OUTDIR | jobs / run / rank / dagger / run2 as mzK_w021 | tpick OUT.txt RES.json | solo OUT.txt RES.json N | two OUT.json WALL NAME=SPEC ... | pick OUT.txt SOLO_RES.json TWO_RES.json
Rules were fixed before any W022 result.
"""
import json, os, sys

import numpy as np

import mzK_w021 as X

W, C = X.W, X.C
MAP = 'FinalIsland_20261216_sc'
X.MAP = W.MAP = MAP
X.WALLS = W.WALLS = {'n': MAP, 'd': MAP + '_d', 'e': MAP + '_e'}
W.ZONES = {'mouth': (4.4, 6.6), 'chan': (6.6, 8.6), 'exit': (8.6, 10.8), 'hp': (25., 34.)}
LINES = 'ABCDFG'            # installation/maps/<MAP>/w022_<X>.npz, made on the laptop: planned margins 0.13 0.13 0.15 0.15 0.16 0.11 m, plan Ku 0.135 0.15 0.135 0.15 0.15 0.15, acc 4 / dec 5
CHAN = (.15, .19, .24)      # planning Ku between s 2 and 11 (channel mouth, channel, exit): a larger value = slower
REST = (.135, .15)          # planning Ku elsewhere
TEACH_CLR, SOLO_CLR, MID_CLR = 7., 5., 3.      # cm
CORE, MID = ('C3', 'C4', 'C3r', 'C4r'), ('M1r', 'M2r')
MOVING = ('pp2', 'pp3', 'pp45', 'oL28', 'oR28', 'm28', 'm35', 'm45', 'm50')


def teachers(outdir):
    L = 'installation/maps/%s/w022_%s.npz'; X.teachers(outdir, *['%s%d%d=%s,2,1.667,%g,7.5,z2:11:%g' % (l, i, j, L % (MAP, l), q, c) for l in LINES for i, c in enumerate(CHAN) for j, q in enumerate(REST)])


def _score(resf, core):
    """per driver: every run complete, core clearance >= core cm, M1r / M2r clearance >= MID_CLR; score = mean of the median laps on C3r and C4r."""
    D = W._by(resf); S = {}
    for dn in D:
        G = {}
        for (p, w), rr in D[dn].items(): G.setdefault(p, []).extend(rr)
        R = {p: W._row(v) for p, v in G.items()}; k = [p for p in CORE if p in R]; lp = [R[p]['lap'] for p in ('C3r', 'C4r') if R.get(p) and R[p]['lap']]
        S[dn.split('@')[0]] = dict(core=all(R[p]['ok'] == R[p]['n'] for p in k), done=all(r['ok'] == r['n'] for r in R.values()), clr=min(R[p]['clr'] for p in k), mid=min([R[p]['clr'] for p in MID if p in R] or [99.]), score=float(np.mean(lp)) if len(lp) == 2 else 99., R=R)
    for v in S.values(): v['ok'] = v['done'] and v['clr'] >= core and v['mid'] >= MID_CLR
    return S


def _lines(S): return ['%-9s %-4s score %.2f clr %.1f mid %.1f | ' % (k, 'pass' if v['ok'] else 'fail', v['score'], v['clr'], v['mid']) + ' '.join('%s %d/%d %s clr %.1f st%d' % (p, r['ok'], r['n'], '%.2f' % r['lap'] if r['lap'] else '-', r['clr'], r['stops']) for p, r in sorted(v['R'].items())) for k, v in sorted(S.items(), key=lambda x: (not x[1]['ok'], x[1]['score']))]


def tpick(outf, resf):
    """TCHOICE: the fastest passing teacher (TEACH_CLR); if none passes, the one with the largest core clearance among those complete on C3, C4, C3r, C4r (RELAXED); else none."""
    S = _score(resf, TEACH_CLR); o = _lines(S); c = [(v['score'], k) for k, v in S.items() if v['ok']]; alt = [(-v['clr'], k) for k, v in S.items() if v['core']]
    o.append('TCHOICE ' + (min(c)[1] if c else min(alt)[1] + ' RELAXED' if alt else 'none')); open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o[:12] + o[-1:]))


def solo(outf, resf, n='3'):
    """a student passes at limit 8 when every run on C3, C4, C3r, C4r, M1r, M2r x three wall sets is complete, clearance >= 5 cm on C3..C4r and >= 3 cm on M1r, M2r. TWO = the N fastest passing
    ones; when nobody passes, TWO holds the one with the largest core clearance that completes every core run, marked CLOSEST (it gets the 2-car runs, but is not a pick)."""
    S = _score(resf, SOLO_CLR); o = ['SOLO ' + l for l in _lines(S)]; c = [k for k, v in sorted(S.items(), key=lambda x: x[1]['score']) if v['ok']][:int(n)]; alt = [(-v['clr'], k) for k, v in S.items() if v['core']]
    o.append('TWO ' + ' '.join(c) if c else 'TWO %s CLOSEST' % min(alt)[1] if alt else 'TWO'); open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))


def two(out, wall, *drv):
    """set sc2 (lead cars on the shortcut and on the outer route) on the measured car C3r, C4r, node close-range stop FOV 50."""
    import mzK_opp as O
    J = []
    for dn, spec in C._drivers(list(drv)):
        for pn in ('C3r', 'C4r'):
            q, loss = C.plant(pn[:2]); p = dict(C.pol_field(spec, 8.), map=W.WALLS[wall]); p['lon'] = dict(p['lon'], **X.LON)
            for sn, o in O.SETS['sc2']: J.append(dict(label='%s|%s|%s' % (pn, dn, sn), plant=q, loss=loss, pol=p, opp=dict(o, shape='ta') if o else None, stop=X.STOP2))
    json.dump(J, open(out, 'w'), indent=1); print(len(J), '2-car jobs')


def pick(outf, solof, twof):
    """PICK = the best solo score among the solo-passing students with at most 2 incomplete runs out of 36 with a moving lead car (sg3a, which stands 3 s, is reported only)."""
    S = _score(solof, SOLO_CLR); T = {}; o = []
    for r in json.load(open(twof))['results']:
        pn, dn, sn = r['label'].split('|'); g = 'none' if sn == 'none' else 'move' if sn in MOVING else 'stand'; d = T.setdefault(dn, {}).setdefault(g, dict(n=0, bad=0, contact=0, lap=[], at=[]))
        d['n'] += 1; d['contact'] += bool(r.get('contact'))
        if r['outcome'] == 'complete': d['lap'] += r['lap_times_s'][1:]
        else: d['bad'] += 1; d['at'].append('%s/%s:%s' % (pn, sn, (r.get('cloc') or {}).get('s')))
    for k in sorted(T): o.append('TWO %-9s ' % k + ' | '.join('%s incomplete %d/%d contact %d%s %s' % (g, d['bad'], d['n'], d['contact'], ' lap %.2f' % np.median(d['lap']) if d['lap'] else '', ','.join(d['at'][:8])) for g, d in sorted(T[k].items())))
    c = [(S[k]['score'], k) for k in T if S[k]['ok'] and T[k]['move']['bad'] <= 2]; o.append('PICK %s' % (min(c)[1] if c else 'none')); open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))


if __name__ == '__main__':
    a = sys.argv[1:]
    if os.environ.get('MZK_MAP') != MAP: sys.exit('[STOP] MZK_MAP must be ' + MAP)
    if not a: sys.exit(__doc__)
    X.patch()
    if a[0] == 'run': W.run(a[1], int(a[2]), int(a[3]), [int(x) for x in a[4].split(',')], a[5])
    elif a[0] in ('jobs', 'rank', 'dagger', 'run2'): getattr(X, a[0])(*a[1:])
    elif a[0] in ('teachers', 'tpick', 'solo', 'two', 'pick'): globals()[a[0]](*a[1:])
    else: sys.exit(__doc__)
