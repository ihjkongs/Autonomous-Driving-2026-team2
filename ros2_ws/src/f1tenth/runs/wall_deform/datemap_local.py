"""Same as datemap_compare.py, but every 3 m along the line the later-day walls within 4 m are re-aligned to the
12/01 walls on their own (rigid ICP). Global SLAM bending (loop-closure drift spread over the lap) is then
removed, and what is left is local wall change. Distances are counted for the points within 1.5 m of the tile
centre's ... nearest line point. usage: datemap_local.py <label>=<slam_prefix> ..."""
import os, sys
import numpy as np
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from datemap_compare import pts, register, ROOT, Raceline
def icp(P, A, tA, it=15, gate=0.25):
    for _ in range(it):
        d, j = tA.query(P); m = d < gate
        if m.sum() < 20: break
        Q = A[j[m]]; Pm = P[m]; pc, qc = Pm.mean(0), Q.mean(0)
        U, _, Vt = np.linalg.svd((Pm - pc).T @ (Q - qc)); R = (U @ Vt).T
        if np.linalg.det(R) < 0: Vt[-1] *= -1; R = (U @ Vt).T
        P = (P - pc) @ R.T + qc
    return P
if __name__ == '__main__':
    A = pts(os.path.join(ROOT, 'installation', 'maps', 'QUAL1201', 'QUAL1201')); tA = cKDTree(A)
    L = Raceline(os.path.join(ROOT, 'installation', 'maps', 'QUAL1201', 'QUAL1201_raceline_alat9b.csv'))
    for arg in sys.argv[1:]:
        lab, pref = arg.split('=', 1)
        Bw, sc = register(A, pts(pref))
        tB = cKDTree(Bw); D = []; spots = []
        for s0 in np.arange(0, L.length, 3.0):
            c = L.xy[int(np.argmin(np.abs(L.s - s0)))]
            idx = tB.query_ball_point(c, 4.0)
            if len(idx) < 40: continue
            P = icp(Bw[idx], A, tA)
            near = np.linalg.norm(Bw[idx] - c, axis=1) < 1.5
            d = tA.query(P[near])[0]; D.append(d)
            if np.mean(d > 0.10) > 0.1: spots.append((int(s0), round(float(np.percentile(d, 90)), 2), round(float(d.max()), 2)))
        D = np.concatenate(D)
        print(f'{lab}: global reg {sc:.3f} | after local re-alignment, later-day walls -> 12/01: ' +
              ' '.join('%d%%<%dcm' % (100 * np.mean(D < t / 100), t) for t in (3, 5, 10, 20, 40)))
        print('   tiles with >10% of points over 10 cm (s, p90 m, max m):', spots)
