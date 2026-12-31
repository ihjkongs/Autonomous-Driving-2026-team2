"""F75/F76 자료 A 묶기(12/17): A_*.npz(위치 맞춤 + 깨끗한 렌더) → 4프레임 묶음(연속 4프레임, 모두 맞춤 오차 < 0.04) → y = T(깨끗한 묶음), yr = T(실차 묶음).
검증 랩(학습 제외): F62 lim8 t 58.78–69.72, F65 2218 t 38–49. python -I build_A.py TEACHER_TS OUTPREFIX"""
import sys, numpy as np, torch
torch.set_num_threads(4)
D = '/home/rtoslab/workspace/2026-2-rccar/Autonomous-Driving-2026-team2/.local/hj/261215/finalmap/realgap/distill/'
T = torch.jit.load(sys.argv[1]).eval(); OUT = sys.argv[2]
VAL = {'hj1216_F62_lim8_2214': (58.78, 69.72), 'hj1216_F65_solo_lim8_2218': (38., 49.)}
acc = {'train': [], 'val': []}
for b in ('hj1216_F62_lim8_2214', 'hj1216_F62_lim5_2213', 'hj1216_F65_solo_lim8_2218'):
    L = np.load(D + f'A_{b}.npz'); idx = L['idx']; c = L['cost']; t = L['t']; R = L['real']; CL = L['clean']; v = L['v']
    k = np.arange(3, len(idx)); ok = (idx[k] - idx[k - 3] == 3) & (c[k] < .04) & (c[k - 1] < .04) & (c[k - 2] < .04) & (c[k - 3] < .04); k = k[ok]
    xr = np.stack([R[k - 3 + j] for j in range(4)], 1).reshape(len(k), -1); xc = np.stack([CL[k - 3 + j] for j in range(4)], 1).reshape(len(k), -1)
    with torch.no_grad():
        y = torch.cat([T(torch.from_numpy(xc[i:i + 512])) for i in range(0, len(k), 512)]).numpy(); yr = torch.cat([T(torch.from_numpy(xr[i:i + 512])) for i in range(0, len(k), 512)]).numpy()
    vl = (t[k] >= VAL[b][0]) & (t[k] < VAL[b][1]) if b in VAL else np.zeros(len(k), bool)
    for nm, m in (('train', ~vl), ('val', vl)):
        if m.any(): acc[nm].append(dict(xr=xr[m].astype(np.float16), xc=xc[m].astype(np.float16), y=y[m], yr=yr[m], v=v[k][m], t=t[k][m], bag=np.array([b] * int(m.sum()))))
    print(b, 'stacks', len(k), 'val', int(vl.sum()), 'T(clean) speed', y[:, 1].mean().round(3), 'T(real)', yr[:, 1].mean().round(3), flush=True)
for nm, L in acc.items():
    np.savez(OUT + f'_{nm}.npz', **{key: np.concatenate([x[key] for x in L]) for key in L[0]}); n = sum(len(x['y']) for x in L)
    yy = np.concatenate([x['y'] for x in L]); yr = np.concatenate([x['yr'] for x in L]); print(nm, n, 'T(clean) speed', yy[:, 1].mean().round(3), 'T(real)', yr[:, 1].mean().round(3), 'steer MAE T(real) vs T(clean)', np.abs(yr[:, 0] - yy[:, 0]).mean().round(4))
