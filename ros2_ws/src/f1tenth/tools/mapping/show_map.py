"""Draw a sim map with its centerline (and optional raceline) for inspection. usage: show_map.py <map_dir> <NAME> <out.png> [raceline.csv] [compare.csv]
raceline defaults to <NAME>_raceline.csv; compare is drawn as a thin magenta line."""
import sys, os, numpy as np, cv2, yaml
d, name, out = sys.argv[1:4]
m = yaml.safe_load(open(os.path.join(d, name, f'{name}_map.yaml')))
img = cv2.imread(os.path.join(d, name, m['image']), cv2.IMREAD_GRAYSCALE)
res, org = m['resolution'], m['origin']
H = img.shape[0]
vis = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
vis[img == 255] = (235, 235, 235)
def px(x, y): return int((x - org[0]) / res), int(H - 1 - (y - org[1]) / res)
cl = np.loadtxt(os.path.join(d, name, f'{name}_centerline.csv'), delimiter=',')
S = 3
vis = cv2.resize(vis, None, fx=S, fy=S, interpolation=cv2.INTER_NEAREST)
pts = np.array([px(x, y) for x, y in cl[:, :2]]) * S
cv2.polylines(vis, [pts.reshape(-1, 1, 2)], True, (200, 120, 0), 1)
for i in range(0, len(pts), 50):
    cv2.circle(vis, tuple(pts[i]), 3, (0, 0, 255) if i == 0 else (0, 160, 0), -1)
rl = sys.argv[4] if len(sys.argv) > 4 else os.path.join(d, name, f'{name}_raceline.csv')
if len(sys.argv) > 5:
    cp = np.loadtxt(sys.argv[5], delimiter=';')
    cpp = np.array([px(x, y) for x, y in cp[:, 1:3]]) * S
    cv2.polylines(vis, [cpp.reshape(-1, 1, 2)], True, (200, 0, 200), 2)
if os.path.exists(rl):
    r = np.loadtxt(rl, delimiter=';')
    rp = np.array([px(x, y) for x, y in r[:, 1:3]]) * S
    v = r[:, 5]; vn = (v - v.min()) / max(v.max() - v.min(), 1e-6)
    for i in range(len(rp)):
        c = cv2.applyColorMap(np.uint8([[255 * vn[i]]]), cv2.COLORMAP_TURBO)[0, 0].tolist()
        cv2.line(vis, tuple(rp[i]), tuple(rp[(i + 1) % len(rp)]), c, 3)
    for i in range(0, len(rp), 50):  # speed labels every 5 m
        cv2.putText(vis, f'{v[i]:.1f}', tuple(rp[i] + np.array([6, -6])), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (40, 40, 40), 1, cv2.LINE_AA)
    cv2.putText(vis, f'speed {v.min():.1f} (blue) - {v.max():.1f} m/s (red)', (10, vis.shape[0] - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
cv2.imwrite(out, vis); print(out, vis.shape)
