"""F1 판정·dev (GATE.md). 내보낸 TS 그대로 돌린다. cwd src/f1tenth, env F1/env.sh.
python f1_judge.py judge OUT.jsonl WORKERS NAME=TS [NAME=TS ...]     # GATE 1절: 상한 5-8 × S1·S2 × (nom 1515900, DR 1515901, DR 1515902) × 20랩
python f1_judge.py dev   OUT.jsonl WORKERS NAME=TS [...]             # GATE 4절: 상한 8·6 × S1·S2 × (nom 1515801, DR 1515811) × 5랩
python f1_judge.py table OUT.jsonl [OUT.md]                          # 표
결과는 판마다 jsonl에 바로 덧붙임(멈춰도 남음). 이미 있는 (name, cap, start, plant, seed, laps) 판은 건너뜀."""
import json, os, sys, time, traceback
from pathlib import Path
os.environ['F1_BASEMAP'] = os.environ.get('F1_EVAL_BASEMAP', 'FinalIsland')   # 12/16 FSWA: 지름길 A 판정은 F1_EVAL_BASEMAP=FinalIslandAo_e1
for _k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'NUMBA_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[_k] = '1'
import numpy as np

JUDGE = [(c, st, pk, sd, 20) for c in (6., 7., 5., 8.) for st in ('S1', 'S2') for pk, sd in (('nom', 1515900), ('dr', 1515901), ('dr', 1515902))]
JUDGE37 = [(c, st, pk, sd, 20) for c in (6., 7.) for st in ('S1', 'S2') for pk, sd in (('nom', 1515900), ('dr', 1515901), ('dr', 1515902))]   # 정보: 노드 8/3/7 (12/15 22:50)
JUDGEK = [(c, st, pk, sd, 20) for c in (6., 7.) for st in ('S1', 'S2') for pk, sd in (('knom', 1515900), ('kdr', 1515901), ('kdr', 1515902))]   # 정보: plant 감속 nominal 5, DR U(4, 6) (23:15 정정)
JUDGEW = [(c, st, pk, 1515900, 20) for c in (6., 7.) for st in ('S1', 'S2') for pk in ('weak4.0', 'weak5.0')]   # 정보: 약한 제동(23:15 정정: 4.0·5.0)
DEVK = [(c, st, pk, sd, 3) for c in (7.,) for st in ('S1', 'S2') for pk, sd in [('knom', 1515801)] + [('kdr', s) for s in range(1515821, 1515827)]]   # dev: K 종방향
JUDGE8 = [(8., st, pk, sd, 20) for st in ('S1', 'S2') for pk, sd in (('nom', 1515900), ('dr', 1515901), ('dr', 1515902))]   # 12/16 01:00: 상한 8 고정 모델 판정(노드 = 학습 조합의 감속만 7, env F1_COMBO)
DEV8 = [(8., st, pk, sd, 5) for st in ('S1', 'S2') for pk, sd in (('nom', 1515801), ('dr', 1515811), ('dr', 1515812))]   # 상한 8 체크포인트 고르기(dev 대역)
RESTART8 = [(8., f'R{s:g}', 'nom', 1515970 + i, 2) for i, s in enumerate((3., 9., 15., 21., 30., 36., 41., 46.))]   # 01:10 정보 ①: 임의 위치 정지 출발
WEAKCAR8 = [(8., st, 'weakcar', 1515900, 20) for st in ('S1', 'S2')]   # 12/16 GATE 추가 5: 약한 차 2판(acap 8.0·감속 5.0·조향 끝 0.51), 상한 8, 20랩
LOWCAP = [(c, st, 'nom', 1515900, 5) for c in (1.5, 2., 3.) for st in ('S1', 'S2')]   # 06:25 저속 보정 판정: 상한 1.5·2·3 × S1·S2, 5랩(정보)
DEVDR = [(7., st, 'dr', sd, 3) for st in ('S1', 'S2') for sd in range(1515821, 1515831)]   # dev 대역: 넓은 R8 DR 확인(정보)
DEV = [(c, st, pk, sd, 5) for c in (8., 6.) for st in ('S1', 'S2') for pk, sd in (('nom', 1515801), ('dr', 1515811))]


