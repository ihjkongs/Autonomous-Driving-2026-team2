"""Every pass of a field drive through the given places (read only): smallest body clearance with its side, s and wheel speed, plus entry / lowest / exit wheel speed and the mean command. Clearance is
the LiDAR points' distance to the body box (contact about 0-3 cm); it does not use the map. Places are centre-line s of LOC_MAP, made consistent with the driven distance.
usage: zone_pass.py TRACK.npz NAME=S0:S1 [...]      (TRACK from lap_profile.py with OUT= and the same LOC_MAP)"""
import sys, os, numpy as np
A = np.load(sys.argv[1])['A']; L = float(os.environ.get('LAP', 42.5 if '_sc' in os.environ.get('LOC_MAP', '') else 50.9))
def steady_s(A, half=2.0, k=1.07):
    """Place along the lap that agrees with the distance driven: where a wall has moved, single frames match another part of the map (12/16 19:56: the first bend read as s 27.8). Each
    frame gets the place most of its neighbours within +-half s agree on after adding k x wheel speed x time (circular vote, 0.5 m bins, then the median of the winners)."""
    t, v = A[:, 0], A[:, 10]; D = np.r_[0, np.cumsum((v[1:] + v[:-1]) / 2 * np.minimum(np.diff(t), .3))] * k; o = (A[:, 1] - D) % L; out = np.empty(len(A)); w = np.where(A[:, 6] < .045, 1., .2)
    for i in range(len(A)):
        j = np.flatnonzero(abs(t - t[i]) <= half); d = abs((o[j][:, None] - o[j][None] + L / 2) % L - L / 2) < 1.; b = np.argmax(d @ w[j]); q = d[b]; r = (o[j][q] - o[j][b] + L / 2) % L - L / 2; out[i] = (D[i] + o[j][b] + np.median(r)) % L
    return out
RAW = A[:, 1].copy(); A[:, 1] = steady_s(A); print('places corrected by the driven distance (> 2 m): %d of %d frames' % ((abs((A[:, 1] - RAW + L / 2) % L - L / 2) > 2).sum(), len(A)))
for a in sys.argv[2:]:
    n, r = a.split('='); lo, hi = map(float, r.split(':')); B = A[(A[:, 1] >= lo) & (A[:, 1] <= hi) & (A[:, 10] > .1)]; print('%s (s %.1f-%.1f)' % (n, lo, hi)); C = []
    if not len(B): print('  no frames'); continue
    for g in np.split(B, np.flatnonzero(np.diff(B[:, 0]) > 2.) + 1):
        if len(g) < 3: continue
        k = np.argmin(g[:, 7]); C.append(g[k, 7] * 100); print('  t %6.1f  clr %5.1f cm %s x %+.2f at s %5.1f wheel %.2f cmd %.2f steer %+.2f | wheel in %.2f min %.2f out %.2f | %.2f s | fit %.0f cm' % (g[0, 0], C[-1], 'L' if g[k, 8] > 0 else 'R', g[k, 9], g[k, 1], g[k, 10], g[k, 11], g[k, 12], g[0, 10], g[:, 10].min(), g[-1, 10], g[-1, 0] - g[0, 0], 100 * np.median(g[:, 6])))
    if C: print('  passes %d | clearance min %.1f median %.1f cm | under 3 cm: %d' % (len(C), min(C), np.median(C), sum(c < 3 for c in C)))
