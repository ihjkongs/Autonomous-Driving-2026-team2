"""본선 지도(12/15 20:34 SLAM) → 시뮬 지도 폴더 (원본 폴더는 읽기만 함).
 maps/FinalIsland/   : 실제 지도(지름길 열림). LiDAR·충돌용.
 maps/FinalIslandB/  : 계획 전용 사본. 지름길 A의 두 입구를 가상 벽으로 막음(바깥 길 B만 남음). 레이스라인·중심선·폭 계산용.
 중심선(두 폴더 같은 값) = 바깥 길, 반시계(직선1에서 +x), 시작점 = 직선1 가운데. 열: x, y, w_right, w_left (Q 형식).
 sections.json : 구간 경계(중심선 s, m).  usage: /usr/bin/python3 make_finalmap.py"""
import json, math, hashlib
from pathlib import Path
import numpy as np, cv2, csv
SRC = Path('/home/rtoslab/workspace/2026-2-rccar/final_island_20261215_203419'); OUT = Path(__file__).parent
res = .05; ox, oy = -19.275, -2.025
img = cv2.imread(str(SRC/'map_sim.png'), 0); H, W = img.shape
def px(x, y): return int(round((x-ox)/res-.5)), int(round(H-1-(y-oy)/res+.5))
# 가상 벽: 지름길 아래 입구(직선1 쪽)와 위 입구(합류 쪽)
blk = img.copy()
for a, b in [((-3.05, 1.00), (-1.85, 1.00)), ((-3.15, 4.05), (-1.90, 4.70))]:
    cv2.line(blk, px(*a), px(*b), 0, 3)
free = blk > 250
def isfree(x, y):
    c, r = int(math.floor((x-ox)/res)), H-1-int(math.floor((y-oy)/res))
    return 0 <= r < H and 0 <= c < W and free[r, c]
def ray(x, y, nx, ny):
    L = 0.
    while isfree(x+nx*L, y+ny*L) and L < 6: L += .01
    return L
# 초기 경로 = 기록 1의 한 바퀴(바깥 길, 반시계)
rows = list(csv.DictReader(open(SRC/'trajectory_segmented.csv')))
P = np.array([[float(r['base_x_m']), float(r['base_y_m'])] for r in rows if r['episode'] == '1'])[632:963]
def resample(P, ds=.10, closed=True):
    Q = np.r_[P, P[:1]] if closed else P
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(Q, axis=0).T))]; s = np.arange(0, d[-1], ds)
    return np.c_[np.interp(s, d, Q[:, 0]), np.interp(s, d, Q[:, 1])]
def smooth(P, k=7):
    n = len(P); idx = (np.arange(n)[:, None]+np.arange(-k, k+1)) % n; return P[idx].mean(1)
C = smooth(resample(P), 5)
for it in range(40):   # 가운데로 옮기기 + 다듬기
    T = np.roll(C, -1, 0)-np.roll(C, 1, 0); T /= np.linalg.norm(T, axis=1)[:, None]; N = np.c_[-T[:, 1], T[:, 0]]
    L = np.array([ray(x, y, nx, ny) for (x, y), (nx, ny) in zip(C, N)]); R = np.array([ray(x, y, -nx, -ny) for (x, y), (nx, ny) in zip(C, N)])
    C = smooth(C+.5*((L-R)/2)[:, None]*N, 4); C = resample(C, .10)
T = np.roll(C, -1, 0)-np.roll(C, 1, 0); T /= np.linalg.norm(T, axis=1)[:, None]; N = np.c_[-T[:, 1], T[:, 0]]
L = np.array([ray(x, y, nx, ny) for (x, y), (nx, ny) in zip(C, N)]); R = np.array([ray(x, y, -nx, -ny) for (x, y), (nx, ny) in zip(C, N)])
# 시작점 = 직선1 가운데(x = -9.5, y < 1.5), 진행 방향 +x 확인
i0 = int(np.argmin(np.where(C[:, 1] < 1.5, abs(C[:, 0]+9.5), 1e9))); C, L, R, T = [np.roll(a, -i0, 0) for a in (C, L, R, T)]
assert T[0, 0] > .9, '직선1에서 +x가 아님'
s = np.r_[0, np.cumsum(np.hypot(*np.diff(C, axis=0).T))]; lap = s[-1]+np.hypot(*(C[0]-C[-1]))
cl = np.c_[C, R, L]
def first(cond, after=0.):
    k = np.where(cond & (s >= after))[0]; return float(s[k[0]])
# 구간 경계 (반시계 진행 기준)
b = {}
b['B_start'] = first((C[:, 0] > -2.4) & (C[:, 1] < 1.0))                 # 분기: 지름길 아래 입구를 지난 곳
b['straight2_start'] = first((C[:, 0] < -4.5) & (C[:, 1] > 2.5), b['B_start'])   # 합류 지점
b['hairpin1_start'] = first(C[:, 0] < -16.0, b['straight2_start'])
b['hairpin2_start'] = first((C[:, 1] < 4.3) & (C[:, 0] > -16.0), b['hairpin1_start'])
b['hairpin3_start'] = first(C[:, 1] < 2.2, b['hairpin2_start'])
b['straight1_start'] = first((C[:, 1] < 0.5) & (C[:, 0] > -16.3), b['hairpin3_start'])
sec = dict(lap_m=round(float(lap), 2), direction='counter-clockwise (직선1 +x)', start='직선1 가운데 x=-9.5', ds_m=.10,
           boundaries_s_m={k: round(v, 2) for k, v in b.items()},
           order=['직선1(앞부분, 시작점~분기)', 'B(바깥 길) 또는 A(지름길)', '직선2', '헤어핀1', '헤어핀2', '헤어핀3', '직선1(뒷부분)'],
           shortcut_A=dict(entry_bottom=[-2.45, 1.0], exit_top=[-2.55, 4.4], merge=[-4.5, 3.6], length_m=6.4, replaces_B_m=14.0, width_m=[0.6, 1.0]),
           width_m=dict(min=round(float((L+R).min()), 2), median=round(float(np.median(L+R)), 2)))
for name, im_ in [('FinalIsland', img), ('FinalIslandB', blk)]:
    d = OUT/'maps'/name; d.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(d/f'{name}_map.png'), im_)
    (d/f'{name}_map.yaml').write_text(f'image: {name}_map.png\nresolution: 0.05\norigin:\n- {ox}\n- {oy}\n- 0.0\nnegate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.196\n')
    np.savetxt(d/f'{name}_centerline.csv', cl, delimiter=',', fmt='%.5f')
    (d/'provenance.json').write_text(json.dumps(dict(src=str(SRC), src_sha_map_sim=hashlib.sha256((SRC/'map_sim.png').read_bytes()).hexdigest(),
        note=('실제 지도, 지름길 열림' if name == 'FinalIsland' else '계획 전용: 지름길 입구 두 곳을 3픽셀 가상 벽으로 막음'), sections=sec), ensure_ascii=False, indent=1))
json.dump(sec, open(OUT/'sections.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(sec, ensure_ascii=False, indent=1))
