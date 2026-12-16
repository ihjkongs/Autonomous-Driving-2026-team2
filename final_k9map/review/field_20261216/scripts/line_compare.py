"""Teacher line against the lines really driven, drawn on the map (read only).  Poses are the map-matched LiDAR poses of lap_profile.py; frames with a bad fit or a wrong place are left out, so a lap can have gaps.
usage: line_compare.py OUT_PREFIX LINE.npz NAME=TRACK.npz[:color] [...]      env MAPV = map whose walls are drawn (default FinalIsland_20261216_out_e)   writes OUT_PREFIX_track.png, OUT_PREFIX_corner.png, OUT_PREFIX.txt"""
import sys, os, io, contextlib, numpy as np
a = sys.argv; sys.argv = ['zone_pass', a[3].split('=')[1].split(':')[0]]
with contextlib.redirect_stdout(io.StringIO()): import zone_pass as Z
import localize as LZ, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; from PIL import Image; from scipy.spatial import cKDTree; from matplotlib import font_manager as fm
for f in ('/usr/share/fonts/truetype/nanum/NanumSquareRoundB.ttf', '/usr/share/fonts/truetype/nanum/NanumSquareRoundR.ttf'):
    if os.path.exists(f): fm.fontManager.addfont(f); FN = fm.FontProperties(fname=f).get_name()
plt.rcParams.update({'font.family': FN, 'axes.unicode_minus': False, 'font.size': 12, 'text.color': '#191919', 'axes.labelcolor': '#666666', 'xtick.color': '#666666', 'ytick.color': '#666666', 'axes.edgecolor': '#c2c2c2'})
INK, COL = '#191919', ['#257de0', '#f47230', '#00b894']; cl, TH, SS, tr = LZ.cl, LZ.TH, LZ.S, cKDTree(LZ.cl); MV = os.environ.get('MAPV', 'FinalIsland_20261216_out_e')
im = np.asarray(Image.open(LZ.M.replace(LZ.MN + '/' + LZ.MN, MV + '/' + MV) + 'map.png').convert('L'))[::-1] > 128; H, W = im.shape; X = LZ.OX + (np.arange(W) + .5) * LZ.RES; Y = LZ.OY + (np.arange(H) + .5) * LZ.RES
P = np.load(a[2])['P']; _, kp = tr.query(P); ps = SS[kp]; pl = -(P[:, 0] - cl[kp, 0]) * np.sin(TH[kp]) + (P[:, 1] - cl[kp, 1]) * np.cos(TH[kp]); R = []
for i, x in enumerate(a[3:]):
    n, f = x.split('='); A = np.load(f)['A']; s = Z.steady_s(A); d = np.abs((s - A[:, 1] + Z.L / 2) % Z.L - Z.L / 2); g = (A[:, 6] < .04) & (d < .8) & (A[:, 10] > 1.2); R.append((n, A[g], s[g], COL[i]))
def base(ax):
    ax.contourf(X, Y, im.astype(float), levels=[.5, 1.5], colors=['#f1f1f1']); ax.contour(X, Y, im.astype(float), levels=[.5], colors=['#9c9c9c'], linewidths=1.2); ax.set_aspect('equal'); ax.spines[['top', 'right']].set_visible(False)
def laps(ax, A, c, lw):
    br = np.r_[0, np.flatnonzero((np.diff(A[:, 0]) > .12) | (np.hypot(*np.diff(A[:, 3:5], axis=0).T) > .7)) + 1, len(A)]; first = True
    for u, v in zip(br[:-1], br[1:]):
        if v - u > 1: ax.plot(A[u:v, 3], A[u:v, 4], color=c, lw=lw, alpha=.75, solid_capstyle='round')
def at(q, off=0.): k = np.argmin(abs(SS - q)); return cl[k] + off * np.array([-np.sin(TH[k]), np.cos(TH[k])])
def legend(ax, **k):
    h = [plt.Line2D([], [], color=INK, lw=2.4, ls=(0, (5, 2)), label='교사 계획선')] + [plt.Line2D([], [], color=c, lw=2, label=n + ' 실차(바퀴마다 한 줄)') for n, _, _, c in R]; ax.legend(handles=h, frameon=False, labelcolor='#191919', **k)
C = np.r_[P, P[:1]]
def arrows(ax, qs):
    for q in qs: p, e = at(q, 0), at(q + .5, 0); ax.annotate('', xy=e, xytext=p, arrowprops=dict(arrowstyle='-|>', color='#9c9c9c', lw=1.2))
