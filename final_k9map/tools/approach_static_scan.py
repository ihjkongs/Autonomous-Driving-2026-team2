#!/usr/bin/env python3
"""Static LiDAR check of the approach slow-down rule at the W014 standing-car spots (laptop, no driving simulation).

For each standing-car scenario (mzK_opp SETS 'wait' cars on the outer centreline at arc `at`, lat 0) the ego is placed on the
centreline (optionally shifted sideways) at a range of arc distances behind the car, heading along the centreline. A 1080-beam scan
(270 deg, rmax 30) is ray-cast on the outer map (gym convention: pixel <= 128 is a wall) plus the TA-car LiDAR box (hj_tacar: L 0.44,
W 0.19 -> 0.28 between 1.4 and 2.0 m). The rule's detect() (mzK_approach, sim bumper 0.13) runs on that scan with the steering of the
centreline curvature a little ahead, and the script reports for each pose whether the car is visible, which cluster holds its beams and
which check of detect() rejects it (corridor, width, beams, isolation).

    python3 approach_static_scan.py OUT.json [--lat -0.2,0,0.2] [--look 0.6]
"""
import argparse, json, math, sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

HERE = Path(__file__).resolve().parents[1]
F1 = HERE / 'overlay/files/src/f1tenth'
sys.path.insert(0, str(F1))
import mzK_approach as AP   # noqa: E402

MAPD = F1 / 'installation/maps/FinalIsland_20261215_out'
SCEN = {'w2str/w5str': 6.5, 'w2cex/w5cex': 10.5, 'w3c15': 15.2, 'w5c21': 21.6, 'w2s27': 27.5, 'w5c39': 39.0, 'w5hp': 43.5}
CONTACT_S = {'w2str/w5str': 5.94, 'w2cex/w5cex': 10.02, 'w3c15': 14.65, 'w5c21': 21.1, 'w2s27': 26.97, 'w5c39': 38.41, 'w5hp': 42.93}
FIRST_D = {'w2str/w5str': '1.63-3.24', 'w2cex/w5cex': '0.52-1.22', 'w3c15': '0.17-none', 'w5c21': '0.58-? (TM 301952 1-2)', 'w2s27': '2.40-2.41',
           'w5c39': '0.53-0.56 (PF), <1 (TM)', 'w5hp': '0.95-1.23'}


def load_map():
    meta = {}
    for line in (MAPD / 'FinalIsland_20261215_out_map.yaml').read_text().splitlines():
        if ':' in line and not line.startswith('-'): k, v = line.split(':', 1); meta[k.strip()] = v.strip()
    lines = (MAPD / 'FinalIsland_20261215_out_map.yaml').read_text().splitlines(); i = [j for j, l in enumerate(lines) if l.startswith('origin')][0]
    ox, oy = float(lines[i + 1].split('-', 1)[1]), float(lines[i + 2].split('-', 1)[1])
    img = np.asarray(Image.open(MAPD / 'FinalIsland_20261215_out_map.png').convert('L'))
    occ = img <= 128
    res = float(meta['resolution'])
    dt = distance_transform_edt(~occ) * res
    return occ, dt, res, ox, oy, img.shape[0]


def centreline():
    c = np.loadtxt(MAPD / 'FinalIsland_20261215_out_centerline.csv', delimiter=',')[:, :2]
    closed = np.vstack([c, c[:1]]); seg = np.linalg.norm(np.diff(closed, axis=0), axis=1); arc = np.r_[0., np.cumsum(seg)]
    return closed, arc


def at_s(closed, arc, s):
    L = arc[-1]; t = s % L; i = min(max(int(np.searchsorted(arc, t) - 1), 0), len(closed) - 2)
    fr = (t - arc[i]) / (arc[i + 1] - arc[i]); q = closed[i] + fr * (closed[i + 1] - closed[i]); d = closed[i + 1] - closed[i]
    return q, math.atan2(d[1], d[0])


