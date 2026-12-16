import pickle, numpy as np
from scipy.ndimage import median_filter
from scipy.optimize import least_squares
L = 0.33
def prep(name):
    d = pickle.load(open(name + '.pkl', 'rb')); r = pickle.load(open(name + '_icp.pkl', 'rb'))
    t = r['t']; w = median_filter(r['dyaw'] / r['dt'], 5); vw = np.interp(t, d['odom_t'], d['odom_v'])
    st = d['drive'][:, 0]; best = None
    for lag in np.arange(0.0, 0.40, 0.025):
        sc = np.interp(t - lag, d['drive_t'], st); m = (vw > 0.5) & np.isfinite(w)
        c = np.corrcoef(np.tan(sc[m]), (w / np.maximum(vw, .1))[m])[0, 1]
        if best is None or c > best[1]: best = (lag, c)
    sc = np.interp(t - best[0], d['drive_t'], st)
    return t, w, vw, sc, best
print('%-11s %5s %5s | %-34s | %-28s | %s' % ('bag', 'lag', 'corr', 'kappa_meas/kappa_cmd by wheel v (n)', 'fit k, b, Ku (L / R)', 'alat p99 |max steer cmd frac>0.45'))
for name in ('survey1215', 'k9q1214', 'k838_1215', 'c3', 'c5'):
    t, w, vw, sc, (lag, corr) = prep(name)
    km = w / np.maximum(vw, .1) * L; kc = np.tan(sc)
    bins = []
    for lo, hi in ((0.5, 1.5), (1.5, 2.5), (2.5, 3.5), (3.5, 5), (5, 8)):
        m = (vw >= lo) & (vw < hi) & (abs(sc) > 0.15) & np.isfinite(km)
        bins.append('%.2f(%d)' % (np.median(km[m] / kc[m]), m.sum()) if m.sum() > 20 else '  -  ')
    fits = []
    for sgn in (1, -1):
        m = (vw > 0.5) & (sgn * sc > 0.05) & np.isfinite(km)
        f = lambda p: np.tan(p[0] * sc[m] + p[1]) / (1 + p[2] * vw[m] ** 2) - km[m]
        p = least_squares(f, [1.0, 0.0, 0.05], bounds=([0.3, -0.2, 0], [2, 0.2, 1])).x
        fits.append('%.2f %+.3f %.3f' % tuple(p))
    mv = vw > 0.5; alat = np.abs(w * vw)[mv & np.isfinite(w)]
    print('%-11s %.3f %.3f | %s | %s / %s | %.1f | %.2f' % (name, lag, corr, ' '.join(bins), fits[0], fits[1], np.percentile(alat, 99), (abs(sc[mv]) > 0.45).mean()))
# PF plant reference
for v in (1, 2, 2.5, 3, 4, 5):
    print('PF plant ratio @v=%.1f: u=0.3 -> %.2f, u=0.48 -> %.2f' % (v, np.tan(1.3 * .3 - .025) / (1 + .09 * v * v) / np.tan(.3), np.tan(1.3 * .48 - .025) / (1 + .09 * v * v) / np.tan(.48)))
