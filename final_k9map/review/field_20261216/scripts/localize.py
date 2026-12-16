"""Scan-to-map localisation of single LiDAR frames on the final outer map (read only, no simulation): global search around the centre line,
then local refinement, truncated point-to-wall distance. Prints centre-line s (same s as the sim's collision s), lateral offset, speed, steer.
usage: localize.py BAG t0,t1,...   (seconds from the first scan)  or  BAG contacts  or  BAG range:A:B:STEP"""
import os, sys, math, numpy as np
from scipy.ndimage import distance_transform_edt as edt, binary_dilation
from PIL import Image
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')); sys.path[:0] = [R + '/tools']
import field_contact_check as F
MN = os.environ.get('LOC_MAP', 'FinalIsland_20261215_out')      # LOC_MAP=FinalIsland_20261216_sc_e for shortcut drives
M = R + '/overlay/files/src/f1tenth/installation/maps/%s/%s_' % (MN, MN)
im = np.array(Image.open(M + 'map.png').convert('L'))[::-1]; RES, OX, OY = .05, -19.275, -2.025
occ = im < 255 * .35; D = edt(~(occ & binary_dilation(~occ))) * RES;   # distance to the wall EDGE (everything outside the track is filled)
H, W = D.shape; TR = .30
cl = np.loadtxt(M + 'centerline.csv', delimiter=',')[:, :2]; seg = np.hypot(*np.diff(np.r_[cl, cl[:1]], axis=0).T); S = np.r_[0, np.cumsum(seg)[:-1]]; L = seg.sum()
d_ = np.roll(cl, -1, 0) - np.roll(cl, 1, 0); TH = np.arctan2(d_[:, 1], d_[:, 0])
def score(P, pts):
    c, s = np.cos(P[:, 2])[:, None], np.sin(P[:, 2])[:, None]
    x = P[:, :1] + c * pts[:, 0] - s * pts[:, 1]; y = P[:, 1:2] + s * pts[:, 0] + c * pts[:, 1]
    i = ((y - OY) / RES).astype(int); j = ((x - OX) / RES).astype(int); ok = (i >= 0) & (i < H) & (j >= 0) & (j < W)
    return np.where(ok, np.minimum(D[np.clip(i, 0, H - 1), np.clip(j, 0, W - 1)], TR), TR).mean(1)
G = np.array([(cl[k, 0] - l * math.sin(TH[k]), cl[k, 1] + l * math.cos(TH[k]), TH[k] + a) for k in range(len(cl)) for l in np.arange(-.45, .46, .15) for a in np.radians(np.arange(-60, 61, 6))])
def loc(scan, th):
    ok = (scan > .06) & (scan < 10) & np.isfinite(scan); p = np.c_[scan * np.cos(th), scan * np.sin(th)][ok]; q = p[::max(1, len(p) // 90)]
    sc = np.concatenate([score(G[i:i + 4000], q) for i in range(0, len(G), 4000)]); out = []
    for k in np.argsort(sc)[:400:40]:
        b = G[k]; sp = np.array([.12, .12, math.radians(5)])
        for _ in range(7):
            g = np.stack(np.meshgrid(*[np.linspace(-1, 1, 5)] * 3), -1).reshape(-1, 3) * sp + b; v = score(g, p[::3]); b = g[np.argmin(v)]; sp = sp * .55
        out.append((v.min(), b))
    e, b = min(out, key=lambda z: z[0]); k = np.argmin(np.hypot(*(cl - b[:2]).T)); lat = -(b[0] - cl[k, 0]) * math.sin(TH[k]) + (b[1] - cl[k, 1]) * math.cos(TH[k])
    return S[k], lat, b, e
if __name__ == '__main__':
    d = F.load(os.path.expanduser('~/projects/') + sys.argv[1]); t = d['scan_t'] - d['scan_t'][0]; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1])
    a = sys.argv[2]
    T = [e['t'] for e in F.contacts(d)[0]] if a == 'contacts' else list(np.arange(*[float(x) for x in a[6:].split(':')])) if a.startswith('range:') else [float(x) for x in a.split(',')]
    print(sys.argv[1], 'track %.1f m' % L)
    for q in T:
        i = np.argmin(abs(t - q)); s, lat, b, e = loc(d['scan'][i].astype(float), th); g = t[i] + d['scan_t'][0]
        print('  t %.2f  s %.1f  lat %+.2f  x %.2f y %.2f  fit %.3f m  wheel %.2f m/s  cmd %.2f  steer %+.2f' % (q, s, lat, b[0], b[1], e, np.interp(g, d['odom_t'], d['odom_v']), np.interp(g, d['drive_t'], d['drive'][:, 1]), np.interp(g, d['drive_t'], d['drive'][:, 0])))
