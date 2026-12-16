"""First-straight-end bend (centre-line s 6-14), pass by pass, from lap_profile tracks (read only). The scan-to-map tracker sometimes
loses its place inside this bend, so a pass is taken by time: from the last good frame at s 4.5-6.5 to the next good frame at s 13.5-16,
and the smallest LiDAR body clearance in between is reported with the wheel speed there and on the straight before.
usage: bend_pass.py NAME=TRACK.npz[:T0:T1] [...]     (T0,T1 = only passes that start inside this time window, bag seconds)
columns of a track: t, s, lat, x, y, theta, fit, clearance, side, cx, wheel v, speed command, steer"""
import sys, numpy as np
for a in sys.argv[1:]:
    name, rest = a.split('=', 1); q = rest.split(':'); A = np.load(q[0])['A']; T0, T1 = (float(q[1]), float(q[2])) if len(q) == 3 else (-1e9, 1e9)
    t, s, fit, clr, w, cmd, st = A[:, 0], A[:, 1], A[:, 6], A[:, 7], A[:, 10], A[:, 11], A[:, 12]; good = fit < .045
    ent = np.flatnonzero(good & (s > 4.5) & (s < 6.5)); ext = np.flatnonzero(good & (s > 13.5) & (s < 16.)); P = []; last = -1e9
    for i in ent:
        if t[i] - last < 5.: continue
        j = [k for k in ent if 0 <= t[k] - t[i] < 1.0][-1]; e = ext[(t[ext] > t[j]) & (t[ext] < t[j] + 4.)]
        if not len(e): continue
        last = t[i]
        if not (T0 <= t[j] <= T1): continue
        m = (t >= t[j]) & (t <= t[e[0]]); k = np.flatnonzero(m)[np.argmin(clr[m])]; pre = (t > t[j] - 1.5) & (t <= t[j])
        P.append((t[j], t[e[0]] - t[j], w[pre].max(), w[j], 100 * clr[k], t[k], w[k], cmd[k], st[k], w[m].min(), int((clr[m] < .03).sum()), int((~good[m]).sum())))
    P = np.array(P); print('%s: passes %d | smallest clearance per pass cm: %s' % (name, len(P), ' '.join('%.1f' % x for x in P[:, 4])))
    print('   below 3 cm: %d, below 8 cm: %d, median %.1f cm | straight-end wheel max p50 %.2f (%.2f-%.2f) | wheel at the tightest point p50 %.2f | lowest wheel in the bend p50 %.2f' % (
        (P[:, 4] < 3).sum(), (P[:, 4] < 8).sum(), np.median(P[:, 4]), np.median(P[:, 2]), P[:, 2].min(), P[:, 2].max(), np.median(P[:, 6]), np.median(P[:, 9])))
    for p in P: print('   in t %7.2f  %.2f s through | straight max %.2f entry %.2f | min clr %5.1f cm at t %7.2f wheel %.2f cmd %.2f steer %+.2f | bend min wheel %.2f | frames <3cm %d, badly fitted %d' % tuple(p))
    if len(P) > 2: print('   correlation of smallest clearance with straight-end max wheel %.2f, with wheel at the tightest point %.2f' % (np.corrcoef(P[:, 4], P[:, 2])[0, 1], np.corrcoef(P[:, 4], P[:, 6])[0, 1]))
