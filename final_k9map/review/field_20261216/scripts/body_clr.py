"""Real body clearance by the sim's own measure (no driving sim): the map-matched poses of a field drive -> exact body polygon distance to the map's
road boundary (the same RasterBodyClearance the sim reports as min_clearance), on the 12/15 map and on a second map, next to the clearance the car's
own LiDAR saw (which is blind beyond +-135 deg: the rear inner corner at a hairpin tip is not seen).
usage: body_clr.py UPSTREAM_F1TENTH NEWMAP.png TRACK.npz [TRACK.npz ...]   (TRACK.npz from lap_profile.py OUT=)"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import localize as Z
sys.path.insert(0, sys.argv[1]); from utils.racing_clearance import RasterBodyClearance
from PIL import Image
X0, X1, HW = Z.F.BOX; L, Wd = X1 - X0, 2 * HW; off = (X0 + X1) / 2     # body box about the LiDAR -> centre of the box
G = {'old': RasterBodyClearance(np.asarray(Z.im), (Z.OX, Z.OY), Z.RES, L, Wd), 'new': RasterBodyClearance(np.asarray(Image.open(sys.argv[2]).convert('L'))[::-1], (Z.OX, Z.OY), Z.RES, L, Wd)}
WIN = dict(c10=(8, 11.5), c15=(13, 17.5), h1=(32, 35.8), h2=(35.8, 39.2), h3=(39.2, 43))
for f in sys.argv[3:]:
    A = np.load(f)['A']; A = A[(A[:, 6] < .035) & (A[:, 10] > .5)]; P = np.c_[A[:, 3] + off * np.cos(A[:, 5]), A[:, 4] + off * np.sin(A[:, 5]), A[:, 5]]
    u = np.unwrap(A[:, 1] * 2 * np.pi / Z.L) * Z.L / 2 / np.pi; lap = np.floor(u / Z.L); C = {k: 100 * g.measure(P)[0] for k, g in G.items()}; C['scan'] = 100 * A[:, 7]
    print(os.path.basename(f), 'frames', len(A), '| per-lap minimum body clearance cm: lowest / median over the laps (laps)')
    for w, (a, b) in WIN.items():
        m = (A[:, 1] >= a) & (A[:, 1] < b); o = []
        for k in ('scan', 'old', 'new'):
            pl = [C[k][m & (lap == q)].min() for q in np.unique(lap[m]) if (m & (lap == q)).sum() > 8]; o.append('%s %4.1f / %4.1f' % (k, min(pl), np.median(pl)))
        j = np.flatnonzero(m)[C['new'][m].argmin()]; print('  %-3s s %4.1f-%4.1f  %s (%d) | new-map lowest at s %.1f wheel %.2f steer %+.2f' % (w, a, b, ' | '.join(o), len(pl), A[j, 1], A[j, 10], A[j, 12]))
    print('  whole lap: scan %.1f, old map %.1f, new map %.1f | frames with new-map clearance 0: %d' % (C['scan'].min(), C['old'].min(), C['new'].min(), (C['new'] <= 0).sum()))
