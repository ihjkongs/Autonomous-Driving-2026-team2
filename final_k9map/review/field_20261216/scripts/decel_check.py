"""Was the node's deceleration limit (7) holding the command above the model's own target before the first bend? (read only)
For each bend pass: model target (/agent/prediction), limited command (/drive), wheel speed, and the command the limiter would have
given for the same targets with other deceleration limits (open loop: the car's path is taken as recorded)."""
import sys, os, numpy as np
R = '/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map'
sys.path[:0] = [R + '/tools']; import field_contact_check as F
S = '/tmp/claude-1000/s/723778740543/scratchpad'
def limiter(t, tg, cap, a, d, c0):
    out = np.empty(len(t)); c = c0
    for i in range(len(t)):
        dt = t[i] - t[i - 1] if i else 0.; x = min(tg[i], cap); c = min(max(x, c - d * dt), c + a * dt); out[i] = c
    return out
for arg in sys.argv[1:]:
    name, bag, cap = arg.split('='); cap = float(cap); d = F.load(os.path.expanduser('~/projects/') + bag); c = F.GB.connect(d['db']); t0 = d['scan_t'][0]
    P = F.GB.rows(c, '/agent/prediction'); pt = np.array([x[0] for x in P]) * 1e-9 - t0; pv = np.array([F.FB.parse_drive(bytes(x)) for _, x in P]).reshape(-1, 2)[:, 1]
    dt_, dv = d['drive_t'] - t0, d['drive'][:, 1]; A = np.load(S + '/%s.npz' % name)['A']
    # bend entries: frames where s crosses 4.5 going forward at speed
    s, tt = A[:, 1], A[:, 0]; ok = A[:, 6] < .045; I = np.flatnonzero(ok); ent = [tt[I[k]] for k in range(1, len(I)) if 5 <= s[I[k]] < 7.5 and not 5 <= s[I[k - 1]] < 13 and A[I[k], 10] > 3]
    print('== %s cap %.0f | bend entries (s 5) at t %s' % (name, cap, ' '.join('%.1f' % x for x in ent)))
    for te in ent:
        g = np.arange(te - .2, te + 1.9, .025); tg = np.interp(g, pt, pv); cm = np.interp(g, dt_, dv); w = np.interp(g, d['odom_t'] - t0, d['odom_v']); sg = np.interp(g, tt[ok], s[ok])
        alt = {x: limiter(g, tg, cap, 4., x, cm[0]) for x in (7., 8., 9., 12.)}
        gap = cm - np.minimum(tg, cap); hold = (gap > .15)
        print('  pass t %.1f | command above the target by > 0.15 m/s for %.2f s (largest %.2f m/s) | target min %.2f at t %.2f, command min %.2f, wheel min %.2f' % (
            te, hold.sum() * .025, gap.max(), tg.min(), g[tg.argmin()], cm.min(), w.min()))
        print('     rec min cmd %.2f | replayed limiter d7 %.2f d8 %.2f d9 %.2f d12 %.2f | time of min: d7 %.2f d9 %.2f | cmd 0.5 s after the min (re-acceleration): rec %.2f d9 %.2f' % (
            cm.min(), *(alt[x].min() for x in (7., 8., 9., 12.)), g[alt[7.].argmin()], g[alt[9.].argmin()], cm[min(cm.argmin() + 20, len(g) - 1)], alt[9.][min(alt[9.].argmin() + 20, len(g) - 1)]))
        for k in range(0, len(g), 6):
            print('       t %6.2f s %5.1f target %4.2f cmd %4.2f wheel %4.2f | d8 %4.2f d9 %4.2f d12 %4.2f' % (g[k], sg[k], tg[k], cm[k], w[k], alt[8.][k], alt[9.][k], alt[12.][k]))
