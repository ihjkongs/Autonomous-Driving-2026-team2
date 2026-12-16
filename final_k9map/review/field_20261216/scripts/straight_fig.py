"""Figure for the 12/17 01:17 drive: where the wall moved at the start of the long straight, and what the model asks for there (read only).   usage: straight_fig.py OUT.png STRAIGHT_RUN.txt REF=BAG:TRACK.npz NEW=BAG:TRACK.npz"""
import sys, os, re, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); out, txt = sys.argv[1:3]; args = sys.argv[3:5]; import wall_shift as W
FN = 'DejaVu Sans'
for f in ('/usr/share/fonts/truetype/nanum/NanumSquareRoundB.ttf', '/usr/share/fonts/truetype/nanum/NanumSquareRoundR.ttf'):
    if os.path.exists(f): fm.fontManager.addfont(f); FN = fm.FontProperties(fname=f).get_name()
plt.rcParams.update({'font.family': FN, 'axes.unicode_minus': False, 'font.size': 12, 'axes.edgecolor': '#c2c2c2', 'xtick.color': '#666666', 'ytick.color': '#666666', 'axes.labelcolor': '#666666', 'text.color': '#191919'})
BL, OR, GR, GY = '#257de0', '#f47230', '#00b894', '#9c9c9c'; L = [W.load(a) for a in args]; th = L[0][3]; A0, S0 = L[0][1:3]; A1, S1 = L[1][1:3]
g0 = np.flatnonzero((A0[:, 1] > 43) & (A0[:, 1] < 49.5) & (A0[:, 6] < .03)); P0 = np.vstack([W.pts(S0[i], th, 5.) @ W.T(A0[i, 3:6])[0].T + A0[i, 3:5] for i in g0]); P1 = []
for k in np.flatnonzero((A1[:, 1] > 43) & (A1[:, 1] < 49.5)):
    i = g0[np.argmin(abs(A0[g0, 1] - A1[k, 1]))]; pa, pb = A0[i, 3:6], A1[k, 3:6]; Q, N = W.dense(W.pts(S0[i], th)); c, s = np.cos(pa[2]), np.sin(pa[2]); d = pb[:2] - pa[:2]; x, e = W.icp(Q, N, W.cKDTree(Q), W.pts(S1[k], th)[::2], np.array([c * d[0] + s * d[1], -s * d[0] + c * d[1], pb[2] - pa[2]]))
    if e < .008: B = W.pts(S1[k], th, 5.); R, o = W.T(x); P1.append((B @ R.T + o) @ W.T(pa)[0].T + pa[:2])
P1 = np.vstack(P1); f, ax = plt.subplots(2, 1, figsize=(13, 10.5), gridspec_kw=dict(height_ratios=[1, 1.35], hspace=.34)); a = ax[0]
for q, c, l in ((P0, BL, '12/16 19:56'), (P1, OR, '12/17 01:17')): a.plot(q[:, 0], q[:, 1], '.', ms=1.6, color=c, alpha=.35); a.plot([], [], 'o', ms=7, color=c, label=l)
a.set_aspect('equal'); a.set_xlim(-16.2, -6.2); a.set_ylim(-1.5, 1.75); a.set_xlabel('지도 x (m)'); a.set_ylabel('지도 y (m)'); a.legend(loc='lower left', frameon=True, framealpha=.95, edgecolor='#e7e7e7', ncol=2, fontsize=11); a.set_title('긴 직선 초반의 벽(LiDAR로 본 실제 위치)', loc='left', fontsize=14)
a.annotate('진행 방향', (-8.6, .1), xytext=(-10.6, .1), arrowprops=dict(arrowstyle='-|>', color='#666666'), va='center', color='#666666'); p = W.Z.cl[np.argmin(abs(W.Z.S - 47))]; a.annotate('왼쪽 벽이 15–18cm 안으로 들어옴', (p[0], p[1] + .78), xytext=(p[0], 1.55), ha='center', arrowprops=dict(arrowstyle='-|>', color='#191919'), fontsize=12)
T = open(txt).read().split('\n'); R = {}
for i, l in enumerate(T):
    if ': passes' in l: R[l.split(':')[0]] = {w[3:18].strip(): np.array(w[18:].split(), float) for w in T[i + 1:i + 9] if w.startswith('   ') and len(w) > 30}
b = ax[1]; b.axvspan(-13.5, -10.5, color='#fff1e9', lw=0); b.text(-12, 8.05, '벽이 바뀐 곳', ha='center', fontsize=12)
for n, c, l, ls in (('R19s_1956', BL, 'R19s 19:56 (옛 벽, 접촉 0)', '-'), ('R19s_0022', GY, 'R19s 00:22 (박스 ㅁ)', '-'), ('R19s_0117', OR, 'R19s 01:17 (박스 ㄷ)', '-'), ('R21_2331', GR, 'R21 상한 6 23:31 (바뀐 벽, 접촉 0)', '-')): x = -np.array(R[n]['to the bend (m)'], float) if 'to the bend (m)' in R[n] else -np.arange(18, -1, -1.); b.plot(x, R[n]['model target'], color=c, lw=2.4, label=l)
b.set_xlim(-17, 0); b.set_ylim(1.5, 8.6); b.set_xticks(range(-16, 1, 2)); b.set_xticklabels([str(-v) for v in range(-16, 1, 2)]); b.set_xlabel('첫 굽이까지 남은 거리 (m)'); b.set_ylabel('모델이 요구한 속도 (m/s)'); b.grid(axis='y', color='#ececec'); b.set_axisbelow(True); b.legend(loc='lower right', bbox_to_anchor=(.93, .02), frameon=False, fontsize=11.5); b.set_title('모델의 목표 속도(바퀴마다 잰 값의 중앙값)', loc='left', fontsize=14)
for z in ax: z.spines[['top', 'right']].set_visible(False)
plt.savefig(out, dpi=100, bbox_inches='tight', facecolor='w'); print('points', len(P0), len(P1), FN)
