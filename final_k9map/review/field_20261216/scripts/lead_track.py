"""The other car in a two-car field recording, frame by frame (read only, no simulation). Beams much shorter than the map's own scan at
the map-matched pose are 'not on the map'; they are grouped into clusters in the map frame, clusters touching the map walls are dropped,
and all of them are tracked over time by nearest predicted position. A track counts as the other car only if it travels at least 1 m
(hose bumps and people standing still are 'not on the map' too); it is used only where it moves forward (0.6-8 m/s) ahead of us.
usage: OUT=LEAD.npz lead_track.py BAG TRACK.npz MAP.png        (TRACK.npz from lap_profile.py OUT=)
columns of L: t, own s, own lat, own x, y, theta, own wheel, command, steer, body clearance to anything, | lead x, y, s, lat (nan if not seen),
 nearest lead point to our body box (m), its bearing (deg), cluster width (m), beams, track id, its speed along the track (m/s)"""
import sys, os, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import real_vs_sim_scan as X
from PIL import Image
from scipy.ndimage import distance_transform_edt as edt
Z = X.Z; X0, X1, HW = Z.F.BOX
def clusters(r, th, sim, pose, rmax=6.):
    ok = np.isfinite(r) & (r > .05) & (r < rmax); m = ok & (r < sim - .25); j = np.flatnonzero(m); out = []
    if len(j) < 3: return out
    x, y = r * np.cos(th), r * np.sin(th); c, s = math.cos(pose[2]), math.sin(pose[2]); mx, my = pose[0] + c * x - s * y, pose[1] + s * x + c * y
    iw, jw = ((my[j] - Z.OY) / Z.RES).astype(int), ((mx[j] - Z.OX) / Z.RES).astype(int); j = j[X.DT[np.clip(iw, 0, X.H - 1), np.clip(jw, 0, X.W - 1)] > .12]      # beams ending on or at a wall are the wall
    if len(j) < 3: return out
    cut = np.flatnonzero((np.diff(j) > 4) | (np.hypot(np.diff(x[j]), np.diff(y[j])) > .18)) + 1
    for g in np.split(j, cut):
        if len(g) < 3: continue
        px, py = np.median(x[g]), np.median(y[g]); g = g[np.hypot(x[g] - px, y[g] - py) < .32]                             # the car is 0.45 m long: farther beams belong to something else
        if len(g) < 3: continue
        d = np.hypot(np.maximum(np.maximum(X0 - x[g], x[g] - X1), 0), np.maximum(abs(y[g]) - HW, 0)); k = g[np.argmin(d)]
        out.append((mx[g].mean(), my[g].mean(), d.min(), math.degrees(th[k]), math.hypot(x[g[0]] - x[g[-1]], y[g[0]] - y[g[-1]]), len(g)))
    return out
def proj(x, y):
    k = np.argmin(np.hypot(*(Z.cl - (x, y)).T)); return Z.S[k], -(x - Z.cl[k, 0]) * math.sin(Z.TH[k]) + (y - Z.cl[k, 1]) * math.cos(Z.TH[k])
