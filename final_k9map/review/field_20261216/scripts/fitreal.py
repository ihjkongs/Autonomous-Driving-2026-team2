import pickle, numpy as np
from scipy.ndimage import median_filter
from scipy.optimize import least_squares
L = 0.33
def prep(name):
    d = pickle.load(open(name + '.pkl', 'rb')); r = pickle.load(open(name + '_icp.pkl', 'rb'))
    t = r['t']; w = median_filter(r['dyaw'] / r['dt'], 5); vx = median_filter(r['dx'] / r['dt'], 5)
    vw = np.interp(t, d['odom_t'], d['odom_v'])
    sc = np.interp(t - 0.15, d['drive_t'], d['drive'][:, 0])
    return dict(w=w, vx=vx, vw=vw, sc=sc)
def fit(names, speed, sel_u=0.15):
    U, V, K = [], [], []
    for n in names:
        p = prep(n); v = p['vx'] if speed == 'icp' else p['vw']
        m = (p['vw'] > 0.5) & (abs(p['sc']) > sel_u) & np.isfinite(p['w']) & np.isfinite(v) & (v > 0.3)
        U.append(p['sc'][m]); V.append(v[m]); K.append(p['w'][m] / v[m] * L)
    U, V, K = map(np.concatenate, (U, V, K))
    f = lambda q: np.tan(q[0] * U + q[1]) / (1 + q[2] * V ** 2) - K
    q = least_squares(f, [1.0, 0.0, 0.05], bounds=([0.3, -0.2, 0], [2, 0.2, 1]), loss='soft_l1', f_scale=0.05).x
    res = f(q); return q, len(U), np.median(abs(res))
for names in (['survey1215', 'k9q1214', 'k838_1215', 'c3'], ['k9q1214', 'k838_1215'], ['c3', 'c5'], ['survey1215', 'c3']):
    for sp in ('wheel', 'icp'):
        q, n, mad = fit(names, sp)
        print('%-40s %-5s k %.2f b %+.3f Ku %.3f  n %d  |res| med %.3f' % ('+'.join(names), sp, q[0], q[1], q[2], n, mad))
# feasibility at full lock u=0.48: min radius vs speed
qr = fit(['survey1215', 'k9q1214', 'k838_1215', 'c3'], 'icp')[0]
print('\nmin radius at u=+/-0.48 (left / right), ground speed v:')
for v in (1.0, 1.5, 1.8, 2.0, 2.2, 2.5, 3.0, 3.5, 4.0):
    Rreal_l = L / (np.tan(qr[0] * .48 + qr[1]) / (1 + qr[2] * v * v)); Rreal_r = L / (np.tan(qr[0] * .48 - qr[1]) / (1 + qr[2] * v * v))
    Rpf = L / (np.tan(1.3 * .48 - .025) / (1 + .09 * v * v))
    print('  v %.1f  real L %.2f R %.2f m   PF plant %.2f m' % (v, Rreal_l, Rreal_r, Rpf))
pickle.dump(qr, open('real_fit.pkl', 'wb'))
