"""Would the node's close-range stop fire on the shortcut walls? (laptop, geometry only, no driving sim)
(1) real LiDAR: survey frames recorded inside the channel (12/15, runs 3 and 4), steering taken from the driven path curvature;
(2) rays cast on the three wall maps from poses on the planned race line, steering from the line curvature, also 8 cm left / right of it.
A stop needs >= 8 beams in the box on 3 frames in a row AND speed <= 2.0 m/s. Box: gap 0.5 m, half width 0.15 m, FOV 50 (60 for comparison); bumper 0.22 m ahead of the
LiDAR for the real frames, and for (2) the simulator's geometry (LiDAR 0.155 m ahead of the line point, bumper 0.13 m), which is what W020 counts.
usage: channel_stop_check.py SV_POSE.npz SV_SCAN.npz"""
import sys, os, math, numpy as np
from PIL import Image
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')); sys.path.insert(0, R + '/overlay/files/src/f1tenth')
import mzK_closestop as CS
M = R + '/overlay/files/src/f1tenth/installation/maps/'; OX, OY, RES = -19.275, -2.025, .05
p = np.load(sys.argv[1]); z = np.load(sys.argv[2]); th = z['th']
def st(k, v=1.5): return math.atan(.33 * k)          # rule uses kappa = tan(steer) / 0.33
for fov in (60., 50.):
    c = CS.CloseStop(bumper=.22, fov_deg=fov); print('== FOV %.0f, real survey frames' % fov)
    for e in (3, 4):
        s = p['ep'] == e; x, y, a, t, sc = p['x'][s], p['y'][s], np.unwrap(p['yaw'][s]), p['t'][s], z['scan'][s]; o = []
        for i in range(2, len(x) - 2):
            d = np.hypot(x[i + 2] - x[i - 2], y[i + 2] - y[i - 2])
            if d < .08 or not (.6 < y[i] < 4.9) or not -3.6 < x[i] < -1.8: continue
            k = (a[i + 2] - a[i - 2]) / d; r = np.interp(CS.ANG, th, np.where(np.isfinite(sc[i]), sc[i], 30.)); o.append((c.hits(r, st(np.clip(k, -1.5, 1.5))), round(float(x[i]), 2), round(float(y[i]), 2), round(float(k), 2)))
        b = [q for q in o if q[0] >= 8]; print(' run %d: frames %d, with a hit %d; largest %s' % (e, len(o), len(b), sorted(b, reverse=True)[:4]))
L = np.load(M + 'FinalIsland_20261216_sc/FinalIsland_20261216_sc_line.npz'); P, V, K = L['P'], L['v'], L['kap']; H = np.arctan2(*(np.roll(P, -1, 0) - np.roll(P, 1, 0)).T[::-1]); S = np.r_[0, np.cumsum(L['ds'])[:-1]]
K = np.convolve(np.r_[K[-2:], K, K[:2]], np.ones(5) / 5, 'valid')
def cast(free, x, y, a):
    d = np.arange(.05, 12., .02); X = x + d[None] * np.cos(a + CS.ANG)[:, None]; Y = y + d[None] * np.sin(a + CS.ANG)[:, None]; j = np.clip(((X - OX) / RES).astype(int), 0, free.shape[1] - 1); i = np.clip(((Y - OY) / RES).astype(int), 0, free.shape[0] - 1)
    w = ~free[i, j]; return np.where(w.any(1), d[w.argmax(1)], 30.)
for fov in (60., 50.):
    c = CS.CloseStop(bumper=.13, fov_deg=fov); print('== FOV %.0f, race line on the maps (all of the lap, steering = line curvature)' % fov)
    for n in ('sc', 'sc_d', 'sc_e'):
        free = np.asarray(Image.open(M + 'FinalIsland_20261216_%s/FinalIsland_20261216_%s_map.png' % (n, n)).convert('L'))[::-1] > 128
        for off in (0., .08, -.08):
            h = np.array([c.hits(cast(free, P[i, 0] - off * math.sin(H[i]) + .155 * math.cos(H[i]), P[i, 1] + off * math.cos(H[i]) + .155 * math.sin(H[i]), H[i]), st(K[i])) for i in range(len(P))]); b = (h >= 8); q = b & (V <= 2.1)
            g = [s for s in np.split(np.flatnonzero(b), np.flatnonzero(np.diff(np.flatnonzero(b)) > 1) + 1) if len(s)]
            print(' %-5s offset %+.2f: points with a hit %d/%d, also slow (plan <= 2.1 m/s) %d | %s' % (n, off, b.sum(), len(P), q.sum(), ' '.join('(%.1f,%.1f)-(%.1f,%.1f) plan %.1f-%.1f m/s max %d beams' % (*P[s[0]], *P[s[-1]], V[s].min(), V[s].max(), h[s].max()) for s in g)))
