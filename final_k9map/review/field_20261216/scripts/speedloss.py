import pickle, numpy as np
from scipy.ndimage import median_filter
for n, cap in (('c2', 2.0), ('c3', 3.0), ('c5', 5.0), ('k838_1215', 8.0), ('k9q1214', 8.0)):
    d = pickle.load(open(n + '.pkl', 'rb')); r = pickle.load(open(n + '_icp.pkl', 'rb'))
    t = r['t']; vx = median_filter(r['dx'] / r['dt'], 5)
    cmd = np.interp(t - 0.25, d['drive_t'], d['drive'][:, 1]); cmd0 = np.interp(t - 0.6, d['drive_t'], d['drive'][:, 1])
    u = np.interp(t - 0.15, d['drive_t'], d['drive'][:, 0]); vw = np.interp(t, d['odom_t'], d['odom_v'])
    steady = (abs(cmd - cmd0) < 0.05) & (cmd > 1.5) & np.isfinite(vx)
    out = []
    for lo, hi in ((0, .1), (.1, .25), (.25, .38), (.38, .5)):
        m = steady & (abs(u) >= lo) & (abs(u) < hi)
        out.append('|u| %.2f-%.2f n %4d ground/cmd %.3f wheel/cmd %.3f cmd %.2f' % (lo, hi, m.sum(), np.median(vx[m] / cmd[m]) if m.sum() > 10 else np.nan,
                                                                             np.median(vw[m] / cmd[m]) if m.sum() > 10 else np.nan, np.median(cmd[m]) if m.sum() > 10 else np.nan))
    print(n, '\n   ' + '\n   '.join(out))
