"""The long straight, pass by pass, by DISTANCE DRIVEN before the first bend (no map position on the straight, where map matching slides along the walls) (read only, no simulation).
Anchor of a pass = the first frame with a good fit and s 7.5-8.5 after the hairpin exit; x = ground distance still to drive to it (wheel speed x GW). Prints medians per drive and 1 m of x: model target, command, wheel speed, steer,
front = median range of the beams within +-3 deg of straight ahead, front + x-slope: an object standing still keeps front - x constant, a floor hit keeps front constant.
usage: straight_run.py NAME=BAG:TRACK.npz[:T0:T1] [...]   env GW (1.12), EACH=1 prints every pass"""
import sys, os, io, contextlib, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, H + '/../../../tools']; import localize as Z, final_bag_check as FB
F = Z.F; GW = float(os.environ.get('GW', 1.12)); XB = np.arange(0, 19, 1.)
for a in sys.argv[1:]:
    n, r = a.split('='); r = r.split(':'); b, f = r[:2]; d = F.load(os.path.expanduser('~/projects/') + b); sys.argv = ['zone_pass', f]
    with contextlib.redirect_stdout(io.StringIO()): sys.modules.pop('zone_pass', None); import zone_pass as ZP
    A = ZP.A; T0 = d['scan_t'][0]; t = d['scan_t'] - T0; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); m = abs(th) < np.radians(3); w = np.interp(d['scan_t'], d['odom_t'], d['odom_v']); D = np.r_[0, np.cumsum((w[1:] + w[:-1]) / 2 * np.diff(t))] * GW
    P = F.GB.rows(F.GB.connect(d['db']), '/agent/prediction'); pt = np.array([x[0] for x in P]) * 1e-9 - T0; pv = np.array([FB.parse_drive(bytes(x)) for _, x in P]).reshape(-1, 2); cm = np.interp(d['scan_t'], d['drive_t'], d['drive'][:, 1]); st = np.interp(d['scan_t'], d['drive_t'], d['drive'][:, 0])
    g = d['scan'][:, m].astype(float); g[(g < .1) | ~np.isfinite(g)] = np.nan; g[g > 29] = np.nan
    with np.errstate(all='ignore'): import warnings; warnings.simplefilter('ignore'); fr = np.nanmedian(g, 1); none = np.isnan(g).mean(1)
    k = (A[:, 1] > 7.5) & (A[:, 1] < 8.5) & (A[:, 6] < .045); q = A[k, 0]; q = q[np.r_[True, np.diff(q) > 4]]; R = []
    for tb in q:
        if len(r) > 2 and not float(r[2]) < tb < float(r[3]): continue
        x = np.interp(tb, t, D) - D; u = (x > -.5) & (x < 19) & (t <= tb) & (t > tb - 6)
        if u.sum() < 60 or np.ptp(x[u]) < 14: continue
        row = np.full((len(XB), 7), np.nan)
        for i, c in enumerate(XB):
            z = u & (abs(x - c) < .5)
            if z.sum(): row[i] = [np.median(np.interp(t[z], pt, pv[:, 1])), np.median(cm[z]), np.median(w[z]), np.median(st[z]), np.nanmedian(fr[z]) if np.isfinite(fr[z]).any() else np.nan, np.median(none[z]), np.interp(tb, t, t) - np.median(t[z])]
        R.append((tb, row))
    if not R: print(n, 'no pass'); continue
    M = np.nanmedian([x[1] for x in R], 0); print('%s: passes %d, anchors %s' % (n, len(R), ' '.join('%.1f' % x[0] for x in R))); print('   to the bend (m)  ' + ' '.join('%5.0f' % c for c in XB[::-1]))
    for j, l in ((0, 'model target'), (1, 'command'), (2, 'wheel'), (3, 'steer'), (4, 'front range'), (5, 'no return'), (6, 'time to bend')): print('   %-15s  ' % l + ' '.join('%5.2f' % v for v in M[::-1, j]))
    if os.environ.get('EACH'):
        for j, l in ((0, 'target'), (2, 'wheel'), (4, 'front'), (3, 'steer')):
            for tb, x in R: print('   %-7s t %6.1f  ' % (l, tb) + ' '.join('%5.2f' % v for v in x[::-1, j]))
