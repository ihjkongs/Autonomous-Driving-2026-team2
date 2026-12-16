#!/usr/bin/env python3
"""Shortcut maps with the walls as they really were (laptop, no driving sim; bags and existing maps are read only).
The hoses at the shortcut moved during 12/16 (mouth 0.85 -> 1.11 m, exit 0.73 -> 0.95 m), so three wall sets share one grid, one centreline and
one route mask:   <N>    narrow: free only where day, evening and (in the channel box) survey agree; channel about the 12/15 tape (0.80 / 0.75 m)
                  <N>_d  day:    byte copy of FinalIsland_20261216_out (the map R17-R19 were trained on)
                  <N>_e  evening: walls from the 12/16 19:58 drive
Walls are ray votes on 1.25 cm cells (free where more beams pass than end at or up to 25 cm before), as rebuild_map_from_bags.py.
usage: make_sc_maps.py OUT_MAPS_DIR SURVEY_POSE_CSV SURVEY_BAG EVENING_TRACK.npz EVENING_BAG [FIGURE.png]"""
import sys, os, json, hashlib, shutil, numpy as np
from pathlib import Path
from PIL import Image
from scipy.interpolate import CubicSpline
from scipy.ndimage import label, map_coordinates, distance_transform_edt as edt
from scipy.optimize import minimize
T = Path(__file__).resolve().parent; sys.path.insert(0, str(T))
import field_contact_check as F
import route_centerline as RC
N = 'FinalIsland_20261216_sc'; DAY = 'FinalIsland_20261216_out'; OLDSC = 'FinalIsland_20261215_sc'; MAPS = T.parent / 'overlay/files/src/f1tenth/installation/maps'
RES, OX, OY, f = .05, -19.275, -2.025, 4; r_ = RES / f; BOX = (-3.95, -1.15, 1.00, 5.15)      # channel box x0 x1 y0 y1
out, csvp, sbag, etrk, ebag = sys.argv[1:6]; fig = sys.argv[6] if len(sys.argv) > 6 else None
day = np.asarray(Image.open(MAPS / DAY / (DAY + '_map.png')).convert('L'))[::-1] > 128; H, W = day.shape


def vote(scans, th, X, Y, A):
    P = np.zeros(H * f * W * f, np.int32); Q = np.zeros_like(P); L = np.arange(.05, 5.3, r_)
    for r, x, y, a in zip(scans, X, Y, A):
        r = r.astype(float); m = np.isfinite(r) & (r > .08) & (r < 5.); an = a + th[m]; r = r[m]; c, s = np.cos(an), np.sin(an)
        ii = ((y + L[None] * s[:, None] - OY) / r_).astype(int); jj = ((x + L[None] * c[:, None] - OX) / r_).astype(int); I = (ii >= 0) & (ii < H * f) & (jj >= 0) & (jj < W * f)
        G = I & (L[None] < r[:, None]); B = I & (L[None] >= r[:, None]) & (L[None] < r[:, None] + .25); k = ii * (W * f) + jj
        P += np.bincount(k[G], minlength=len(P)).astype(np.int32); Q += np.bincount(k[B], minlength=len(Q)).astype(np.int32)
    return P.reshape(H * f, W * f), Q.reshape(H * f, W * f)


def coarse(free_fine, keep):      # back to 5 cm cells, only the part connected to the track
    g = free_fine.reshape(H, f, W, f).mean((1, 3)) > .5; lb, k = label(g); c = np.bincount(lb[keep & g], minlength=k + 1); c[0] = 0; return lb == c.argmax()


def scans_of(bag): d = F.load(os.path.expanduser('~/projects/' + bag)); return d, d['amin'] + d['inc'] * np.arange(d['scan'].shape[1])