free = np.argwhere(im); xl = X[[free[:, 1].min(), free[:, 1].max()]] + [-.6, .6]; yl = Y[[free[:, 0].min(), free[:, 0].max()]] + [-.6, .6]
w = 16; fig, ax = plt.subplots(figsize=(w, w * np.diff(yl)[0] / np.diff(xl)[0] + .9)); base(ax)
for n, A, s, c in R: laps(ax, A, c, 1.3)
ax.plot(C[:, 0], C[:, 1], color=INK, lw=2, ls=(0, (5, 2)), zorder=5); arrows(ax, (1, 23, 47)); ax.set_xlim(xl); ax.set_ylim(yl); ax.set_xlabel('지도 x (m)'); ax.set_ylabel('지도 y (m)')
for q, t in ((10., '첫 굽이'), (15.3, '다음 좌회전'), (22., 'S자'), (36., '헤어핀')): p = at(q, 0.); ax.annotate(t, p, xytext=at(q, -1.5 if q < 25 else 1.3), color=INK, ha='center', va='center', fontsize=13, arrowprops=dict(arrowstyle='-', color='#c2c2c2'), bbox=dict(fc='white', ec='none', pad=1.5))
ax.set_title(''); fig.suptitle('교사 계획선과 실제 주행선, 트랙 전체', x=.01, ha='left', fontsize=17); legend(ax, loc='upper center', bbox_to_anchor=(.5, -.09), ncol=3); fig.tight_layout(rect=(0, 0, 1, .99)); fig.savefig(a[1] + '_track.png', dpi=110); plt.close(fig)
s0, s1 = 7., 21.5; q = (SS >= s0) & (SS <= s1); x0, x1 = cl[q, 0].min() - 1.2, cl[q, 0].max() + 1.2; y0, y1 = cl[q, 1].min() - 1.2, cl[q, 1].max() + 1.2
fig, (ax, bx) = plt.subplots(2, 1, figsize=(12, 15.5), gridspec_kw=dict(height_ratios=[1.75, 1])); base(ax)
for n, A, s, c in R: g = (s > s0 - 2) & (s < s1 + 2); laps(ax, A[g], c, 1.6)
g = (ps > s0 - 2) & (ps < s1 + 2); br = np.split(np.flatnonzero(g), np.flatnonzero(np.diff(np.flatnonzero(g)) > 1) + 1)
for k in br: ax.plot(P[k, 0], P[k, 1], color=INK, lw=2.8, ls=(0, (5, 2)), zorder=5)
for v in range(8, 22, 2): p = at(v, 0); ax.plot(*p, 'o', ms=4, color='#666666', zorder=6); ax.annotate('s %d' % v, at(v, .17), ha='center', va='center', fontsize=10.5, color='#666666')
arrows(ax, (9., 15.)); ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_xlabel('지도 x (m)'); ax.set_ylabel('지도 y (m)'); legend(ax, loc='upper left', bbox_to_anchor=(-.02, 1.075), ncol=3); B = np.arange(s0, s1 + .01, .5); T = ['s       ' + ' '.join('%5.1f' % b for b in B)]
def wall(b, sg):
    k = np.argmin(abs(SS - b)); n = np.array([-np.sin(TH[k]), np.cos(TH[k])])
    for r in np.arange(0, 2.5, .02):
        p = cl[k] + sg * r * n; i, j = int((p[1] - LZ.OY) / LZ.RES), int((p[0] - LZ.OX) / LZ.RES)
        if not im[i, j]: break
    return sg * r
F = np.arange(s0, s1 + .01, .1); wl, wr = np.array([wall(b, 1) for b in F]), np.array([wall(b, -1) for b in F]); bx.fill_between(F, wl, 1.6, color='#e7e7e7', lw=0); bx.fill_between(F, -1.6, wr, color='#e7e7e7', lw=0); bx.axhline(0, color='#c2c2c2', lw=1)
med = lambda s, l: np.array([np.median(l[abs(s - b) < .3]) if (abs(s - b) < .3).sum() > 2 else np.nan for b in B]); tm = med(ps, pl); bx.plot(B, tm, color=INK, lw=2.6, ls=(0, (5, 2)), zorder=5); T.append('teacher ' + ' '.join('%+5.2f' % v for v in tm))
for n, A, s, c in R: v = med(s, A[:, 2]); bx.plot(B, v, color=c, lw=2.2); T.append('%-8s' % n[:8] + ' '.join('%+5.2f' % z for z in v)); T.append('  minus  ' + ' '.join('%+5.2f' % z for z in v - tm))
bx.set_xlim(s0, s1); bx.set_ylim(-1.05, 1.05); bx.set_xlabel('코스를 따라간 거리 s (m)'); bx.set_ylabel('중심선에서 벗어난 거리 (m)'); bx.spines[['top', 'right']].set_visible(False); bx.text(s0 + .15, .97, '왼쪽(좌회전의 안쪽)', color='#666666', va='top'); bx.text(s0 + .15, -.97, '오른쪽(좌회전의 바깥쪽)', color='#666666', va='bottom'); bx.axvspan(13, 17, color='#257de0', alpha=.06, lw=0); bx.text(15, .97, '다음 좌회전', ha='center', va='top', color=INK); bx.set_title('좌우 위치 비교(실차는 바퀴들의 중앙값, 회색은 벽)', loc='left', fontsize=13)
fig.suptitle('첫 굽이와 다음 좌회전: 교사 계획선과 실제 주행선', x=.01, ha='left', fontsize=17); fig.tight_layout(rect=(0, 0, 1, .985)); fig.savefig(a[1] + '_corner.png', dpi=110); open(a[1] + '.txt', 'w').write('\n'.join(T) + '\n'); print('\n'.join(T))
