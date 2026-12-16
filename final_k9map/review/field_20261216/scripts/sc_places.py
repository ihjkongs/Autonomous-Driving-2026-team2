"""Picture of a shortcut drive around the channel (read only): every pass of the cap 6 drive, the last pass of the cap 8 drive with the scan at the moment the VESC link was lost, places under 3 cm.
usage: sc_places.py OUT.png"""
import sys, os, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import localize as Z
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
for n in ('NanumGothic', 'Noto Sans CJK KR', 'Noto Sans CJK JP'):
    if any(f.name == n for f in fm.fontManager.ttflist): plt.rcParams['font.family'] = n; break
plt.rcParams['axes.unicode_minus'] = False
S = os.environ.get('S', '/tmp/claude-1000/s/723778740543/scratchpad'); A = np.load(S + '/r20s_2207.npz')['A']; B = np.load(S + '/r20s_2211.npz')['A']; F = Z.F; X0, X1, HW = F.BOX
fig, ax = plt.subplots(figsize=(11, 9.5)); ax.imshow(~Z.occ, origin='lower', extent=[Z.OX, Z.OX + Z.W * Z.RES, Z.OY, Z.OY + Z.H * Z.RES], cmap='gray', vmin=-1.2, vmax=1)
A = A[(A[:, 0] > 17.4) & (A[:, 0] < 92.6) & (A[:, 6] < .09)]; m = (A[:, 3] > -8) & (A[:, 4] < 6); ax.plot(A[m, 3], A[m, 4], '.', ms=4, color='#2a78d6', label='상한 6 (6바퀴)')
t0 = 22.9; d = F.load(os.path.expanduser('~/projects/drive_final_R20s_cson_limit8_a4_d7_cpu_20261216_221129')); t = d['scan_t'] - d['scan_t'][0]; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); P = []
for i in np.flatnonzero((t > 23.65) & (t < 24.48)): s, l, b, e = Z.loc(d['scan'][i].astype(float), th); P.append((t[i], *b, e))
P = np.array(P); g = (P[:, 4] < .07) & (P[:, 1] > -9) & (P[:, 1] < -3); ax.plot(P[g, 1], P[g, 2], 'o', ms=4, color='#e34948', label='상한 8, 마지막 0.8초')
k = np.argmin(abs(P[:, 0] - 24.217)); _, x, y, h, _ = P[k]; c, s = math.cos(h), math.sin(h); R = np.array([[c, -s], [s, c]]); r = d['scan'][np.argmin(abs(t - P[k, 0]))].astype(float); ok = (r > .06) & (r < 8); q = np.c_[r * np.cos(th), r * np.sin(th)][ok] @ R.T + [x, y]
ax.plot(*q.T, '.', ms=3, color='#eb6834', label='끊긴 순간의 LiDAR(벽)'); bx = np.array([[X0, -HW], [X1, -HW], [X1, HW], [X0, HW], [X0, -HW]]) @ R.T + [x, y]; ax.plot(*bx.T, '-', lw=2, color='#e34948')
ax.annotate('① 상한 8: 모터 제어기 신호 끊김\n오른쪽 벽 돌출부까지 8cm, 3.9m/s', (bx[1, 0], bx[1, 1]), (-7.8, -1.75), arrowprops=dict(arrowstyle='->'), fontsize=12)
for n, (px, py), tx in (('② 상한 6 둘째 바퀴: 왼쪽 벽 접촉\n(0–3cm, 0.8초, 바퀴 거의 멈춤)', (-2.95, 2.0), (-7.4, 2.35)), ('③ 상한 6 통로 출구: 매 바퀴 왼쪽 3–6cm\n(두 번은 3cm 이하)', (-2.95, 4.0), (-7.4, 4.3))): ax.annotate(n, (px, py), tx, arrowprops=dict(arrowstyle='->'), fontsize=12)
ax.set_xlim(-8, -1); ax.set_ylim(-2, 5.6); ax.set_aspect('equal'); ax.set_xlabel('x (m)'); ax.set_ylabel('y (m)'); ax.legend(loc='lower right', fontsize=11); ax.set_title('R20s 실차 (12/16 22:07 상한 6, 22:11 상한 8): 통로 주변', fontsize=14); plt.tight_layout(); plt.savefig(sys.argv[1], dpi=80)