dayf = np.kron(day, np.ones((f, f), bool)); yy, xx = np.mgrid[0:H * f, 0:W * f]; xx = OX + (xx + .5) * r_; yy = OY + (yy + .5) * r_
box = (xx > BOX[0]) & (xx < BOX[1]) & (yy > BOX[2]) & (yy < BOX[3]); near = lambda m, w: (edt(m) * r_ < w) | (edt(~m) * r_ < w)
# survey: runs 3 and 4 drove through the channel (12/15 20:4x)
d, th = scans_of(sbag); q = np.genfromtxt(csvp, delimiter=',', names=True); m = (q['episode'] >= 3) & (np.hypot(q['laser_x_m'] + 2.5, q['laser_y_m'] - 2.7) < 3.6); q = q[m]
P, Q = vote(d['scan'][q['scan_index'].astype(int)], th, q['laser_x_m'], q['laser_y_m'], q['yaw_rad']); ns = len(q); surv = np.where(P + Q >= 4, P > Q, dayf)
# evening drive: every wall within 0.35 m of the day wall may move
d, th = scans_of(ebag); A = np.load(etrk)['A']; A = A[(A[:, 6] < .04) & (A[:, 10] > .5) & (A[:, 10] < 4.5)][::2]; t = d['scan_t'] - d['scan_t'][0]
P, Q = vote(d['scan'][[int(np.argmin(abs(t - x))) for x in A[:, 0]]], th, A[:, 3], A[:, 4], A[:, 5]); ne = len(A); eve = np.where((P + Q >= 20) & near(dayf, .35), P > Q, dayf)
E = coarse(eve, day); S = coarse(np.where(box, surv, dayf), day); bx = box.reshape(H, f, W, f)[:, 0, :, 0]; NA = coarse(np.kron(day & E & (~bx | S), np.ones((f, f), bool)), day)
VW = [[[-1.85, -.80], [-1.85, 1.20]], [[-2.20, 4.80], [-2.20, 6.50]]]      # as routes/final_island_20261215.json (second one 5 cm lower: the exit moved)
g = RC.Grid(day, RES, (OX, OY)); bl = g.walls(VW); cell = lambda p: tuple(int(v[0]) for v in g.cell(p))


def road(mask):
    lb, _ = label(mask & ~bl); a = [lb[cell(p)] for p in ([-2.45, 2.5], [-10., .1], [-16., 5.5])]
    if len(set(a)) != 1 or a[0] == 0 or lb[cell([.9, 3.])] == a[0]: raise SystemExit('[STOP] route mask %s' % a)
    return lb == a[0]


route = road(day | E | S); cn = RC.clearance_fn(road(NA), RES, (OX, OY))
# centreline: the 12/15 one, re-centred on the narrow walls in the channel part, smoother (it is also the lead car's path)
p = np.loadtxt(MAPS / OLDSC / (OLDSC + '_centerline.csv'), delimiter=',')[:, :2]
def spline(p, n=None):
    Z = np.vstack([p, p[:1]]); a = np.r_[0, np.cumsum(np.hypot(*np.diff(Z, axis=0).T))]; sp = CubicSpline(a, Z, bc_type='periodic'); u = np.arange(0, a[-1], a[-1] / (n or round(a[-1] / .15))) [:n or int(round(a[-1] / .15))]; tg = sp(u, 1); tg /= np.linalg.norm(tg, axis=1, keepdims=True); return sp(u), np.c_[-tg[:, 1], tg[:, 0]]
for it in range(4):
    p, nr = spline(p); w = ((p[:, 0] > -5.2) & (p[:, 1] < 5.6)).astype(float)      # only this part may move
    def cost(o):
        o = o * w; z = p + nr * o[:, None]; dd = np.roll(z, -1, 0) - 2 * z + np.roll(z, 1, 0); d3 = np.roll(dd, -1, 0) - dd; u = np.maximum(.42 - cn(z), 0.) * w
        return 60 * (u ** 2).sum() + 120 * ((dd * w[:, None]) ** 2).sum() + 1500 * ((d3 * w[:, None]) ** 2).sum() + .05 * (o ** 2).sum()
    r = minimize(cost, np.zeros(len(p)), method='L-BFGS-B', bounds=[(-.25, .25)] * len(p), options=dict(maxiter=120, maxfun=400000)); p = p + nr * (r.x * w)[:, None]
p, nr = spline(p); c = np.vstack([p, p[:1]]); k = [i for i in range(len(p)) if c[i, 1] < 1.5 and c[i, 0] < -8. <= c[i + 1, 0]]; assert len(k) == 1, k; p = np.roll(p, -(k[0] + 1), 0); nr = np.roll(nr, -(k[0] + 1), 0); wd = []
for sg in (-1., 1.):
    v = np.zeros(len(p)); act = np.ones(len(p), bool)
    for o in np.arange(.025, 4., .025): act &= cn(p + nr * sg * o) > .025; v[act] = o
    wd.append(v)
