"""Wall changes between days on the QUAL1201 course: SLAM wall hits of a later bag registered onto the 12/01 map's
hits (tools/mapping/compare_maps.py registration + ICP refine), then per wall point the distance to the other day.
usage: datemap_compare.py <out_dir> <label>=<slam_prefix> ...   (writes <out_dir>/<label>_diff.png, prints stats)"""
import os, sys
import numpy as np, cv2
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'mapping')); sys.path.insert(0, ROOT)
from slam import Field
from racing.obs import Raceline
MH = 6
def pts(p, mh=MH):
    h = np.load(p + '_hits.npz'); iy, ix = np.where(h['hits'] >= mh)
    return np.stack([h['origin'][0] + (ix + .5) * float(h['res']), h['origin'][1] + (iy + .5) * float(h['res'])], 1)
def register(A, B):
    F = Field(A, A.mean(0), half=np.abs(A - A.mean(0)).max() + 6, sigma=0.1)
    Bs = B[::5] - B.mean(0); best = (-1, None)
    for th in np.radians(np.arange(0, 360, 2)):
        g = np.stack(np.meshgrid(np.arange(-3, 3.01, 0.25), np.arange(-3, 3.01, 0.25), indexing='ij'), -1).reshape(-1, 2) + A.mean(0)
        g = np.column_stack([g, np.full(len(g), th)]); sc = F.score(Bs, g); j = int(np.argmax(sc))
        if sc[j] > best[0]: best = (sc[j], g[j])
    F2 = Field(A, A.mean(0), half=np.abs(A - A.mean(0)).max() + 6, sigma=0.05)
    pose, sc = F2.match(Bs, best[1], 0.3, np.radians(3), 0.05, np.radians(0.5))
    c, s = np.cos(pose[2]), np.sin(pose[2])
    Bw = (B - B.mean(0)) @ np.array([[c, s], [-s, c]]) + pose[:2]
    tA = cKDTree(A)
    for _ in range(20):  # robust ICP refine on the points that agree (< 0.15 m)
        d, j = tA.query(Bw); m = d < 0.15
        P, Q = Bw[m], A[j[m]]; pc, qc = P.mean(0), Q.mean(0)
        U, _, Vt = np.linalg.svd((P - pc).T @ (Q - qc)); Rm = (U @ Vt).T
        if np.linalg.det(Rm) < 0: Vt[-1] *= -1; Rm = (U @ Vt).T
        Bw = (Bw - pc) @ Rm.T + qc
    return Bw, sc
if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    A = pts(os.path.join(ROOT, 'installation', 'maps', 'QUAL1201', 'QUAL1201'))
    L = Raceline(os.path.join(ROOT, 'installation', 'maps', 'QUAL1201', 'QUAL1201_raceline_alat9b.csv'))
    tL = cKDTree(L.xy)
    for arg in sys.argv[2:]:
        lab, pref = arg.split('=', 1)
        B = pts(pref); Bw, sc = register(A, B)
        dB = cKDTree(A).query(Bw)[0]          # later-day wall -> nearest 12/01 wall
        dA = cKDTree(Bw).query(A)[0]          # 12/01 wall -> nearest later-day wall
        # only walls the later bag saw near the driven line (both sides within 2.5 m of the line)
        seenA = tL.query(A)[0] < 2.5; nearB = tL.query(Bw)[0] < 2.5
        q = lambda d: ' '.join('%d%%<%dcm' % (100 * np.mean(d < t / 100), t) for t in (5, 10, 20, 40))
        print(f'{lab}: registration {sc:.3f} | later-day walls -> 12/01: {q(dB[nearB])} | 12/01 walls -> later day: {q(dA[seenA])}')
        # where: along-line position of changed walls (> 0.15 m), clustered in 1 m bins
        for nm, P, d in (('new/moved (later day)', Bw[nearB], dB[nearB]), ('missing/moved (12/01)', A[seenA], dA[seenA])):
            m = d > 0.15
            if m.sum():
                ss = L.s[tL.query(P[m])[1]]
                h, e = np.histogram(ss, bins=np.arange(0, L.length + 1, 1.0))
                spots = [(int(e[i]), int(h[i]), float(np.max(d[m][(ss >= e[i]) & (ss < e[i] + 1)]))) for i in np.where(h >= 3)[0]]
                print(f'   {nm} > 15 cm: {m.sum()} pts; at s (m, n pts, max shift m): {spots}')
        lo = np.vstack([A, Bw]).min(0) - 0.5; res = 0.025
        n = np.ceil((np.vstack([A, Bw]).max(0) + 0.5 - lo) / res).astype(int)
        img = np.full((n[1], n[0], 3), 255, np.uint8)
        ia = ((A - lo) / res).astype(int); ib = ((Bw - lo) / res).astype(int)
        img[ia[:, 1], ia[:, 0]] = (120, 120, 120)
        col = np.where((dB > 0.15)[:, None], [[0, 0, 230]], np.where((dB > 0.07)[:, None], [[0, 160, 255]], [[0, 0, 0]]))
        img[ib[:, 1], ib[:, 0]] = col
        miss = (dA > 0.15) & seenA; img[ia[miss, 1], ia[miss, 0]] = (230, 120, 0)
        for s0 in range(0, int(L.length), 5):  # s ticks along the line
            j = int(np.argmin(np.abs(L.s - s0))); p = ((L.xy[j] - lo) / res).astype(int)
            cv2.putText(img, str(s0), (p[0], n[1] - p[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 140, 0), 1)
        img = img[::-1].copy()
        for s0 in range(0, int(L.length), 5):
            j = int(np.argmin(np.abs(L.s - s0))); p = ((L.xy[j] - lo) / res).astype(int)
            cv2.putText(img, str(s0), (p[0], n[1] - p[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 140, 0), 1)
        cv2.imwrite(os.path.join(out, f'{lab}_diff.png'), img)
