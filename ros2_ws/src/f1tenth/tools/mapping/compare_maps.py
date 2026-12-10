"""Register two SLAM hit maps (B onto A) and draw an overlay. usage: compare_maps.py <prefA> <prefB> <out.png> [min_hits]"""
import sys, os, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from slam import Field
pa, pb, out = sys.argv[1:4]; mh = int(sys.argv[4]) if len(sys.argv) > 4 else 6
def pts(p):
    h = np.load(p + '_hits.npz'); iy, ix = np.where(h['hits'] >= mh)
    return np.stack([h['origin'][0] + (ix + .5) * float(h['res']), h['origin'][1] + (iy + .5) * float(h['res'])], 1)
A, B = pts(pa), pts(pb)
F = Field(A, A.mean(0), half=np.abs(A - A.mean(0)).max() + 6, sigma=0.1)
Bs = B[::5] - B.mean(0)
best = (-1, None)
for th in np.radians(np.arange(0, 360, 2)):
    g = np.stack(np.meshgrid(np.arange(-3, 3.01, 0.25), np.arange(-3, 3.01, 0.25), indexing='ij'), -1).reshape(-1, 2) + A.mean(0)
    g = np.column_stack([g, np.full(len(g), th)])
    sc = F.score(Bs, g); j = int(np.argmax(sc))
    if sc[j] > best[0]: best = (sc[j], g[j])
F2 = Field(A, A.mean(0), half=np.abs(A - A.mean(0)).max() + 6, sigma=0.05)
pose, sc = F2.match(Bs, best[1], 0.3, np.radians(3), 0.05, np.radians(0.5))
c, s = np.cos(pose[2]), np.sin(pose[2])
Bw = (Bs if False else (B - B.mean(0))) @ np.array([[c, s], [-s, c]]) + pose[:2]
d = np.sqrt(((Bw[::3, None, :] - A[None, ::3, :]) ** 2).sum(-1)).min(1) if len(A) < 40000 else None
print(f'registration score {sc:.3f}; B points within 0.15 m of A: {100 * (d < 0.15).mean():.0f}%' if d is not None else f'score {sc:.3f}')
allp = np.vstack([A, Bw]); lo = allp.min(0) - 1; res = 0.05
n = np.ceil((allp.max(0) + 1 - lo) / res).astype(int)
img = np.full((n[1], n[0], 3), 255, np.uint8)
ia = ((A - lo) / res).astype(int); ib = ((Bw - lo) / res).astype(int)
img[ia[:, 1], ia[:, 0]] = (0, 0, 0)
img[ib[:, 1], ib[:, 0]] = (0, 0, 230)
img = img[::-1]
cv2.imwrite(out, cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)); print(out)