def follow(d, A):     # every object is tracked at the same time; a track that never travels 1 m is part of the scene (hose bump, person standing)
    t = d['scan_t'] - d['scan_t'][0]; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); TR = []; live = []
    for n_, a in enumerate(A):
        if a[6] >= .06: continue
        i = np.argmin(abs(t - a[0])); r = d['scan'][i].astype(float); sim = np.interp(th, X.ANG, X.cast(a[3:6])); C = clusters(r, th, sim, a[3:6])
        live = [T for T in live if a[0] - T['t'] < 1.2]; used = set(); P = []
        for T in live:
            dt = a[0] - T['t']; q = T['p'] + T['v'] * min(dt, .6)
            for k, c in enumerate(C): P.append((math.hypot(c[0] - q[0], c[1] - q[1]), id(T), T, k, dt))
        done = set()
        for e, u, T, k, dt in sorted(P, key=lambda z: z[0]):
            if u in done or k in used or e > .30 + 1.2 * min(dt, .6): continue
            done.add(u); used.add(k); c = np.array(C[k][:2]); v = np.clip((c - T['p']) / max(dt, .02), -8, 8); T['v'] = .75 * T['v'] + .25 * v; T['p'] = c; T['t'] = a[0]; T['o'].append((n_, *C[k]))
        for k, c in enumerate(C):
            if k not in used and .06 < c[4] < .75: T = dict(p=np.array(c[:2]), v=np.zeros(2), t=a[0], o=[(n_, *c)]); TR.append(T); live.append(T)
    # spots where something stays put near a wall (hose bumps): a 'moving' observation on such a spot is not the car
    spot = [np.median(np.array(T['o'])[:, 1:3], 0) for T in TR if len(T['o']) >= 8 and np.hypot(*(np.array(T['o'])[:, 1:3] - np.median(np.array(T['o'])[:, 1:3], 0)).T).max() < .6]
    spot = np.array([p for p in spot if abs(proj(*p)[1]) > .45 and sum(np.hypot(*(p - q)) < .4 for q in spot) >= 3] or [(1e9, 1e9)])
    L = np.full((len(A), 20), np.nan); L[:, :10] = A[:, [0, 1, 2, 3, 4, 5, 10, 11, 12, 7]]; L[:, 18:] = 0; tid = 0
    for T in TR:
        O = np.array(T['o'])
        if len(O) < 8: continue
        xy = O[:, 1:3]; q = O[:, 0].astype(int); sm = np.array([np.median(xy[max(0, j - 3):j + 4], 0) for j in range(len(xy))]); far = np.hypot(*(sm - sm[0]).T).max()
        if far < 1.0 or far / max(A[q[-1], 0] - A[q[0], 0], .3) < .25: continue
        sc = np.array([proj(*c)[0] for c in sm]); us = np.unwrap(sc * 2 * np.pi / Z.L) * Z.L / 2 / np.pi; tt = A[q, 0]; tid += 1
        for n_, (j, o) in enumerate(zip(q, O)):
            m = abs(tt - tt[n_]) < .45; along = np.polyfit(tt[m] - tt[n_], us[m], 1)[0] if m.sum() > 4 and np.ptp(tt[m]) > .25 else 0.
            s_, l_ = proj(o[1], o[2]); gap = (s_ - A[j, 1] + Z.L / 2) % Z.L - Z.L / 2
            if not (.6 < along < 8.) or not (.2 < gap < 8.) or abs(l_) > .7 or o[5] > .58 or o[6] < 4 or np.hypot(*(spot - (o[1], o[2])).T).min() < .35: continue      # the lead car drives forward, ahead of us, inside the track
            if np.isfinite(L[j, 14]) and L[j, 14] <= o[3]: continue
            L[j, 10:20] = [o[1], o[2], s_, l_, *o[3:7], tid, along]
    f = np.flatnonzero(np.isfinite(L[:, 14])); drop = []      # a lone frame whose distance jumps (the car merged with a wall, or a hose bump) is dropped
    for j in f:
        m = f[(abs(L[f, 0] - L[j, 0]) < .3) & (f != j)]
        if len(m) < 3 or abs(np.median(L[m, 14]) - L[j, 14]) > .35 or np.median(np.hypot(L[m, 10] - L[j, 10], L[m, 11] - L[j, 11])) > 1.2: drop.append(j)
    L[drop, 10:18] = np.nan; L[drop, 18:] = 0
    return L
if __name__ == '__main__':
    b, npz, mp = sys.argv[1:4]; X.DT = edt(~(np.asarray(Image.open(mp).convert('L'))[::-1] <= 128)) * Z.RES
    d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); A = np.load(npz)['A']; L = follow(d, A); fin = np.isfinite(L[:, 10])
    print(b[12:], '| frames %d, lead car seen in %d (%.0f%%), tracks %d' % (len(L), fin.sum(), 100 * fin.mean(), len(np.unique(L[fin, 18]))))
    for k in np.unique(L[fin, 18]):
        m = fin & (L[:, 18] == k)
        if m.sum() > 8: print('  track %3d: %.1f-%.1f s, %d frames, along %.1f m/s, s %.1f -> %.1f, nearest %.2f m, width p50 %.2f' % (k, L[m, 0][0], L[m, 0][-1], m.sum(), np.median(L[m, 19]), L[m, 12][0], L[m, 12][-1], L[m, 14].min(), np.median(L[m, 16])))
    if os.environ.get('OUT'): np.savez_compressed(os.environ['OUT'], L=L)
