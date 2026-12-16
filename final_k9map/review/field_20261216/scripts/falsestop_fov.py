"""Close-stop FOV check (no sim): (1) beams behind each false stop of the R16 bags, (2) false stops vs FOV in all field bags, (3) largest bumper gap at
which a standing car's box outline placed on the steering arc still triggers, FOV 60 vs 45, (4) parked TA-car scans."""
import sys, os, glob, math, numpy as np
sys.argv = ['x']; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')); sys.path[:0] = [R + '/tools']
import guard_bag_replay as GB, final_bag_check as FB
sp = importlib.util.spec_from_file_location('cs', R + '/overlay/files/src/f1tenth/mzK_closestop.py'); CS = importlib.util.module_from_spec(sp); sp.loader.exec_module(CS)
P = os.path.expanduser('~/projects/'); DEG = np.degrees(CS.ANG); FV = (40., 45., 50., 55., 60.)
def bag(b):
    db = sorted(glob.glob(P + b + '/*.db3'))[0]; c = GB.connect(db); S = GB.rows(c, '/scan'); D = GB.rows(c, '/drive'); O = GB.rows(c, '/odom')
    f = lambda r: np.array([x[0] for x in r], float) * 1e-9
    return S, f(D), np.array([FB.parse_drive(bytes(x)) for _, x in D]).reshape(-1, 2), f(O), np.array([GB.parse_odom(bytes(x)) for _, x in O])
tot = {f: 0 for f in FV}
for b in sorted(os.path.basename(x) for x in glob.glob(P + 'drive_final_*') if not x.endswith('_settings')) + [os.path.basename(x) for x in sorted(glob.glob(P + 'drive_k9_limit8_*'))]:
    try: S, dt, dv, ot, ov = bag(b)
    except Exception as e: print(b, 'skipped', e); continue
    if not len(dt) or not len(ot): print(b, 'skipped (no /drive or /odom)'); continue
    g = {f: CS.CloseStop(bumper=.22, fov_deg=f) for f in FV}; n = {f: [] for f in FV}; t0 = S[0][0] * 1e-9
    for ts, x in S:
        t = ts * 1e-9; j = min(np.searchsorted(dt, t), len(dv) - 1); w = float(np.interp(t, ot, ov)); amin, inc, _, _, r = GB.parse_scan(bytes(x)); obs = GB.to_obs(amin, inc, r)
        for f, q in g.items():
            was = q.active; a = q.update(obs, float(dv[max(j - 1, 0), 1]), float(dv[j, 0]))
            if a and not was and w > .5:
                n[f].append(round(t - t0, 1))
                if f == 60. and 'R16' in b: m = q.box(obs, float(np.mean(q.sh))); print('   %s t %.1f v %.2f steer %.2f: box beams at %.0f..%.0f deg, range %.2f..%.2f m' % (b[12:22], t - t0, w, np.mean(q.sh), DEG[m].min(), DEG[m].max(), obs[m].min(), obs[m].max()))
    print('%-46s' % b[:46], ' '.join('fov%d:%d' % (f, len(n[f])) for f in FV)); 
    for f in FV: tot[f] += len(n[f])
print('total', tot)
# (3) standing car = rectangle 0.30 wide x 0.50 long, rear face centre on the arc at bumper gap g, heading along the arc tangent
def cast(poly):
    out = np.full(1080, 30.); dx, dy = np.cos(CS.ANG), np.sin(CS.ANG)
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        ex, ey = bx - ax, by - ay; den = dx * ey - dy * ex
        with np.errstate(divide='ignore', invalid='ignore'): t = (ax * ey - ay * ex) / den; u = (ax * dy - ay * dx) / den
        ok = (t > 0) & (u >= 0) & (u <= 1); out[ok] = np.minimum(out[ok], t[ok])
    return out
print('largest bumper gap (m) that still gives >= 8 beams, standing car on the arc (lateral offset 0 / +-0.15 worst)')
for st in (0., .1, .2, .3, .35, .4, .45, .48):
    row = []
    for f in (60., 50., 45., 40.):
        q = CS.CloseStop(bumper=.22, fov_deg=f); res = []
        for off in (0., .15, -.15):
            best = None
            for g in np.arange(.02, .56, .02):
                s = .22 + g; k = math.tan(st) / .33; a = k * (s + .32); X = (math.sin(a) / k if k else s + .32) - .32; Y = (1 - math.cos(a)) / k if k else 0.
                c_, s_ = math.cos(a), math.sin(a); X -= off * s_; Y += off * c_; poly = [(X + l * c_ - w * s_, Y + l * s_ + w * c_) for l, w in ((0, -.15), (0, .15), (.5, .15), (.5, -.15))]
                if q.hits(cast(poly), st) >= 8: best = round(float(g), 2)
            res.append(best or 0.)
        row.append('%.2f/%.2f' % (res[0], min(res[1:])))
    print('  steer %.2f  fov60 %s  fov50 %s  fov45 %s  fov40 %s' % (st, *row))
