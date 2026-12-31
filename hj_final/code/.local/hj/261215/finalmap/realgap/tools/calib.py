"""true speed from lidar front range closing rate vs erpm/3350."""
import sys, numpy as np
D = np.load(sys.argv[1]); g = np.load(sys.argv[2]); st = D['scan_t']; S = D['scan']
N = 1080; TH = -2.35 + np.arange(N) * 4.7 / (N - 1); fr = np.abs(TH) < np.deg2rad(1.5)
rf = np.median(S[:, fr], axis=1)
v = np.interp(st, g['t'], g['v']); wz = np.interp(st, g['t'], g['wz']); acc = np.gradient(v, st)
out = []
for i in range(3, len(st) - 3):
    if not (1.5 < rf[i] < 9 and v[i] > 1.0 and abs(wz[i]) < 0.15 and acc[i] > -1.0): continue
    seg = slice(i - 3, i + 4)
    if np.ptp(rf[seg]) > 3 or np.any(np.abs(np.diff(rf[seg])) > .4): continue
    p = np.polyfit(st[seg], rf[seg], 1); out.append((st[i], -p[0], v[i], rf[i]))
o = np.array(out); r = o[:, 1] / o[:, 2]; ok = (r > .7) & (r < 1.5)
print('n', len(o), 'ok', ok.sum(), 'median ratio true/odom', np.median(r[ok]).round(3), 'IQR', np.percentile(r[ok], [25, 75]).round(3))
for lo, hi in ((1, 3), (3, 5), (5, 8)):
    m = ok & (o[:, 2] >= lo) & (o[:, 2] < hi); print(f'v {lo}-{hi}: n', m.sum(), 'ratio', np.median(r[m]).round(3) if m.any() else None)
