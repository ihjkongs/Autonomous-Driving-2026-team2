"""F75/F76 증류(12/17 02:15): 학생 S(교사 TS 가중치에서 시작, GPU Adam) ← S(지저분한 묶음) = T(깨끗한 묶음).
python distill.py TEACHER_TS INIT_TS A_PREFIX OUT_TS STEPS LR B_TAG [B_TAG ...]
배치 = 자료 A(실차 짝) 30 %(환경변수 DA_A로 바꿈) + 자료 B 깨끗한 묶음 15 % + 자료 B DR 묶음 55 %(4줄기 중 무작위). 손실 = Huber(조향, δ .05)·10 + Huber(속도, δ .5).
검증: A_val(떼어 둔 실차 랩) 속도 평균·차이 축소율·MAE·조향 MAE(교사 대비), B 마지막 작업자 1개(깨끗한 입력 보존)."""
import sys, json, glob, time, hashlib, numpy as np, torch
from torch.nn import functional as F
tp, ip, ap, out, steps, lr = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), float(sys.argv[6]); tags = sys.argv[7:]
D = '/home/rtoslab/workspace/2026-2-rccar/Autonomous-Driving-2026-team2/.local/hj/261215/finalmap/realgap/distill/'
dev = 'cuda'; torch.manual_seed(0); rng = np.random.default_rng(0)
ex = {'metadata.json': ''}; T = torch.jit.load(tp, map_location=dev, _extra_files=ex).eval(); meta = json.loads(ex['metadata.json'])
S = torch.jit.load(ip, map_location=dev); S.train()
for p in S.parameters(): p.requires_grad_(True)
A = np.load(ap + '_train.npz'); Av = np.load(ap + '_val.npz')
fs = sorted(f for t in tags for f in glob.glob(D + f'B_{t}_w*.npz')); vf = fs[-1]; tf = fs[:-1]
def loadB(f):
    z = np.load(f); off = z['ep_off']; ok = np.ones(len(z['y']), bool)
    for a in off[:-1]: ok[a:a + 3] = False      # 에피소드 첫 3걸음(이력이 첫 프레임 반복) 제외
    return dict(clean=z['clean'], dirty=z['dirty'], y=z['y'], idx=np.where(ok)[0])
BB = [loadB(f) for f in tf]; BV = loadB(vf); nB = sum(len(b['idx']) for b in BB)
print('A train', len(A['y']), 'A val', len(Av['y']), 'B files', len(tf), 'steps', nB, 'B val', len(BV['idx']), flush=True)
def bstack(b, ids, src):
    g = b['idx'][ids]; arr = b['clean'] if src < 0 else b['dirty'][src]
    return np.stack([arr[g - 3 + j] for j in range(4)], 1).reshape(len(g), -1), b['y'][g]
def batch(n):
    na = int(n * float(__import__('os').environ.get('DA_A', '.30'))); nc = int(n * .15); nd = n - na - nc; X = []; Y = []
    ia = rng.integers(0, len(A['y']), na); X.append(A['xr'][ia]); Y.append(A['y'][ia])
    w = np.array([len(b['idx']) for b in BB], float); w /= w.sum()
    for cnt, dirty in ((nc, False), (nd, True)):
        fi = rng.choice(len(BB), cnt, p=w)
        for k in np.unique(fi):
            m = int((fi == k).sum()); ids = rng.integers(0, len(BB[k]['idx']), m)
            if dirty:
                srcs = rng.integers(0, 4, m)
                for s_ in np.unique(srcs): x, y = bstack(BB[k], ids[srcs == s_], int(s_)); X.append(x); Y.append(y)
            else: x, y = bstack(BB[k], ids, -1); X.append(x); Y.append(y)
    X = torch.from_numpy(np.concatenate(X).astype(np.float32)).to(dev); Y = torch.from_numpy(np.concatenate(Y).astype(np.float32)).to(dev); return X, Y
def run(M, X):
    with torch.no_grad(): return torch.cat([M(torch.from_numpy(np.asarray(X[i:i + 1024], np.float32)).to(dev)) for i in range(0, len(X), 1024)]).cpu().numpy()