def _job(a):
    name, ts, cap, start, pk, seed, laps = a[:7]; combo = a[7] if len(a) > 7 else 'K9d7'
    import f1_common as C; t0 = time.time()
    try:
        ctrl = C.HybCtrl(ts) if Path(ts).name.startswith(('final_1h', 'final_1bo', 'final_1sw')) and not Path(ts).name.endswith('_pol.ts') else C.TSCtrl(ts)          # 합본: 전환 수·대응형 비율도 기록
        st_ = dict(s=float(start[1:]), d=0., dyaw=0., v0=0.) if start.startswith('R') else start   # 'R<s>' = 바깥길 B 위 s m 정지 출발
        r = C.run_episode(ctrl, seed, pk, cap, st_, laps, exact=True, combo=combo)
        keep = ('outcome', 'reason', 'laps_done', 'lap_times_s', 'min_clearance_m', 'min_clr_h12', 'min_clearance_at', 'fast_min_clearance_m', 'offroute', 'progress_m', 'steps', 'sections', 'acap', 'vmax_issued', 'osc_rms', 'osc_flips_hz', 'outer_margin', 'combo', 'st_band_rms', 'switches', 'resp_frac')
        return dict(name=name + ('' if combo == 'K9d7' else '@a3'), ts=ts, cap=cap, start=start, plant=pk, seed=seed, laps=laps, **{k: r.get(k) for k in keep}, wall=round(time.time() - t0, 1))
    except Exception: return dict(name=name, ts=ts, cap=cap, start=start, plant=pk, seed=seed, laps=laps, outcome='error', tb=traceback.format_exc()[-1500:])


def run(out, W, specs, grid, combo='K9d7'):
    done = set()
    if Path(out).exists():
        for l in open(out):
            d = json.loads(l); done.add((d['name'], d['cap'], d['start'], d['plant'], d['seed'], d['laps']))
    sfx = '' if combo == 'K9d7' else '@a3'
    J = [(n, ts, *g, combo) for n, ts in specs for g in grid if (n + sfx, *g) not in done]
    if os.environ.get('F1_CAPS'): cs = {float(c) for c in os.environ['F1_CAPS'].split(',')}; J = [j for j in J if j[2] in cs]   # 실행 순서용(판정 규칙 그대로)
    order = {6.: 0, 7.: 1, 5.: 2, 8.: 3}; J.sort(key=lambda j: order.get(j[2], 9))   # 추가 1: 상한 6 → 7 → 5 → 8
    from multiprocessing import get_context
    with get_context('spawn').Pool(W, maxtasksperchild=6) as pool, open(out, 'a') as f:
        for r in pool.imap_unordered(_job, J): f.write(json.dumps(r, default=str, ensure_ascii=False) + '\n'); f.flush()


