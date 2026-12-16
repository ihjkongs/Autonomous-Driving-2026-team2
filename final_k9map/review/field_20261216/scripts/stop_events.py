"""Close-range stop engagements and near-body events of a drive, each placed on the map and compared with the map's own scan at
that pose (read only): is the thing in front a map wall or something that is not on the map (an obstacle)?
usage: stop_events.py BAG TRACK.npz MAP.png [T1,T2,...]   (extra times in bag seconds are reported the same way, e.g. contact events)
Wheel speed: if /odom carries a second, standing publisher (most samples near -0.06 m/s), the largest value within 40 ms is used."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import real_vs_sim_scan as X
from PIL import Image
from scipy.ndimage import distance_transform_edt as edt
Z = X.Z; b, npz, mp = sys.argv[1:4]; extra = [float(x) for x in sys.argv[4].split(',')] if len(sys.argv) > 4 else []
X.DT = edt(~(np.asarray(Image.open(mp).convert('L'))[::-1] <= 128)) * Z.RES
d = Z.F.load(os.path.join(os.path.expanduser('~/projects'), b)); A = np.load(npz)['A']; t0 = d['scan_t'][0]; st = d['scan_t'] - t0; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1])
ot, ov = d['odom_t'] - t0, d['odom_v']; dup = np.mean((ov > -.07) & (ov < -.05)); print(b[12:], '| odom %.0f Hz, share of standing samples %.2f' % (len(ot) / (ot[-1] - ot[0]), dup))
def wheel(t):
    m = (ot > t - .04) & (ot < t + .04); return ov[m].max() if m.any() else np.nan
def at(t, tag):
    i = np.argmin(abs(st - t)); k = np.argmin(abs(A[:, 0] - st[i])); gap = abs(A[k, 0] - st[i]); r = d['scan'][i].astype(float); ok = np.isfinite(r) & (r > .06) & (r < 10)
    sim = np.interp(th, X.ANG, X.cast(A[k, 3:6])); x, y = r * np.cos(th), r * np.sin(th)
    obj = ok & (r < sim - .30) & (abs(th) < np.radians(100)) & (r < 3.); f = ok & (abs(th) < np.radians(10))
    box = ok & (x > 0) & (x < .22 + .5) & (abs(y) < .15 + .05); c = np.where(ok, np.hypot(np.maximum(np.maximum(-.35 - x, x - .22), 0), np.maximum(abs(y) - .15, 0)), np.inf); j = np.argmin(c)
    s = '%-9s t %6.2f | s %4.1f lat %+.2f fit %.3f%s | wheel %.2f | front +-10deg real %.2f map %.2f m' % (tag, t, A[k, 1], A[k, 2], A[k, 6], ' (pose %.1f s away)' % gap if gap > .3 else '', wheel(st[i]), r[f].min() if f.any() else np.nan, sim[abs(th) < np.radians(10)].min())
    s += ' | not on map: %3d beams' % obj.sum() + (', nearest %.2f m at %+.0f deg, span %+.0f..%+.0f deg' % (r[obj].min(), np.degrees(th[obj][np.argmin(r[obj])]), np.degrees(th[obj].min()), np.degrees(th[obj].max())) if obj.sum() > 3 else '')
    s += ' | nearest to body %.1f cm at %+.0f deg (%s)' % (100 * c[j], np.degrees(th[j]), 'not on map' if r[j] < sim[j] - .30 else 'map wall, map says %.2f m' % sim[j]); print('  ' + s)
ev = [(q - t0, m) for q, m in d['assist']]; on = None
for q, m in ev:
    if 'block' in m and on is None: on = q
    elif 'block' not in m and on is not None: at(on, 'stop %.1fs' % (q - on)); on = None
if on is not None: at(on, 'stop(end)')
for q in extra: at(q, 'near-body')
for q, *m in d['log']:
    if 'Close-range stop engaged' in str(m): print('  log %.2f %s' % (q - t0, str(m[-1])[:90]))
