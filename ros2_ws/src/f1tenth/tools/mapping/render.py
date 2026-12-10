"""Render a hits grid + trajectory to PNG for inspection. usage: render.py <prefix> <out.png> [min_hits]"""
import sys
import numpy as np, cv2
p, out = sys.argv[1], sys.argv[2]
mh = int(sys.argv[3]) if len(sys.argv) > 3 else 2
h = np.load(p + '_hits.npz'); hits, org, res = h['hits'], h['origin'], float(h['res'])
P = np.load(p + '_poses.npy')
occ = hits >= mh
ys, xs = np.where(occ)
pad = 40
y0, y1, x0, x1 = ys.min() - pad, ys.max() + pad, xs.min() - pad, xs.max() + pad
img = np.full((y1 - y0, x1 - x0, 3), 255, np.uint8)
img[occ[y0:y1, x0:x1]] = (0, 0, 0)
cx = ((P[:, 1] - org[0]) / res).astype(int) - x0; cy = ((P[:, 2] - org[1]) / res).astype(int) - y0
n = len(P)
for i in range(1, n):
    col = (int(255 * i / n), 80, int(255 * (1 - i / n)))  # blue -> red over time
    cv2.line(img, (cx[i-1], cy[i-1]), (cx[i], cy[i]), col, 1)
img = img[::-1]  # y up
scale = max(1, 900 // max(img.shape[:2]))
img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
cv2.imwrite(out, img)
print(out, img.shape, 'extent %.1f x %.1f m' % ((x1 - x0) * res, (y1 - y0) * res))
