"""Check a localized trajectory: distance from centerline, lap times, drawing. usage: check_loc.py <MAP_DIR/NAME> <poses.npy> <out.png>"""
import sys, os, numpy as np, cv2, yaml
mp, pp, out = sys.argv[1:4]
d_, name = os.path.split(os.path.normpath(mp))
P = np.load(pp); t, x, y, th = P.T
cl = np.loadtxt(os.path.join(mp, f'{name}_centerline.csv'), delimiter=',')
d = np.hypot(x[:, None] - cl[None, :, 0], y[:, None] - cl[None, :, 1])
i = d.argmin(1); off = d.min(1); s = i * 0.1
cross = np.where((s[:-1] > 0.8 * s.max()) & (s[1:] < 0.2 * s.max()))[0]
lt = np.diff(t[cross])
print(f'max distance from centerline {off.max():.2f} m (p99 {np.percentile(off, 99):.2f}); laps {len(lt)}: {np.round(lt, 2)}')
m = yaml.safe_load(open(os.path.join(mp, f'{name}_map.yaml')))
img = cv2.imread(os.path.join(mp, m['image'])); H = img.shape[0]; res = m['resolution']; org = m['origin']
S = 3; img = cv2.resize(img, None, fx=S, fy=S, interpolation=cv2.INTER_NEAREST)
pts = np.stack([(x - org[0]) / res * S, (H - 1 - (y - org[1]) / res) * S], 1).astype(int)
for a, b in zip(pts[:-1], pts[1:]):
    cv2.line(img, tuple(a), tuple(b), (0, 0, 255), 1)
cv2.imwrite(out, img)
