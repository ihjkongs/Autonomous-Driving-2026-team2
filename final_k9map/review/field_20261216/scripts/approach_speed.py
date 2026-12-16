"""Speed on the approach to the first-straight-end bend, by place (read only): wheel speed and command at centre-line s 2..9 m for
every pass of a lap_profile track (frames with a good map fit only), and the medians over the passes that came down the straight at speed.
usage: approach_speed.py NAME=TRACK.npz[:T0:T1] [...]"""
import sys, numpy as np
G = np.arange(2., 9.01, 1.)
for a in sys.argv[1:]:
    name, rest = a.split('=', 1); q = rest.split(':'); A = np.load(q[0])['A']; T0, T1 = (float(q[1]), float(q[2])) if len(q) == 3 else (-1e9, 1e9)
    t, s, lat, fit, clr, w, cmd = A[:, 0], A[:, 1], A[:, 2], A[:, 6], A[:, 7], A[:, 10], A[:, 11]
    idx = np.flatnonzero((fit < .04) & (s > .5) & (s < 9.5) & (t >= T0) & (t <= T1)); R = []
    for g in np.split(idx, np.flatnonzero(np.diff(t[idx]) > 3.) + 1):
        if len(g) < 8 or s[g].max() - s[g].min() < 6: continue
        o = np.argsort(s[g]); m = (t >= t[g[0]]) & (t <= t[g[-1]] + 2.5)
        R.append([t[g[0]], 100 * clr[m].min()] + list(np.interp(G, s[g][o], w[g][o])) + list(np.interp(G, s[g][o], cmd[g][o])))
    R = np.array(R); fl = R[:, 2] > 5.; print('%s: passes %d, at speed (wheel > 5 m/s at s 2) %d' % (name, len(R), fl.sum())); print('     s (m):                      ' + ' '.join('%5.0f' % x for x in G))
    for r in R: print('   t %6.1f clr %5.1f cm | wheel %s | cmd %s' % (r[0], r[1], ' '.join('%5.2f' % x for x in r[2:10]), ' '.join('%5.2f' % x for x in r[10:18])))
    if fl.any(): print('   p50 of passes at speed | wheel %s | cmd %s' % (' '.join('%5.2f' % x for x in np.median(R[fl, 2:10], 0)), ' '.join('%5.2f' % x for x in np.median(R[fl, 10:18], 0))))
