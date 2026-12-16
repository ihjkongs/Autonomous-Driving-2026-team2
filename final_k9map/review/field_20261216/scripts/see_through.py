"""Where does the real LiDAR see past the sim map's walls? (no driving sim) All frames of the field bags with a good map match: beams whose recorded
range is > 0.3 m longer than the ray-cast one, collected at the sim hit cell. usage: see_through.py OUT.png TRACK.npz:BAG [TRACK.npz:BAG ...]"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import real_vs_sim_scan as X
from scipy.ndimage import label, binary_dilation
Z, GB = X.Z, X.GB; H, W = X.occ.shape; N = np.zeros((H, W)); T = np.zeros((H, W)); SH = np.zeros((H, W)); RP = []
for a in sys.argv[2:]:
    npz, b = a.split(':'); d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); A = np.load(npz)['A']; t = d['scan_t'] - d['scan_t'][0]; A = A[(A[:, 6] < .025) & (A[:, 10] > .5)][::4]
    for q in A:
        i = np.argmin(abs(t - q[0])); r = np.nan_to_num(GB.to_obs(d['amin'], d['inc'], d['scan'][i]).astype(float), nan=30., posinf=30.); s = X.cast(q[3:6]); m = (s < 8) & (r > .05); an = q[5] + X.ANG
        ii = np.clip(((q[4] + s * np.sin(an) - Z.OY) / Z.RES).astype(int), 0, H - 1); jj = np.clip(((q[3] + s * np.cos(an) - Z.OX) / Z.RES).astype(int), 0, W - 1)
        np.add.at(N, (ii[m], jj[m]), 1); g = m & (r > s + .3) & (r < 29); np.add.at(T, (ii[g], jj[g]), 1); h = m & (r < s - .3); np.add.at(SH, (ii[h], jj[h]), 1); RP.append(np.c_[q[3] + r[g] * np.cos(an[g]), q[4] + r[g] * np.sin(an[g])])
fr = np.where(N >= 15, T / np.maximum(N, 1), 0); print('beams %d, longer by > 0.3 m %.1f%%, shorter %.1f%%' % (N.sum(), 100 * T.sum() / N.sum(), 100 * SH.sum() / N.sum()))
bad = (fr > .5); lb, n = label(binary_dilation(bad, iterations=3)); out = []
for k in range(1, n + 1):
    m = (lb == k) & bad; i, j = np.nonzero(m); x, y = Z.OX + (j + .5) * Z.RES, Z.OY + (i + .5) * Z.RES; c = np.argmin(np.hypot(Z.cl[:, 0] - x.mean(), Z.cl[:, 1] - y.mean())); out.append((T[m].sum(), x.mean(), y.mean(), np.ptp(x) + .05, np.ptp(y) + .05, Z.S[c], fr[m].mean(), m.sum()))
out.sort(reverse=True); print('wall places the real LiDAR sees through in > 50%% of the beams: %d clusters, %.0f%% of all longer beams' % (n, 100 * sum(o[0] for o in out) / T.sum()))
for o in out[:14]: print('  beams %6d  x %.2f y %.2f  size %.2f x %.2f m  nearest s %.1f  seen through %.0f%%  cells %d' % (o[0], *o[1:6], 100 * o[6], o[7]))
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(15, 7)); e = [Z.OX, Z.OX + W * Z.RES, Z.OY, Z.OY + H * Z.RES]; ax.imshow(~X.occ, origin='lower', extent=e, cmap='gray', vmin=-.6, vmax=1); P = np.concatenate(RP)[::25]; ax.plot(P[:, 0], P[:, 1], '.', ms=1, color='tab:blue', alpha=.3, label='real hit points behind a map wall')
i, j = np.nonzero(bad); ax.plot(Z.OX + (j + .5) * Z.RES, Z.OY + (i + .5) * Z.RES, 's', ms=3, color='tab:red', label='map wall seen through > 50 %')
for s in range(0, 51, 5): c = np.argmin(abs(Z.S - s)); ax.text(*Z.cl[c], str(s), fontsize=9, color='tab:green')
ax.set_xlim(Z.cl[:, 0].min() - 2, Z.cl[:, 0].max() + 2); ax.set_ylim(Z.cl[:, 1].min() - 2, Z.cl[:, 1].max() + 2); ax.set_aspect('equal'); ax.legend(loc='lower right'); ax.set_xlabel('x (m)'); ax.set_ylabel('y (m)'); ax.set_title('Map walls the real LiDAR sees through (green numbers: centre-line s)'); fig.tight_layout(); fig.savefig(sys.argv[1], dpi=90)
