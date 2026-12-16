import pickle, numpy as np
from scipy.ndimage import median_filter
X0, X1, HW = -0.35, 0.22, 0.15
for name in ('c3', 'c5', 'k838_1215'):
    d = pickle.load(open(name + '.pkl', 'rb')); S = d['scan'].astype(float); th = d['amin'] + d['inc'] * np.arange(S.shape[1])
    x = S * np.cos(th); y = S * np.sin(th); ok = (S > 0.05) & np.isfinite(S)
    dx = np.maximum(np.maximum(X0 - x, x - X1), 0); dy = np.maximum(abs(y) - HW, 0)
    cl = np.where(ok, np.hypot(dx, dy), np.inf)
    side = np.where(y > 0, 1, -1)
    i = np.argmin(cl, 1); c = cl[np.arange(len(cl)), i]
    d['clear'] = c; d['clear_side'] = side[np.arange(len(cl)), i]; d['clear_x'] = x[np.arange(len(cl)), i]
    pickle.dump(dict(clear=c, side=d['clear_side'], cx=d['clear_x']), open(name + '_clear.pkl', 'wb'))
    vw = np.interp(d['scan_t'], d['odom_t'], d['odom_v']); mv = vw > 0.5
    print(name, 'moving clearance percentiles (1,5,50):', np.round(np.percentile(c[mv], [1, 5, 50]), 3), ' frames <0.05:', (c[mv] < 0.05).sum(), ' <0.03:', (c[mv] < 0.03).sum(), ' <0.015:', (c[mv] < 0.015).sum())