def curvature(closed, arc, s, h=0.4):
    _, a0 = at_s(closed, arc, s - h); _, a1 = at_s(closed, arc, s + h)
    return ((a1 - a0 + math.pi) % (2 * math.pi) - math.pi) / (2 * h)


def cast(dt, res, ox, oy, H, x0, y0, th, rmax=30.):
    ang = AP.ANG + th; dx = np.cos(ang); dy = np.sin(ang); r = np.full(1080, 0.02); done = np.zeros(1080, bool)
    for _ in range(400):
        px = x0 + r * dx; py = y0 + r * dy
        ci = ((px - ox) / res).astype(int); ri = (H - 1 - ((py - oy) / res)).astype(int)
        inside = (ci >= 0) & (ci < dt.shape[1]) & (ri >= 0) & (ri < dt.shape[0])
        d = np.where(inside, dt[np.clip(ri, 0, dt.shape[0] - 1), np.clip(ci, 0, dt.shape[1] - 1)], 0.)
        hit = (d < res * 0.75) | ~inside
        done |= hit; step = np.where(done, 0., np.maximum(d - res * 0.5, 0.02)); r = np.minimum(r + step, rmax)
        if done.all() or (r >= rmax).all(): break
    return np.where(done, r, rmax)


def box_hits(x0, y0, th, cx, cy, cth, L, W):
    """range to a rectangle (LiDAR frame beams) or inf."""
    ang = AP.ANG + th; dx = np.cos(ang); dy = np.sin(ang); c, s = math.cos(cth), math.sin(cth)
    hx = np.array([c, s]) * L / 2; hy = np.array([-s, c]) * W / 2; ctr = np.array([cx, cy])
    V = [ctr + hx + hy, ctr + hx - hy, ctr - hx - hy, ctr - hx + hy]; best = np.full(1080, np.inf)
    for a, b in zip(V, V[1:] + V[:1]):
        ex, ey = b - a; den = dx * (-ey) - dy * (-ex)
        with np.errstate(divide='ignore', invalid='ignore'):
            t = ((a[0] - x0) * (-ey) - (a[1] - y0) * (-ex)) / den; u = (dx * (a[1] - y0) - dy * (a[0] - x0)) / den
        ok = (np.abs(den) > 1e-9) & (t > 0) & (u >= 0) & (u <= 1); best = np.where(ok & (t < best), t, best)
    return best