def table(inp, outmd=None):
    R0 = [json.loads(l) for l in open(inp)]; seen = set(); R = []
    for r in R0:                                    # 같은 판(이름·상한·출발·plant·시드·랩)이 두 번 있으면 첫 것만(다시 띄우다 겹쳐 돈 경우)
        k = (r['name'], r.get('cap'), r.get('start'), r.get('plant'), r.get('seed'), r.get('laps'))
        if k in seen: continue
        seen.add(k); R.append(r)
    names = list(dict.fromkeys(r['name'] for r in R)); L = []
    L.append('주 지표(12/15 23:30 공지: 8강 5랩, 4강·결승 10랩): 같은 20랩 기록에서 5·10랩까지 완주와 합계 시간(첫 랩 포함) 중앙값\n')
    L.append('| 모델 | 상한 | 5랩까지 완주 | 5랩 합계 (s) | 10랩까지 완주 | 10랩 합계 (s) | 20랩 완주 | 코너 바깥 최소 (m) | 조향 2.5–5 Hz rms (rad) |'); L.append('|---|---|---|---|---|---|---|---|---|')
    for n in names:
        for c in sorted({r['cap'] for r in R if r['name'] == n}, reverse=True):
            rr = [r for r in R if r['name'] == n and r['cap'] == c]; row = []
            for k in (5, 10):
                ok = [r for r in rr if len(r.get('lap_times_s') or []) >= k]; tt = [sum(r['lap_times_s'][:k]) for r in ok]
                row += [f'{len(ok)}/{len(rr)}', f'{np.median(tt):.2f}' if tt else '-']
            om = [min(r['outer_margin'].values()) for r in rr if r.get('outer_margin')]; br = [r['st_band_rms'] for r in rr if r.get('st_band_rms') is not None]
            row += [f"{sum(r['outcome'] == 'complete' for r in rr)}/{len(rr)}", f'{min(om):.3f}' if om else '-', f'{np.median(br):.4f}' if br else '-']
            L.append(f'| {n} | {c:g} | ' + ' | '.join(row) + ' |')
    L.append('\n20랩 상세\n')
    L.append('| 모델 | 상한 | 완주 | S1 | S2 | 지름길 | 2랩~ 중앙 (s) | 첫 랩 중앙 (s) | 최소 여유 (m) | 최고 명령 (m/s) | 실패 |')
    L.append('|---|---|---|---|---|---|---|---|---|---|---|')
    secs = {}
    for n in names:
        for c in sorted({r['cap'] for r in R if r['name'] == n}, reverse=True):
            rr = [r for r in R if r['name'] == n and r['cap'] == c]; ok = [r for r in rr if r['outcome'] == 'complete']
            lp = [x for r in ok for x in r['lap_times_s'][1:]]; fl = [r['lap_times_s'][0] for r in rr if r.get('lap_times_s')]
            fails = [f"{r['start']}/{r['plant']}{r['seed'] % 100}:{r['outcome']}@{(r.get('min_clearance_at') or [None]*3)[2] if r['outcome'] != 'offroute' else 'A'} L{r.get('laps_done')}" for r in rr if r['outcome'] != 'complete']
            s1 = sum(r['outcome'] == 'complete' for r in rr if r['start'] == 'S1'); s2 = sum(r['outcome'] == 'complete' for r in rr if r['start'] == 'S2')
            n1 = sum(r['start'] == 'S1' for r in rr); n2 = sum(r['start'] == 'S2' for r in rr)
            L.append(f"| {n} | {c:g} | {len(ok)}/{len(rr)} | {s1}/{n1} | {s2}/{n2} | {sum(bool(r.get('offroute')) for r in rr)} | {np.median(lp):.3f} | {np.median(fl):.2f} | "
                     f"{min([r['min_clearance_m'] for r in ok] or [float('nan')]):.3f} | {max([r.get('vmax_issued') or 0 for r in rr]):.2f} | {'; '.join(fails) if fails else '-'} |" if lp else
                     f"| {n} | {c:g} | {len(ok)}/{len(rr)} | {s1}/{n1} | {s2}/{n2} | {sum(bool(r.get('offroute')) for r in rr)} | - | {np.median(fl) if fl else float('nan'):.2f} | - | {max([r.get('vmax_issued') or 0 for r in rr]):.2f} | {'; '.join(fails)} |")
            S = {}
            for r in ok:
                for k, nm, d in r['sections']:
                    if k >= 1 or (r['start'] == 'S1' and k >= 1): S.setdefault(nm, []).append(d)
            secs[(n, c)] = {k: round(float(np.median(v)), 3) for k, v in sorted(S.items())}
    L.append('\n구간별 시간 중앙값 (완주 판, 둘째 바퀴 이후 구간; s)\n')
    keys = sorted({k for v in secs.values() for k in v})
    L.append('| 모델 | 상한 | ' + ' | '.join(keys) + ' |'); L.append('|---|---|' + '---|' * len(keys))
    for (n, c), v in secs.items(): L.append(f'| {n} | {c:g} | ' + ' | '.join(str(v.get(k, '-')) for k in keys) + ' |')
    L.append('\n정보(코디네이터 22시 추가, GATE 변경 아님): 같은 20랩 기록에서 5랩·10랩까지 완주 비율과 합계 시간(첫 랩 포함) 중앙값\n')
    L.append('| 모델 | 상한 | 5랩까지 완주 | 5랩 합계 중앙 (s) | 10랩까지 완주 | 10랩 합계 중앙 (s) |'); L.append('|---|---|---|---|---|---|')
    for n in names:
        for c in sorted({r['cap'] for r in R if r['name'] == n}, reverse=True):
            rr = [r for r in R if r['name'] == n and r['cap'] == c]; row = []
            for k in (5, 10):
                ok = [r for r in rr if len(r.get('lap_times_s') or []) >= k]; tt = [sum(r['lap_times_s'][:k]) for r in ok]
                row += [f'{len(ok)}/{len(rr)}', f'{np.median(tt):.2f}' if tt else '-']
            L.append(f'| {n} | {c:g} | ' + ' | '.join(row) + ' |')
    txt = '\n'.join(L)
    if outmd: Path(outmd).write_text(txt + '\n')
    print(txt)


if __name__ == '__main__':
    m = sys.argv[1]
    if m in ('judge', 'dev', 'devdr', 'judge37', 'judgek', 'judgew', 'devk', 'judge8', 'dev8', 'restart8', 'lowcap', 'weakcar8'):
        specs = [tuple(x.split('=', 1)) for x in sys.argv[4:]]
        for _, ts in specs: assert Path(ts).exists(), ts
        run(sys.argv[2], int(sys.argv[3]), specs, {'judge': JUDGE, 'dev': DEV, 'devdr': DEVDR, 'judge37': JUDGE37, 'judgek': JUDGEK, 'judgew': JUDGEW, 'devk': DEVK, 'judge8': JUDGE8, 'dev8': DEV8, 'restart8': RESTART8, 'lowcap': LOWCAP, 'weakcar8': WEAKCAR8}[m], 'K9a3d7' if m == 'judge37' else os.environ.get('F1_COMBO', 'K9d7'))
    elif m == 'table': table(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
