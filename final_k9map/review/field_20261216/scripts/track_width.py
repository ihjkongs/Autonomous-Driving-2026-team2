"""Did the walls move? Track width measured by the car itself, without the map's walls (read only, no simulation): nearest return on the left side (45-135 deg) + nearest on the right side + 0 = width between the two walls at the car, independent of where
the car is between them and almost independent of its heading. Place = centre-line s agreed with the driven distance (zone_pass.steady_s). Frames with the car close to a wall (< 0.25 m from the LiDAR) or standing still are left out.
usage: track_width.py NAME=BAG:TRACK.npz[:T0:T1] [...]      the first drive is the reference; env STEP (2)"""
import sys, os, io, contextlib, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, H + '/../../../tools']; import localize as Z
F = Z.F; ST = float(os.environ.get('STEP', 2)); B = np.arange(0, 50.9, ST); OUT = []; args = sys.argv[1:]
for a in args:
    n, r = a.split('='); r = r.split(':'); d = F.load(os.path.expanduser('~/projects/') + r[0]); sys.argv = ['zone_pass', r[1]]
    with contextlib.redirect_stdout(io.StringIO()): sys.modules.pop('zone_pass', None); import zone_pass as ZP
    A = ZP.A; t = d['scan_t'] - d['scan_t'][0]; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); lo, hi = (float(r[2]), float(r[3])) if len(r) > 2 else (-1, 1e9); R = []
    for q in A:
        if q[10] < 1.2 or not lo < q[0] < hi: continue
        g = d['scan'][np.argmin(abs(t - q[0]))].astype(float); g[(g < .05) | ~np.isfinite(g)] = 99.; L, Rr = (np.sort(g[(sg * th > np.radians(45)) & (sg * th < np.radians(135))])[2] for sg in (1, -1))
        if min(L, Rr) > .25 and max(L, Rr) < 4: R.append((q[1], L, Rr))
    R = np.array(R); i = (R[:, 0] // ST).astype(int); f = lambda v: np.array([np.median(v[i == k]) if (i == k).sum() > 2 else np.nan for k in range(len(B))]); OUT.append((n, f(R[:, 1] + R[:, 2]), f(R[:, 1]), f(R[:, 2])))
print('s (m)           ' + ' '.join('%5.0f' % b for b in B)); print('%-15s ' % OUT[0][0] + ' '.join('%5.2f' % v for v in OUT[0][1]) + '   width (m)')
for n, w, l, r in OUT[1:]: print('%-15s ' % n + ' '.join('%+5.0f' % (100 * v) if np.isfinite(v) else '    .' for v in w - OUT[0][1]) + '   cm wider than %s' % OUT[0][0])
for j, k in ((2, 'left'), (3, 'right')):
    for o in OUT: print('%-15s ' % o[0] + ' '.join('%5.2f' % v for v in o[j]) + '   LiDAR to the %s wall' % k)