yv = Av['y']; yrv = Av['yr']; gapT = yv[:, 1].mean() - yrv[:, 1].mean(); BRK = (Av['v'] >= 5) & (yv[:, 1] < Av['v'] - 1); SLW = Av['v'] < 5   # 제동 구간 / 느린 구간
BVx, BVy = bstack(BV, np.arange(0, len(BV['idx']), 7), -1); BVd, _ = bstack(BV, np.arange(0, len(BV['idx']), 7), 2)
def evaluate(tag):
    S.eval(); s = run(S, Av['xr']); sc = run(S, BVx); sd = run(S, BVd); S.train()
    r = dict(tag=tag, S_real=round(float(s[:, 1].mean()), 3), T_real=round(float(yrv[:, 1].mean()), 3), T_clean=round(float(yv[:, 1].mean()), 3),
             gap_red=round(float(1 - (yv[:, 1].mean() - s[:, 1].mean()) / gapT), 3) if abs(gapT) > 1e-6 else None,
             sp_mae_S=round(float(np.abs(s[:, 1] - yv[:, 1]).mean()), 4), sp_mae_T=round(float(np.abs(yrv[:, 1] - yv[:, 1]).mean()), 4),
             st_mae_S=round(float(np.abs(s[:, 0] - yv[:, 0]).mean()), 4), st_mae_T=round(float(np.abs(yrv[:, 0] - yv[:, 0]).mean()), 4),
             simclean_sp_mae=round(float(np.abs(sc[:, 1] - BVy[:, 1]).mean()), 4), simclean_st_mae=round(float(np.abs(sc[:, 0] - BVy[:, 0]).mean()), 4),
             simdirty_sp_mae=round(float(np.abs(sd[:, 1] - BVy[:, 1]).mean()), 4),
             brake_S=round(float(s[BRK, 1].mean()), 3), brake_T_real=round(float(yrv[BRK, 1].mean()), 3), brake_T_clean=round(float(yv[BRK, 1].mean()), 3),
             slow_mae_S=round(float(np.abs(s[SLW, 1] - yv[SLW, 1]).mean()), 4), slow_mae_T=round(float(np.abs(yrv[SLW, 1] - yv[SLW, 1]).mean()), 4))
    print(json.dumps(r), flush=True); return r
opt = torch.optim.Adam([p for p in S.parameters() if p.requires_grad], lr=lr)
L2 = float(__import__('os').environ.get('DA_L2', '0')); P0 = [p.detach().clone() for p in T.parameters()]   # 2회차: 교사 가중치 쪽으로 묶기(L2-SP)
hist = [evaluate(0)]; t0 = time.time()
for it in range(1, steps + 1):
    X, Y = batch(512); P = S(X)
    ASY = float(__import__('os').environ.get('DA_ASYM', '1'))   # 2회차: 교사(깨끗)보다 빠르게 명령하면 ASY배 벌점(제동 구간 늦은 제동 막기)
    sw = torch.where(P[:, 1] > Y[:, 1], torch.full_like(Y[:, 1], ASY), torch.ones_like(Y[:, 1]))
    loss = 10. * F.huber_loss(P[:, 0], Y[:, 0], delta=.05) + (sw * F.huber_loss(P[:, 1], Y[:, 1], delta=.5, reduction='none')).mean()
    if L2 > 0: loss = loss + L2 * sum(((p - q) ** 2).sum() for p, q in zip(S.parameters(), P0))
    opt.zero_grad(); loss.backward(); opt.step()
    if it % 250 == 0 or it == steps: print('it', it, 'loss', round(float(loss), 5), round(time.time() - t0, 1), 's', flush=True); hist.append(evaluate(it))
S.eval(); S = S.cpu()
meta['hj_distill'] = dict(teacher=tp, teacher_sha256=hashlib.sha256(open(tp, 'rb').read()).hexdigest(), init=ip, steps=steps, lr=lr, B=tags, A=ap,
                          DA_A=__import__('os').environ.get('DA_A', '.30'), DA_L2=__import__('os').environ.get('DA_L2', '0'), DA_ASYM=__import__('os').environ.get('DA_ASYM', '1'), note='12/17 F75/F76 증류: S(실차·관측 DR 스캔) = T(같은 자세 깨끗한 스캔). 노드 8/4/7 행동 유지. 실차 확인 전 사용 금지.', val=hist[-1])
torch.jit.save(S, out, _extra_files={'metadata.json': json.dumps(meta)}); json.dump(hist, open(out + '.hist.json', 'w'))
print('saved', out, hashlib.sha256(open(out, 'rb').read()).hexdigest()[:12], flush=True)
