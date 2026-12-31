"""합본·속도형·대응형 상대 장면 시험 (코디네이터 00:10, 정보용). f1_env 가상 상대차(gym ray_cast로 LiDAR에 그림, 차체 0.57×0.29), R8 nominal, 노드 8/4/7.
장면(시드 1515960–): 가운데 정지 stopC(정지 위치 s 4·12·30·40 m 앞, 옆 남는 폭 ≥ 0.40 m 확인), 느린 차 slow 1.5·2.0·2.5 m/s(4 m 앞), 급정지 brake(4 m 앞, 속도 프로파일 ×0.85로 가다 3 s에 4 m/s²로 정지).
기록: 접촉(뒤 = 상대가 우리 앞 ±0.2 m 폭 안, 그 밖은 옆), 통과(상대가 우리 차 0.7 m 뒤로), 랩 수, 결과. 3랩 또는 60 s.
python f1_hyb_eval.py OUT.jsonl WORKERS CAPS NAME=TS ..."""
import json, os, sys, time, traceback
os.environ['F1_BASEMAP'] = os.environ.get('F1_EVAL_BASEMAP', 'FinalIsland')   # 12/16 FSWA: 지름길 A 판정은 F1_EVAL_BASEMAP=FinalIslandAo_e1
for _k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'NUMBA_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[_k] = '1'
import numpy as np
from pathlib import Path


def scenes(V):
    vp = np.load(str(Path(__file__).resolve().parent / 'tline/vprof_c8.npz')); vprof = (vp['s'], vp['v']); S = []
    for st, s0 in (('S1', 0.), ('S2', float(getattr(V, 'S2_S', 26.49)))):   # 12/16: 지름길 A면 18.83
        for ds in (4., 12.):
            s = s0 + ds; g = V.side_gaps(s, 0.)
            S.append(dict(name=f'stopC_{st}+{ds:g}', start=st, opp=dict(kind='stopC', s=s, d=0., v=0.), gap=[round(x, 3) for x in g]))
        for v in (1.5, 2.0, 2.5): S.append(dict(name=f'slow{v:g}_{st}', start=st, opp=dict(kind='slow', s=s0 + 4., d=0., v=v)))
        S.append(dict(name=f'brake_{st}', start=st, opp=dict(kind='brake', s=s0 + 4., d=0., fac=.85, tb=3., vprof=vprof)))
        for v in (2.5, 3.5, 4.5): S.append(dict(name=f'mid{v:g}_{st}', start=st, opp=dict(kind='mid', s=s0 + 4., d=0., v=v, vprof=vprof)))   # 01:10 추가: 중간 속도 상대
        for v in (1.5, 2.5): S.append(dict(name=f'far_slow{v:g}_{st}', start=st, opp=dict(kind='slow', s=s0 + 15., d=0., v=v)))   # 04:25 추가(정보): 15 m 앞, 정속으로 다가감
        for v in (3.5, 4.5): S.append(dict(name=f'far_mid{v:g}_{st}', start=st, opp=dict(kind='mid', s=s0 + 15., d=0., v=v, vprof=vprof)))
        for ds, sg in ((6., 1.), (15., -1.)):      # 들어오는 차(F2 확인 세트 creep 방식): 벽에서 차 중심 0.32 m, 안쪽으로 0.45 rad, 3.5 m 안에 오면 0.75 m/s로 1.8 s
            s = s0 + ds; wl, wr = V.side_gaps(s, 0.); w = (wl if sg > 0 else wr) + V.OW / 2
            S.append(dict(name=f'creep_{st}+{ds:g}', start=st, opp=dict(kind='creep', s=s, d=sg * (w - .32), dyaw=.45, v=.75, trig=3.5, dur=1.8)))
    return S


def _job(a):
    name, ts, cap, sc, seed = a
    import f1_common as C; t0 = time.time()
    try:
        ctrl = C.HybCtrl(ts) if Path(ts).name.startswith(('final_1h', 'final_1bo', 'final_1sw')) and not Path(ts).name.endswith('_pol.ts') else C.TSCtrl(ts)
        r = C.run_episode(ctrl, seed, 'nom', cap, sc['start'], 3, exact=False, max_steps=2400, opp=sc['opp'], combo=os.environ.get('F1_COMBO', 'K9d7'))   # 노드 조합(기본 8/4/7)
        rel = r.get('opp_rel'); ct = r.get('opp_contact')
        kind = None if ct is None else ('rear' if rel and rel[0] > 0 and abs(rel[1]) < .2 else 'side')
        return dict(name=name + ('' if os.environ.get('F1_COMBO', 'K9d7') == 'K9d7' else '@a3'), cap=cap, scene=sc['name'], gap=sc.get('gap'), seed=seed, outcome=r['outcome'], contact=ct, contact_kind=kind, passed=r.get('opp_passed'), clr_after_pass2s=r.get('clr_after_pass2s'), wall_after_pass2s=r.get('wall_after_pass2s'), t_pass_to_wall_s=r.get('t_pass_to_wall_s'),
                    laps_done=r['laps_done'], progress_m=r['progress_m'], switches=r.get('switches'), resp_frac=r.get('resp_frac'), wall=round(time.time() - t0, 1))
    except Exception: return dict(name=name, cap=cap, scene=sc['name'], outcome='error', tb=traceback.format_exc()[-1500:])


if __name__ == '__main__':
    out, W, caps = sys.argv[1], int(sys.argv[2]), [float(c) for c in sys.argv[3].split(',')]
    specs = [tuple(x.split('=', 1)) for x in sys.argv[4:]]
    import f1_common as C
    S = scenes(C.V)
    if os.environ.get('F1_SCENES'): S = [x for x in S if x['name'].startswith(tuple(os.environ['F1_SCENES'].split(',')))]   # 장면 고르기(예: stopC,slow,mid)
    J = [(n, ts, c, sc, 1515960 + int(os.environ.get('F1_SEEDOFF', '0')) + i) for n, ts in specs for c in caps for i, sc in enumerate(S)]
    done = set()
    if os.path.exists(out):
        for l in open(out):
            d = json.loads(l)
            if d.get('outcome') != 'error': done.add((d['name'], d['cap'], d['scene']))
    sfx = '' if os.environ.get('F1_COMBO', 'K9d7') == 'K9d7' else '@a3'
    J = [j for j in J if (j[0] + sfx, j[2], j[3]['name']) not in done]          # 이미 있는 판은 건너뜀(다시 띄워도 겹치지 않게)
    from multiprocessing import get_context
    with get_context('spawn').Pool(W, maxtasksperchild=6) as pool, open(out, 'a') as f:
        for r in pool.imap_unordered(_job, J): f.write(json.dumps(r, ensure_ascii=False, default=str) + '\n'); f.flush()
