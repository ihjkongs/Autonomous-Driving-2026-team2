#!/usr/bin/env python3
"""After the lab W008 report (laptop only, never the Jetson): read lab/reports/W007_files and W008_files, apply the W008 real-car
choice rule and print (default) or run (--apply) the freeze_final.py command that registers B and A2 and sets the default model.

    /home/jiwon/venv/torch210/bin/python final_k9map/deploy/tools/register_from_lab.py            # show the decision and command
    /home/jiwon/venv/torch210/bin/python final_k9map/deploy/tools/register_from_lab.py --apply    # register (needs torch)

Rule (orders/W008_out_judge2.md "실차 후보 선택 규칙", fixed 2026-12-16 00:20 KST):
  ok(m) = W007 judge row m passed  and  W008 gate2 driver m@lidar passed
  ok(B) and ok(A2) and B d1_lap >= 1.03 x A2 d1_lap -> no default (user choice)
  elif ok(B) -> default B;  elif ok(A2) -> default A2
  else (02:39 KST revision): among B/A2 whose solo judge passed, most @lidar 2-car completions (then fewer contacts, fewer walls,
  then B) -> default that model, 'DEPLOY <m> best_effort_2car_failed';  no solo-judge pass -> no default (user decides on the car)
The result must equal the DEPLOY line of W008 deploy.txt, else [STOP].
B may come from W008 step 2b (W007 had no B): judge row from W008_files/judgeB/judge.json, TS from W008_files/models.
Registered: each B/A2 TS in W007_files/models or W008_files/models whose SHA256 matches that folder's SHA256SUMS and which W008
drivers.txt / drivers_b.txt lists (contract ok). Each gets a status line (judge, W008 @lidar/@none, how it was chosen) and cap_max 8.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def lines(p):
    return [l.rstrip('\n') for l in open(p)] if Path(p).is_file() else []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--lab', default=str(ROOT / 'final_k9map/lab/reports')); ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(); lab = Path(a.lab); w7 = lab / 'W007_files'; w8 = lab / 'W008_files'
    for f in (w7 / 'judge.json', w7 / 'targets.txt', w8 / 'g2.json', w8 / 'deploy.txt', w8 / 'drivers.txt'):
        if not f.is_file(): sys.exit('[STOP] missing ' + str(f))
    judge = {r['label']: r for r in json.load(open(w7 / 'judge.json'))['rows']}
    bsrc = 'W007'
    if 'B' not in judge and (w8 / 'judgeB/judge.json').is_file():
        for r in json.load(open(w8 / 'judgeB/judge.json'))['rows']:
            if r['label'] == 'B': judge['B'] = r; bsrc = 'W008_2b'
    g2 = json.load(open(w8 / 'g2.json'))['drivers']
    sums = {}
    for d in (w7, w8):
        for l in lines(d / 'models/SHA256SUMS'):
            if len(l.split()) == 2: sums[(d.name, l.split()[1].lstrip('*'))] = l.split()[0]
    drivers = {l.split('=', 1)[0] for f in ('drivers.txt', 'drivers_b.txt') for l in lines(w8 / f) if '=' in l}
    bx = next((l.split()[2] for l in lines(w8 / 'b_extra.txt') if l.startswith('BEXTRA ') and len(l.split()) > 2 and l.split()[1] != 'none'), None)
    targets = {l.split()[0]: l.split()[1:] for l in lines(w7 / 'targets.txt') if l.split()}
    a2why = next((l.split()[2] for f in ('W005b2_files/a2.txt', 'W005b_files/a2.txt') for l in lines(lab / f) if l.startswith('A2LABEL') and len(l.split()) > 2), None)
    deploy = [l for l in lines(w8 / 'deploy.txt') if l.startswith('DEPLOY ')]
    notes = [l for l in lines(w8 / 'deploy.txt') if l.startswith('NOTE ')]
    if len(deploy) != 1: sys.exit('[STOP] deploy.txt needs exactly one DEPLOY line, found %d' % len(deploy))

    ok = {m: bool(judge.get(m, {}).get('passed')) and bool(g2.get(m + '@lidar', {}).get('passed')) for m in ('B', 'A2')}
    if ok['B'] and ok['A2'] and judge['B'].get('d1_lap') and judge['A2'].get('d1_lap') and judge['B']['d1_lap'] >= 1.03 * judge['A2']['d1_lap']:
        mine, default = 'DEPLOY user_choice B_slower_3pct', None
    elif ok['B']: mine, default = 'DEPLOY B closestop_on', 'B'
    elif ok['A2']: mine, default = 'DEPLOY A2 closestop_on', 'A2'
    else:
        be = [m for m in ('B', 'A2') if judge.get(m, {}).get('passed') and (m + '@lidar') in g2]
        be.sort(key=lambda m: (-g2[m + '@lidar']['done'], g2[m + '@lidar']['contact'], g2[m + '@lidar']['wall'], m != 'B'))
        mine, default = ('DEPLOY %s best_effort_2car_failed' % be[0], be[0]) if be else ('DEPLOY none', None)
    print('lab   ', deploy[0]); print('laptop', mine)
    if deploy[0].strip() != mine: sys.exit('[STOP] laptop rule differs from the lab deploy.txt: check both before registering')

    cmd = [sys.executable, str(HERE / 'freeze_final.py')]; summary = []
    for m in ('B', 'A2'):
        ts = sorted((w7 / 'models').glob('final_out_%s_*.ts' % m)) + sorted((w8 / 'models').glob('final_out_%s_*.ts' % m))
        if not ts: print('%s: no TS in W007_files/models or W008_files/models' % m); continue
        if len(ts) > 1: sys.exit('[STOP] more than one %s TS in W007_files/models + W008_files/models' % m)
        ts = ts[0]
        if sums.get((ts.parent.parent.name, ts.name)) != sha(ts): sys.exit('[STOP] %s sha256 differs from %s models/SHA256SUMS' % (ts.name, ts.parent.parent.name))
        if m not in drivers: print('%s: not in W008 drivers.txt / drivers_b.txt (contract failed): not registered' % m); continue
        j = judge.get(m, {}); L = g2.get(m + '@lidar', {}); N = g2.get(m + '@none', {})
        how = ('W008 2b 보충(W005b2 2대 dev 최다 완주 %s)' % Path(bx).stem if bx else 'W008 2b 보충') if (m == 'B' and bsrc == 'W008_2b') else \
            ((targets.get(m, [None, None])[1] if m == 'B' else a2why) or '?')
        osc = '' if j.get('osc_within_limit') else ', 직선 진동 기준 초과(hp %s)' % j.get('hp_rms')
        st = ('%s판정 %s(D1 %s 랩 %s초 여유 %scm, D2 %s, TM6 %s%s) · W008 근접정지 켬 %s(완주 %s/%s, 접촉 %s, 벽 %s, 거짓정지 %s, 랩손실 %s) · 끔 %s · 선택 경로 %s'
              % ('2대 관문 미통과 최선 후보 · ' if (mine.endswith('best_effort_2car_failed') and default == m) else '',
                 '통과' if j.get('passed') else '미달', j.get('d1'), j.get('d1_lap'), j.get('d1_clr'), j.get('d2'), j.get('tm6'), osc,
                 '통과' if L.get('passed') else '미달', L.get('done'), L.get('n'), L.get('contact'), L.get('wall'), L.get('false_stop'), L.get('lap_loss'),
                 '통과' if N.get('passed') else '미달', how))
        cmd += ['--add', '%s=%s' % (m, ts), '--status', '%s=%s' % (m, st), '--cap-max', '%s=8' % m]
        summary.append('%s %s: %s' % (m, ts.name, st))
    if len(cmd) == 2: sys.exit('[STOP] nothing to register')
    if default: cmd += ['--default', default]
    cmd += ['--note', 'register_from_lab: %s%s' % (mine, ('; ' + '; '.join(notes)) if notes else '')]
    for s in summary: print(s)
    for n in notes: print(n)
    print('default:', default or '없음(사용자 결정)')
    print(' '.join(c if ' ' not in c else "'%s'" % c for c in cmd))
    if a.apply:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL); print('[OK] registered; commit release_final.json, models/, SHA256SUMS')


if __name__ == '__main__':
    main()
