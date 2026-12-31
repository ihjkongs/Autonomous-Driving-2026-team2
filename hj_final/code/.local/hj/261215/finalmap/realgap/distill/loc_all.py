"""F75 자료 A(12/17 02:05): 실차 bag 스캔 → e1 지도 위치 맞춤(scan-to-EDT, 오도메트리 예측 + 약한 사전항, scancmp/loc_render.py 방식) → 같은 lidar 자세의 깨끗한 e1 스캔 렌더(EDT 구 추적, gym ScanSimulator와 같음 확인).
입력은 realgap/*.npz(내가 bag에서 뽑은 숫자, bag 자체는 안 읽음). python -I loc_all.py BAG T0 T1 OUT.npz"""
import sys, math, numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.optimize import minimize
import matplotlib.image as mi
RG = '/home/rtoslab/workspace/2026-2-rccar/Autonomous-Driving-2026-team2/.local/hj/261215/finalmap/'
bag, t0, t1, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
D = np.load(RG + f'realgap/{bag}.npz'); g = np.load(RG + f'realgap/g_{bag}.npz'); Z = np.load(RG + 'realgap/sim_F62/trace.npz')
import os; MAPN = os.environ.get('LOC_MAP', 'FinalIslandAo_e1'); im = mi.imread(RG + f'Aroute/maps/{MAPN}/{MAPN}_map.png'); im = (im[..., 0] if im.ndim == 3 else im)[::-1]   # 12/17 e3: 지도 고르기(LOC_MAP)
res, ox, oy = .05, -19.275, -2.025; free = im > .5; edt = distance_transform_edt(free) * res; H, W = edt.shape; OFF = .155
bnd = np.maximum(edt + distance_transform_edt(~free) * res - res, 0.)   # 벽 경계까지 거리(빈 칸·찬 칸 둘 다, 경계 칸 = 0) — 맞춤 비용용
TH = -2.35 + np.arange(1080) * 4.7 / 1079
def look(x, y, A=None, out=0.):
    A = edt if A is None else A
    c = ((x - ox) / res).astype(int); r = ((y - oy) / res).astype(int); ok = (c >= 0) & (c < W) & (r >= 0) & (r < H)
    return np.where(ok, A[np.clip(r, 0, H - 1), np.clip(c, 0, W - 1)], out)
def cost(p, sc):
    m = sc < 8.
    if not m.any(): return 1.
    r = sc[m]; a = TH[m] + p[2]; k = float(np.mean(np.minimum(look(p[0] + r * np.cos(a), p[1] + r * np.sin(a), bnd, .3), .3)))
    return k + (.3 if look(np.array([p[0]]), np.array([p[1]]))[0] < .1 else 0.)   # 라이다 위치가 빈 칸 안이어야 함
def render(p):
    a = p[2] + TH; c, s = np.cos(a), np.sin(a); r = np.zeros(1080); act = np.ones(1080, bool)
    for _ in range(200):
        d = look(p[0] + r * c, p[1] + r * s); act &= (d > 1e-4) & (r < 30); r = np.where(act, r + np.maximum(d, 1e-3), r)
        if not act.any(): break
    return np.minimum(r, 30.)
st = D['scan_t']; S = D['scan']; v = np.interp(st, g['t'], g['v']) * 1.1; wz = np.interp(st, g['t'], g['wz'])
I = np.where((st >= t0) & (st <= t1) & (v > .3))[0]
cand = np.stack([Z['x'] + OFF * np.cos(Z['yaw']), Z['y'] + OFF * np.sin(Z['yaw']), Z['yaw']], 1)
def refine(p0, sc, w=.002):
    cp, sp_ = math.cos(p0[2]), math.sin(p0[2])
    def obj(q):
        d = q - p0; lo = d[0] * cp + d[1] * sp_; la = -d[0] * sp_ + d[1] * cp
        return cost(q, sc) + w * ((lo / .15) ** 2 + (la / .08) ** 2 + (d[2] / .06) ** 2)
    r = minimize(obj, p0, method='Nelder-Mead', options=dict(xatol=.003, fatol=1e-5, maxiter=300, initial_simplex=[p0, p0 + [.04, 0, 0], p0 + [0, .04, 0], p0 + [0, 0, .02]]))
    return r.x, cost(r.x, sc)
def glob(sc, near=None, rad=3.):
    C = cand if near is None else cand[np.hypot(cand[:, 0] - near[0], cand[:, 1] - near[1]) < rad]
    if not len(C): C = cand
    best = None
    for c in C[::2]:
        for dl in (-.3, -.15, 0, .15, .3):
            for dy in (-.1, 0, .1):
                q = c + np.array([-dl * math.sin(c[2]), dl * math.cos(c[2]), dy]); k = cost(q, sc)
                if best is None or k < best[0]: best = (k, q)
    return refine(best[1], sc, w=0.)
P = np.zeros((len(I), 3)); C = np.zeros(len(I)); prev = None; bad = 0; nre = 0
for n, i in enumerate(I):
    sc = S[i].astype(float)
    if prev is None:                                   # 출발 = S1 정지 출발(시뮬 trace 첫 자세) 근처에서 진행 방향 ±2.5 m · yaw ±0.1 찾기, 나쁘면 전체 탐색
        p0 = cand[0].copy(); best = None
        for dx in np.arange(-2.5, 2.51, .1):
            for dy in (-.1, -.05, 0, .05, .1):
                q = p0 + np.array([dx * math.cos(p0[2]), dx * math.sin(p0[2]), dy]); k = cost(q, sc)
                if best is None or k < best[0]: best = (k, q)
        p, c = refine(best[1], sc, w=0.)
        if c > .04: p, c = glob(sc)
        nre += 1
    elif st[i] - st[I[n - 1]] > .5:
        p, c = glob(sc, near=prev, rad=2.); nre += 1
    else:
        dt = st[i] - st[I[n - 1]]; p0 = prev + np.array([v[i] * dt * math.cos(prev[2]), v[i] * dt * math.sin(prev[2]), wz[i] * dt]); p, c = refine(p0, sc)
        if c > .08:
            bad += 1
            if bad >= 10:
                p2, c2 = glob(sc, near=p0, rad=1.5); bad = 0
                if c2 < .6 * c: p, c = p2, c2; nre += 1
        else: bad = 0
    P[n] = p; C[n] = c; prev = p
    if n % 500 == 0: print(bag, n, len(I), round(st[i], 2), np.round(p, 2), round(c, 4), flush=True)
CL = np.stack([render(p) for p in P]).astype(np.float32)
np.savez(out, idx=I, t=st[I], pose=P, cost=C, real=S[I].astype(np.float32), clean=CL, v=v[I])
print(bag, 'done frames', len(I), 'cost median', np.median(C).round(4), 'frac<.04', (C < .04).mean().round(3), 're-init', nre, flush=True)