def diagnose(R, scan, car_mask, steer):
    """why detect() does or does not return the car cluster."""
    p = R.p; r = np.asarray(scan, np.float64); valid = (r > .05) & (r < p['rmax']); ix = R.idx; rr = r[ix]; vv = valid[ix]
    x = rr * np.cos(AP.ANG[ix]); y = rr * np.sin(AP.ANG[ix]); s, dev = R.arc(x, y, steer); sb = s - p['bumper']
    cand = vv & (sb > 0) & (sb <= p['reach']) & (dev <= p['corridor'] + p['corr_k'] * np.maximum(sb, 0.))
    for st2 in p['arcs_extra']:
        s2, dev2 = R.arc(x, y, float(st2)); sb2 = s2 - p['bumper']
        c2 = vv & (sb2 > 0) & (sb2 <= p['reach']) & (dev2 <= p['corridor'] + p['corr_k'] * np.maximum(sb2, 0.))
        sb = np.where(cand, sb, np.where(c2, sb2, sb)); dev = np.where(c2 & ~cand, dev2, dev); cand = cand | c2
    cm = car_mask[ix]
    if not cm.any(): return dict(why='car not in fov/visible')
    lo = np.minimum(rr[1:], rr[:-1]); brk = (np.abs(np.diff(rr)) > p['jump'] + p['jump_k'] * lo) | ~vv[1:] | ~vv[:-1]
    st = np.r_[0, np.nonzero(brk)[0] + 1]; en = np.r_[st[1:] - 1, len(rr) - 1]
    k = int(np.nonzero(cm)[0][len(np.nonzero(cm)[0]) // 2]); a = int(st[st <= k].max()); b = int(en[en >= k].min())
    w = math.hypot(x[b] - x[a], y[b] - y[a]); n = b - a + 1; car_in = int(cm[a:b + 1].sum())
    fl = R._free(r, valid, ix[a], -1); fr = R._free(r, valid, ix[b], 1)
    oncor = bool(cand[a:b + 1].any()); dmin = float(sb[a:b + 1][cand[a:b + 1]].min()) if oncor else float(sb[a:b + 1].min()); devmin = float(dev[a:b + 1].min())
    why = []
    if not oncor: why.append('corridor(dev %.2f, sb %.2f)' % (devmin, dmin))
    if n < p['min_beams']: why.append('beams %d' % n)
    if w < p['wmin'] or w > p['wmax']: why.append('width %.2f' % w)
    if int(fl) + int(fr) < p['iso_sides']: why.append('iso_left' if not fl else 'iso_right') if p['iso_sides'] == 2 and (fl or fr) else why.append('iso_both')
    if n > car_in + 2: why.append('merged(+%d beams)' % (n - car_in))
    return dict(why=','.join(why) or 'ok', w=round(w, 3), n=n, car_beams=int(cm.sum()), d=round(dmin, 2), dev=round(devmin, 2))


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument('out'); ap.add_argument('--lat', default='-0.2,0,0.2')
    ap.add_argument('--look', type=float, default=0.6); ap.add_argument('--over', default='{}'); a = ap.parse_args()
    occ, dt, res, ox, oy, H = load_map(); closed, arc = centreline(); lats = [float(v) for v in a.lat.split(',')]
    over = json.loads(a.over); R = AP.ApproachSlow(**over); out = dict(note=__doc__.split('\n')[0], map=str(MAPD.name), lat=lats, look=a.look, over=over, rows=[])
    for name, at in SCEN.items():
        q, th = at_s(closed, arc, at)
        for lat in lats:
            first = None; rows = []
            for D in np.arange(6.0, 0.55, -0.1):
                se = at - D; pe, the = at_s(closed, arc, se); pe = pe + lat * np.array([-math.sin(the), math.cos(the)])
                steer = math.atan(0.33 * curvature(closed, arc, se + a.look))
                wall = cast(dt, res, ox, oy, H, pe[0], pe[1], the)
                rng = math.hypot(q[0] - pe[0], q[1] - pe[1]); W = .19 + (.28 - .19) * min(1., max(0., (rng - 1.4) / .6))
                car = box_hits(pe[0], pe[1], the, q[0], q[1], th, .44, W); scan = np.minimum(wall, car)
                car_mask = car < wall
                det = R.detect(scan.astype(np.float32), steer); dg = diagnose(R, scan, car_mask, steer)
                hit = det is not None and abs(det[0] - dg.get('d', 99)) < .05 and dg['why'] in ('ok',)
                if det is not None and first is None and dg['why'] == 'ok': first = round(float(det[0]), 2)
                rows.append(dict(D=round(float(D), 1), steer=round(steer, 3), det=None if det is None else round(det[0], 2), car=dg))
            out['rows'].append(dict(scen=name, at=at, lat=lat, first_detect_d=first, sim_first_d=FIRST_D[name], rows=rows))
            reasons = {}
            for r in rows:
                if r['car']['why'] != 'ok': reasons.setdefault(r['car']['why'].split('(')[0], []).append(r['D'])
            print('%-12s lat %+.1f  first detect d %-5s (sim W014 first %s)  misses: %s' % (
                name, lat, first, FIRST_D[name], '; '.join('%s D%.1f-%.1f' % (k, min(v), max(v)) for k, v in reasons.items()) or '-'))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True); Path(a.out).write_text(json.dumps(out, indent=1))


if __name__ == '__main__': main()
