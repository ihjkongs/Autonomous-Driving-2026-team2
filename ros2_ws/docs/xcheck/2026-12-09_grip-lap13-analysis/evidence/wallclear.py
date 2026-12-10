"""wall clearance of the real car from its own LiDAR scans: distance from the car origin (base_link, 0.13 m behind
the LiDAR as in tools/mapping/slam.py) to the nearest scan point, and an approximate body-edge clearance."""
import sys, numpy as np
LIDAR_X = 0.13
for f in sys.argv[1:]:
    D = np.load(f)
    sc, st = D['scans'], D['scan_t']; amin, ainc = float(D['amin']), float(D['ainc'])
    ang = amin + ainc * np.arange(sc.shape[1])
    od = D['odom']; v = np.interp(st, od[:, 0], od[:, 4])
    ok = np.isfinite(sc) & (sc > 0.06) & (sc < 20)
    r = np.where(ok, sc, np.inf)
    X = r * np.cos(ang) + LIDAR_X; Y = r * np.sin(ang)          # points in the car frame (origin = base_link)
    dc = np.min(np.hypot(X, Y), 1)                               # centre (base_link) to the nearest wall point
    # body: 0.57 x 0.29 m rectangle; front at the LiDAR + 0.08 (approx.), rear 0.57 behind it
    xf, xr, hw = LIDAR_X + 0.08, LIDAR_X + 0.08 - 0.57, 0.145
    dx = np.maximum(np.maximum(xr - X, X - xf), 0); dy = np.maximum(np.abs(Y) - hw, 0)
    db = np.min(np.hypot(dx, dy), 1)
    lat = np.min(np.where(np.abs(np.cos(ang)) < 0.5, np.abs(Y), np.inf), 1)  # nearest point within +-60 deg of the side
    m = v > 1.0
    name = f.split('/')[-1][:60]
    print(f'== {name}: {m.sum()} scans moving (> 1 m/s), {m.sum() / 40:.0f} s')
    for lbl, d in (('centre to nearest wall', dc), ('body edge to nearest wall', db)):
        p = np.percentile(d[m], [0, 0.1, 1, 5, 50])
        print(f'  {lbl:26s} mean {d[m].mean():.2f}  median {p[4]:.2f}  p5 {p[3]:.2f}  p1 {p[2]:.2f}  p0.1 {p[1]:.3f}  min {p[0]:.3f} m')
    for lo, hi in ((1, 3), (3, 5), (5, 9)):
        s = m & (v >= lo) & (v < hi)
        if s.sum() > 20:
            print(f'   speed {lo}-{hi} m/s: centre mean {dc[s].mean():.2f} min {dc[s].min():.3f} | body min {db[s].min():.3f} | n {s.sum()}')
    k = np.argsort(dc + 1e9 * ~m)[:5]
    print('   closest moments (t from start, speed, centre, body):', [(round(float(st[i] - st[0]), 1), round(float(v[i]), 1), round(float(dc[i]), 3), round(float(db[i]), 3)) for i in k])
