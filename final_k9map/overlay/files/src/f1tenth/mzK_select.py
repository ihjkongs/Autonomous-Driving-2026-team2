"""mzK student selection (final_k9map; rules fixed in the W005a / W005b orders before any result). cwd src/f1tenth.

  python mzK_select.py osc DEV_BASE.jsonl OUT.json [LABEL=X9]
        straight-line oscillation limits from the X9 row of a dev D1 file: hp_rms x 1.5, sign_rate x 1.5 (99d osc_limit rule)
  python mzK_select.py cands ROUNDS.json N
        label=ts pairs (one per line) of the latest N rounds (round >= 3) whose per-round quick dev (PF, TM, PC x 2 seeds x 3 laps)
        completed everything
  python mzK_select.py choose OUT.json OSC.json D1.jsonl [D2TM6.jsonl ...]
        qualify D1: 3/3, clearance >= 4.0 cm (min of harness and swept audit), audit ok, hp_rms <= limit, sign_rate <= limit
        rank: D1 lap ascending (two laps within 0.02 s: the later round first)
        final: first ranked candidate with D2 >= 7/8 and TM6 >= 5/6 (audit failures count as not complete, hj_dev99da rule);
        without D2/TM6 files only the D1 ranking is written (stage 'd1').
  python mzK_select.py judge OUT.json OSC.json JUDGE.jsonl [...]     (W007, rule fixed 2026-12-15 23:59 KST = PLAN 4 judge row)
        G1: D1 (PF 10 laps x 309901-05) 5/5, clearance >= 4.0 cm (min of harness and swept audit), audit ok
        G2: D2 (8 plants x 309911-13 x 10 laps) >= 21/24 complete (= 7/8; audit failures count as not complete)
        TM: TM6 (309921-26 x 3 laps) >= 5/6;  passed = G1 and G2 and TM; straight-line oscillation vs OSC is reported, not judged
"""
import json
import re
import sys
from pathlib import Path

import hj_dev99da as D


def _round(label):
    m = re.search(r'r(\d+)$', label)
    return int(m.group(1)) if m else -1


def osc(base, out, label='X9'):
    rows = [r for r in D.summary([base]) if r['label'] == label]
    if len(rows) != 1 or rows[0].get('hp_rms') is None:
        raise SystemExit('[STOP] no %s D1 oscillation row in %s' % (label, base))
    r = rows[0]
    res = dict(source=str(base), label=label, x9_hp_rms=r['hp_rms'], x9_sign_rate=r['sign_rate'], hp_limit=round(1.5 * r['hp_rms'], 5),
               sign_limit=round(1.5 * r['sign_rate'], 3), x9_d1=r.get('d1'), x9_lap=r.get('d1_lap'))
    json.dump(res, open(out, 'w'), indent=1); print(json.dumps(res))


def cands(rounds_json, n):
    T = json.load(open(rounds_json)); ok = []
    for t in T:
        dq = t.get('devq') or {}
        if t['round'] >= 3 and dq and all(str(v[0]).split('/')[0] == str(v[0]).split('/')[1] for v in dq.values()):
            ts = Path(rounds_json).parent / 'ts' / ('S_r%d.ts' % t['round'])
            if ts.is_file(): ok.append((t['round'], ts))
    for r, ts in ok[-n:]:
        print('S_r%d=%s' % (r, ts))
    if not ok: print('NONE', file=sys.stderr)