a = np.roll(p, -1, 0) - p; b = p - np.roll(p, 1, 0); cr = 2 * (b[:, 0] * a[:, 1] - b[:, 1] * a[:, 0]) / (np.hypot(*a.T) * np.hypot(*b.T) * np.hypot(*(a + b).T)); Lc = float(np.hypot(*a.T).sum()); ch = (p[:, 0] > -4.5) & (p[:, 1] < 5.6)
chk = dict(length_m=round(Lc, 3), min_clearance_m=round(float(cn(p).min()), 3), channel_min_radius_m=round(float(1 / np.abs(cr[ch]).max()), 3), lap_min_radius_m=round(float(1 / np.abs(cr).max()), 3))
TP = {'A': ((-2.84, 1.38), (-2.11, 1.30)), 'B': ((-2.94, 2.12), (-2.26, 2.15)), 'C': ((-2.74, 3.53), (-2.11, 3.27)), 'D': ((-2.79, 3.82), (-2.38, 4.29))}
def width(m, a, b):
    a, b = np.array(a), np.array(b); u = (b - a) / np.linalg.norm(b - a); c0 = (a + b) / 2; h = lambda s: next((x for x in np.arange(0, 1.2, .005) if not m[cell(c0 + s * x * u)]), 1.2); return round(h(1) + h(-1), 2)
sets = {N: NA, N + '_d': day, N + '_e': E}; sha = lambda q: hashlib.sha256(Path(q).read_bytes()).hexdigest()
for n, mk in sets.items():
    d_ = Path(out) / n; d_.mkdir(parents=True, exist_ok=False); png = d_ / (n + '_map.png')
    if n.endswith('_d'): shutil.copyfile(MAPS / DAY / (DAY + '_map.png'), png)
    else: Image.fromarray(np.where(mk, 255, 0).astype(np.uint8)[::-1]).save(png)
    np.savetxt(d_ / (n + '_centerline.csv'), np.column_stack([p, *wd]), delimiter=',', fmt='%.8f'); Image.fromarray((route[::-1] * 255).astype(np.uint8)).save(d_ / (n + '_route.png'))
    (d_ / (n + '_map.yaml')).write_text((MAPS / DAY / (DAY + '_map.yaml')).read_text().replace(DAY, n))
    ww = {k: width(mk, *v) for k, v in TP.items()}; print(n, 'channel width A-D', ww, 'cells changed vs day: wall->free %d free->wall %d' % ((mk & ~day).sum(), (~mk & day).sum()))
    (d_ / 'provenance.json').write_text(json.dumps(dict(name=n, tool='final_k9map/tools/make_sc_maps.py', walls=dict(zip(sets, ['narrow (free in day AND evening AND, in the channel box, survey)', 'day = ' + DAY, 'evening 12/16 19:58'])) [n], day_map_sha256=sha(MAPS / DAY / (DAY + '_map.png')), survey_bag=sbag, survey_frames=ns, evening_bag=ebag, evening_frames=ne, channel_box=BOX, virtual_walls_m=VW, channel_width_m=ww, centreline=chk, map_sha256=sha(png)), indent=1) + '\n')
print('centreline', chk)
if fig:
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fg, ax = plt.subplots(1, 4, figsize=(20, 8), width_ratios=[2, 1, 1, 1]); ex = (OX, OX + W * RES, OY, OY + H * RES)
    for i, (n, mk) in enumerate([('route mask', route)] + list(sets.items())):
        ax[i].imshow(np.where(mk, 1., 0.), cmap='gray', origin='lower', extent=ex); ax[i].plot(*c.T, 'r-', lw=1); ax[i].set_title(n)
        if i: ax[i].set_xlim(-5, -.6); ax[i].set_ylim(-.6, 6.6); ax[i].contour(np.linspace(OX, OX + W * RES, W), np.linspace(OY, OY + H * RES, H), day, [.5], colors='c', linewidths=.8)
    plt.tight_layout(); plt.savefig(fig, dpi=60)
