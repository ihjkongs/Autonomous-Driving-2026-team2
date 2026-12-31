"""F1 앞차 장면 (정보용, 학습 없음). f1_env 단독 하네스에 '가상 상대차'를 넣는다: 상대는 중심선을 따라 일정 속도(정지 = 0)로 가는 직사각형
(gym이 다른 차를 그리는 방식 그대로: agent.update_opp_poses를 이 판에서만 바꿔 gym ray_cast로 LiDAR에 그림, 크기 = gym 차체 0.57×0.29).
추돌 = 우리 차체(0.57×0.29)와 상대 직사각형이 겹침(SAT) → 그 판 끝('opp_contact'). 벽 충돌·지름길은 원래대로.
장면: stop_<s>  = s 위치 중심선에 정지(옆 남는 폭 ≥ 0.40 m 확인), slow<v>_<start> = 출발점 4 m 앞에서 v m/s.
python f1_opp.py OUT.jsonl WORKERS NAME=TS ...      (시드 1515950–1515989, R8 nominal, 상한 6·7, 3랩 또는 60 s)"""
import json, os, sys, math, time, traceback
from pathlib import Path
os.environ['F1_BASEMAP'] = 'FinalIsland'
for _k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'NUMBA_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[_k] = '1'
import numpy as np
OL, OW = .57, .29


def cl_pose(V, s, d=0.):
    s = s % V.TL; i = int(np.searchsorted(V.ARC, s, side='right') - 1); i = min(i, len(V.CL) - 1)
    a = V.CLOSED[i]; b = V.CLOSED[i + 1]; f = (s - V.ARC[i]) / max(1e-9, V.ARC[i + 1] - V.ARC[i]); p = a + f * (b - a); t = (b - a) / np.linalg.norm(b - a)
    n = np.array([-t[1], t[0]]); p = p + d * n; return np.array([p[0], p[1], math.atan2(t[1], t[0])])


def rect(p, L=OL, W=OW):
    c, s = math.cos(p[2]), math.sin(p[2]); h = np.array([[L / 2, W / 2], [L / 2, -W / 2], [-L / 2, -W / 2], [-L / 2, W / 2]])
    return np.c_[p[0] + c * h[:, 0] - s * h[:, 1], p[1] + s * h[:, 0] + c * h[:, 1]]


def overlap(A, B):
    for P in (A, B):
        for i in range(4):
            e = P[(i + 1) % 4] - P[i]; ax = np.array([-e[1], e[0]]); pa = A @ ax; pb = B @ ax
            if pa.max() < pb.min() or pb.max() < pa.min(): return False
    return True


def side_gap(V, s, d=0.):
    wr = float(np.interp(s % V.TL, V.ARC[:-1], V.WR, period=V.TL)); wl = float(np.interp(s % V.TL, V.ARC[:-1], V.WL, period=V.TL))
    return wl - d - OW / 2, wr + d - OW / 2


def scenes():
    S = []
    for s in (4., 12., 30.): S.append(dict(name=f'stop_s{s:g}', start='S1' if s < 26 else 'S2', opp_s=s, v=0., d=0.))
    for v in (1.5, 2.0, 2.5):
        for st, s0 in (('S1', 0.), ('S2', 26.49)): S.append(dict(name=f'slow{v:g}_{st}', start=st, opp_s=s0 + 4., v=v, d=0.))
    return S


def _job(a):
    name, ts, cap, sc, seed = a
    import f1_common as C
    V = C.V; V.set_combo('K9d7'); t0 = time.time()
    try:
        pl, lon = C.plant('nom', seed); st = dict(s=C.STARTS[sc['start']], d=0., dyaw=0., v0=0.)
        E = V.Env97s(); obs = E.reset(seed, pl, float(cap), lon=lon, laps=3, exact_clr=True, start=st, train_term=False, max_steps=2400, map_name='FinalIsland')
        ag = E.core.sim.agents[0]; tt0 = float(E.core.current_time); opp = [cl_pose(V, sc['opp_s'], sc['d'])]
        def upd(_p, ag=ag): ag.opp_poses = np.array([opp[0]])
        ag.update_opp_poses = upd
        ctrl = C.TSCtrl(ts); contact = None; mind = 9.; vc = None
        while not E.done:
            opp[0] = cl_pose(V, sc['opp_s'] + sc['v'] * (float(E.core.current_time) - tt0), sc['d'])
            u, v = ctrl(E, obs); obs, *_ = E.step(u, v)
            x = ag.state; me = rect((x[0], x[1], x[4]))
            dd = math.hypot(x[0] - opp[0][0], x[1] - opp[0][1]); mind = min(mind, dd)
            if overlap(me, rect(opp[0])): contact = round(float(E.core.current_time) - tt0, 2); vc = round(float(x[3]), 2); break
        r = E.result(); E.close(); gl, gr = side_gap(V, sc['opp_s'], sc['d'])
        return dict(name=name, ts=ts, cap=cap, scene=sc['name'], seed=seed, contact=contact, v_contact=vc, outcome='opp_contact' if contact is not None else r['outcome'],
                    laps_done=r['laps_done'], lap_times_s=r['lap_times_s'], progress_m=r['progress_m'], min_center_dist=round(mind, 3),
                    side_gap_m=[round(gl, 3), round(gr, 3)] if sc['v'] == 0 else None, wall=round(time.time() - t0, 1))
    except Exception: return dict(name=name, scene=sc['name'], cap=cap, outcome='error', tb=traceback.format_exc()[-1200:])


if __name__ == '__main__':
    out, W = sys.argv[1], int(sys.argv[2]); specs = [tuple(x.split('=', 1)) for x in sys.argv[3:]]
    caps = [float(c) for c in os.environ.get('F1_OPP_CAPS', '6,7').split(',')]
    J = [(n, ts, c, sc, 1515950 + i) for n, ts in specs for c in caps for i, sc in enumerate(scenes())]
    from multiprocessing import get_context
    with get_context('spawn').Pool(W, maxtasksperchild=6) as pool, open(out, 'a') as f:
        for r in pool.imap_unordered(_job, J): f.write(json.dumps(r, ensure_ascii=False, default=str) + '\n'); f.flush(); print(r.get('name'), r.get('cap'), r.get('scene'), r.get('outcome'), r.get('contact'), r.get('side_gap_m'), r.get('tb', '')[-300:], flush=True)