def choose(out, oscf, d1f, rest):
    lim = json.load(open(oscf))
    rows = {r['label']: r for r in D.summary([d1f] + list(rest))}
    q = []
    for l, r in rows.items():
        if l == 'X9' or 'd1' not in r: continue
        why = []
        if r['d1'] != '3/3': why.append('d1 ' + r['d1'])
        if (r.get('d1_clr') or 0.) < 4.0: why.append('clr %.2f' % (r.get('d1_clr') or 0.))
        if r.get('d1_audit'): why.append('audit ' + ','.join(r['d1_audit']))
        if r.get('hp_rms') is None or r['hp_rms'] > lim['hp_limit']: why.append('hp %s > %s' % (r.get('hp_rms'), lim['hp_limit']))
        if r.get('sign_rate') is None or r['sign_rate'] > lim['sign_limit']: why.append('sign %s > %s' % (r.get('sign_rate'), lim['sign_limit']))
        r['d1_qualified'] = not why; r['d1_why'] = why; q.append(r)
    good = [r for r in q if r['d1_qualified']]
    good.sort(key=lambda r: (r['d1_lap'], -_round(r['label'])))
    for i in range(len(good) - 1):           # within 0.02 s: later round first (stable adjacent swap)
        a, b = good[i], good[i + 1]
        if b['d1_lap'] - a['d1_lap'] <= .02 and _round(b['label']) > _round(a['label']): good[i], good[i + 1] = b, a
    res = dict(stage='d1', osc=lim, d1_ranking=[r['label'] for r in good],
               rows=sorted(q, key=lambda r: r['label']))
    if rest:
        res['stage'] = 'final'; res['choice'] = None
        for r in good:
            d2 = r.get('d2'); tm = r.get('tm6')
            if not d2 or not tm: continue
            n2, m2 = map(int, d2.split('/')); nt, mt = map(int, tm.split('/'))
            if m2 == 8 and n2 >= 7 and mt == 6 and nt >= 5:
                res['choice'] = dict(label=r['label'], d1_lap=r['d1_lap'], d1_clr=r['d1_clr'], hp_rms=r['hp_rms'], sign_rate=r['sign_rate'],
                                     d2=d2, d2_clr=r.get('d2_clr'), tm6=tm, tm6_clr=r.get('tm6_clr'))
                break
    json.dump(res, open(out, 'w'), indent=1, ensure_ascii=False)
    for r in res['rows']: print(json.dumps({k: r.get(k) for k in ('label', 'd1', 'd1_lap', 'd1_clr', 'hp_rms', 'sign_rate', 'd1_qualified', 'd1_why', 'd2', 'd2_clr', 'tm6', 'tm6_clr')}, ensure_ascii=False))
    print('D1_RANKING', res['d1_ranking'])
    if rest: print('CHOICE', json.dumps(res['choice'], ensure_ascii=False))


def judge(out, oscf, files):
    lim = json.load(open(oscf)); res = []
    for r in D.summary(list(files)):
        if r['label'] == 'X9' or 'd1' not in r: continue
        g1 = r['d1'] == '5/5' and (r.get('d1_clr') or 0.) >= 4.0 and not r.get('d1_audit')
        n2, m2 = map(int, (r.get('d2') or '0/0').split('/')); nt, mt = map(int, (r.get('tm6') or '0/0').split('/'))
        g2 = m2 == 24 and n2 >= 21; tm = mt == 6 and nt >= 5
        osc_ok = r.get('hp_rms') is not None and r['hp_rms'] <= lim['hp_limit'] and r.get('sign_rate') is not None and r['sign_rate'] <= lim['sign_limit']
        res.append(dict(label=r['label'], passed=bool(g1 and g2 and tm), G1=g1, G2=g2, TM=tm, d1=r['d1'], d1_lap=r.get('d1_lap'), d1_clr=r.get('d1_clr'),
                        d1_audit=r.get('d1_audit'), d2=r.get('d2'), d2_clr=r.get('d2_clr'), d2_fail=r.get('d2_fail'), tm6=r.get('tm6'), tm6_clr=r.get('tm6_clr'),
                        tm6_fail=r.get('tm6_fail'), hp_rms=r.get('hp_rms'), sign_rate=r.get('sign_rate'), osc_within_limit=osc_ok))
    json.dump(dict(rule='G1 D1 5/5 & clr>=4 & audit ok; G2 D2>=21/24; TM TM6>=5/6', osc=lim, rows=res), open(out, 'w'), indent=1, ensure_ascii=False)
    for r in res: print(json.dumps(r, ensure_ascii=False))
    print('JUDGE_PASS', ' '.join(r['label'] for r in res if r['passed']))


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) >= 3 and a[0] == 'osc': osc(a[1], a[2], *(a[3:4] or ['X9']))
    elif len(a) == 3 and a[0] == 'cands': cands(a[1], int(a[2]))
    elif len(a) >= 4 and a[0] == 'choose': choose(a[1], a[2], a[3], a[4:])
    elif len(a) >= 4 and a[0] == 'judge': judge(a[1], a[2], a[3:])
    else: raise SystemExit(__doc__)
