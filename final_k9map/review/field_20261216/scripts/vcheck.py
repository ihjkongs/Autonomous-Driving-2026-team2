import pickle, numpy as np
from scipy.ndimage import median_filter
L = 0.33
for name in ('survey1215', 'k9q1214', 'k838_1215', 'c3', 'c5'):
    d = pickle.load(open(name + '.pkl', 'rb')); r = pickle.load(open(name + '_icp.pkl', 'rb'))
    t = r['t']; w = median_filter(r['dyaw'] / r['dt'], 5)
    vx = median_filter(r['dx'] / r['dt'], 5)          # forward displacement of lidar frame
    vw = np.interp(t, d['odom_t'], d['odom_v'])
    out = []
    for lo, hi in ((0.5, 1.5), (1.5, 2.5), (2.5, 3.5), (3.5, 5)):
        m = (vw >= lo) & (vw < hi) & (abs(w) > 1.0) & np.isfinite(vx)
        out.append('%.2f(%d)' % (np.median(vx[m] / vw[m]), m.sum()) if m.sum() > 20 else '  -  ')
    # curvature using ICP ground speed in corners
    m = (vw > 1.5) & (vw < 3.5) & (abs(w) > 1.0)
    print('%-11s ground/wheel in corners by wheel v: %s' % (name, ' '.join(out)))
