"""Time to drive 1.5 laps from each start (read only). One start = one 'enabled by l' ... 's' segment. Place along the track = centre-line s of the map-matched
scan (good fits only), unwrapped with the wheel distance so that wrong matches on the straight are dropped; L = centre-line length.
Places on the long straight (s 44-6.5) while moving come from the wheel distance between the bends. Printed per start: start place, l key -> wheels moving, time from the l key to 0.5 / 1 / 1.5 laps, lap times after that, stop reason.
usage: start_laps.py NAME=BAG:TRACK.npz [...]   env TURNS (default 0.5,1,1.5)"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import localize as Z, lap_times as LT
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../tools')]; import field_contact_check as F
L = float(Z.L); TURNS = [float(x) for x in os.environ.get('TURNS', '0.5,1,1.5').split(',')]
def progress(A, t0, t1, ot, ov, srest, ratio=1.13):
    """unwrapped centre-line place on [t0, t1]: the longest chain of matches that agrees with the driven wheel distance (ratio = centre line per wheel metre,
    refitted once), straight-line filling by wheel distance between chain members. The start place srest is the global full-scan match of the standing car."""
    W = np.r_[0, np.cumsum(np.diff(ot) * (ov[1:] + ov[:-1]) / 2)]; wd = lambda t: np.interp(t, ot, W); w0 = wd(t0)
    B = A[(A[:, 0] >= t0 - 3) & (A[:, 0] <= t1) & (A[:, 6] < .05)]; B = B[np.r_[True, np.diff(B[:, 0]) > .04]]; w = wd(B[:, 0]) - w0; s = B[:, 1]
    ok = (w > .15) & (s > 6.5) & (s < 44.); B, w, s = B[ok], np.r_[np.zeros(40), w[ok]], np.r_[np.full(40, srest), s[ok]]      # the long straight looks the same everywhere: moving frames there are not used
    for it in range(2):
        best = None
        for ref in np.arange(0, L, L / 12):                    # unknown start place: try 12 reference places
            e = (s - ratio * w - ref + L / 2) % L - L / 2; n = np.ones(len(s)); pr = -np.ones(len(s), int)
            for i in range(1, len(s)):
                k0 = max(0, i - 80); de = abs(e[i] - e[k0:i]); ok = de < .35 + .25 * (w[i] - w[k0:i]); c = np.where(ok, n[k0:i], -1); k = c.argmax()
                if c[k] > 0: n[i] = c[k] + 1; pr[i] = k0 + k
            m = n.argmax()
            if best is None or n[m] > best[0]:
                q = [m]
                while pr[q[-1]] >= 0: q.append(pr[q[-1]])
                q = np.array(q[::-1]); best = (n[m], q, ref + ratio * w[q] + e[q])
        _, q, P = best
        if w[q[-1]] - w[q[0]] > 20: ratio = (P[-1] - P[0]) / (w[q[-1]] - w[q[0]])
    g = np.arange(t0, t1, .01); x = w[q]; u, ix = np.unique(np.round(x, 3), return_inverse=True); v = np.array([np.median(P[ix == i]) for i in range(len(u))]); v = np.maximum.accumulate(v); gw = wd(g) - w0
    p = np.interp(gw, u, v); p = np.where(gw < u[0], v[0] - ratio * (u[0] - gw), np.where(gw > u[-1], v[-1] + ratio * (gw - u[-1]), p)); s0 = p[0]; n = np.floor(s0 / L) * L
    return g, p - n, s0 - n, ratio, len(q) / max(len(s), 1), np.diff(u).max() if len(u) > 1 else np.nan
if __name__ == '__main__':
    for a in sys.argv[1:]:
        n, r = a.split('=', 1); b, npz = r.split(':'); A = np.load(npz)['A']; d = F.load(os.path.expanduser('~/projects/') + b); z = d['scan_t'][0]; ot, ov = d['odom_t'] - z, d['odom_v']; st = d['scan_t'] - z; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); print('== %s | centre line %.2f m' % (n, L))
        for k, (l, s) in enumerate(LT.segs(b)):
            s = min(s, A[-1, 0]); 
            if s - l < 3: print('  start %d: l %.1f s %.1f, shorter than 3 s' % (k + 1, l, s)); continue
            RS = [Z.loc(d['scan'][np.argmin(abs(st - (l - x)))].astype(float), th) for x in (.05, .3, .6, .9, 1.2)]; sr = float(np.median([q[0] for q in RS])); g, p, s0, ratio, use, hole = progress(A, l, s, ot, ov, sr); mv = np.flatnonzero((ot > l) & (ov > .3)); tm = ot[mv[0]] - l if len(mv) else np.nan; o = []
            at = lambda x: g[np.argmax(p >= x)] - l if p[-1] >= x else np.nan
            for x in TURNS: o.append('%.1f lap %.2f s' % (x, at(s0 + x * L)))
            T_ = lambda q: at(s0 + q); half = [(T_((i + .5) * L) - (T_(i * L) if i else 0.), T_((i + 1) * L) - T_((i + .5) * L)) for i in range(int((p[-1] - s0) / L))]
            laps = [at(s0 + (i + 1) * L) - at(s0 + i * L) if i else at(s0 + L) for i in range(int((p[-1] - s0) / L))]
            print('  start %d: l %.1f - s %.1f (%.1f s, %.2f laps) | start s %.1f | moving after %.2f s | %s | laps %s | frames used %.0f%%, centre line per wheel metre %.2f, longest gap %.1f m\n      halves (first half / second half of each lap from the start place): %s | any 1.5 laps at speed, starting there: %s' % (k + 1, l, s, s - l, (p[-1] - s0) / L, s0, tm, ' '.join(o), ' '.join('%.2f' % x for x in laps), 100 * use, ratio, hole, ' '.join('%.2f/%.2f' % h for h in half), ' '.join('%.2f' % (T_((i + 2.5) * L) - T_((i + 1) * L)) for i in range(int((p[-1] - s0) / L - 1.5)))))
