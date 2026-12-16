import pickle, numpy as np
from scipy.ndimage import median_filter
from scipy.optimize import least_squares
L = 0.33
def prep(name):
    d = pickle.load(open(name + '.pkl', 'rb')); r = pickle.load(open(name + '_icp.pkl', 'rb'))
    t = r['t']; w = median_filter(r['dyaw'] / r['dt'], 5); vx = median_filter(r['dx'] / r['dt'], 5)
    vw = np.interp(t, d['odom_t'], d['odom_v']); sc = np.interp(t - 0.15, d['drive_t'], d['drive'][:, 0])
    m = (vw > 0.5) & (abs(sc) > 0.15) & np.isfinite(w) & np.isfinite(vx) & (vx > 0.3)
    return sc[m], vx[m], (w[m] / vx[m]) * L
B = ['survey1215', 'k9q1214', 'k838_1215', 'c3', 'c5', 'c2']
D = {n: prep(n) for n in B}
U = np.concatenate([D[n][0] for n in B]); V = np.concatenate([D[n][1] for n in B]); K = np.concatenate([D[n][2] for n in B])
def m1(q, U, V): return np.tan(q[0] * U + q[1]) / (1 + q[2] * V ** 2)
def m2(q, U, V):
    kl = np.tan(q[0] * U + q[1]) / (1 + q[2] * V ** 2); a = V ** 2 * np.abs(kl) / L
    return kl / (1 + (a / q[3]) ** q[4]) ** (1 / q[4])
F = {}
F['M1'] = least_squares(lambda q: m1(q, U, V) - K, [1.1, 0, .1], bounds=([.5, -.2, 0], [2, .2, 1]), loss='soft_l1', f_scale=.05).x
F['M2'] = least_squares(lambda q: m2(q, U, V) - K, [1.1, 0, .02, 5., 3.], bounds=([.5, -.2, 0, 1., 1.], [2, .2, 1, 20., 12.]), loss='soft_l1', f_scale=.05).x
for nm, q in F.items():
    f = m1 if nm == 'M1' else m2
    print(nm, np.round(q, 3), 'med|res| all %.4f' % np.median(abs(f(q, U, V) - K)))
    for n in B:
        u, v, k = D[n]; h = (abs(u) > .35) & (v > 1.6) & (v < 2.8)
        hm = (abs(u) > .15)
        print('   %-11s n %5d |res| %.4f bias %+.4f | hard-steer 1.6-2.8 n %4d meas/pred %.3f  (v med %.2f, |u| med %.2f)' % (
            n, hm.sum(), np.median(abs(f(q, u, v) - k)), np.median((f(q, u, v) - k) * np.sign(u)), h.sum(),
            np.median(k[h] / f(q, u[h], v[h])) if h.sum() > 5 else np.nan, np.median(v[h]) if h.sum() else np.nan, np.median(abs(u[h])) if h.sum() else np.nan))
# per-bag measured ratio by (v, |u|) cell
print('\nmeasured K / tan(U)  by ground speed x |u|  (n)')
for n in B:
    u, v, k = D[n]; row = []
    for vl, vh in ((1.5, 2.0), (2.0, 2.5), (2.5, 3.0)):
        for ul, uh in ((.15, .3), (.3, .42), (.42, .5)):
            m = (v >= vl) & (v < vh) & (abs(u) >= ul) & (abs(u) < uh)
            row.append('%.2f(%d)' % (np.median(k[m] / np.tan(u[m])), m.sum()) if m.sum() >= 15 else '   -    ')
    print('%-11s' % n, ' '.join(row))
print('cols: v1.5-2.0 [u.15-.3 .3-.42 .42-.5] | v2.0-2.5 [...] | v2.5-3.0 [...]')
pickle.dump(F, open('fit2.pkl', 'wb'))
# min radius at u=.48 vs ground speed
for nm, q in F.items():
    f = m1 if nm == 'M1' else m2
    print(nm, 'R_min(u=.48) by v:', ' '.join('%.1f:%.2f' % (v, L / f(q, np.array([.48]), np.array([v]))[0]) for v in (1.5, 1.8, 2.0, 2.2, 2.4, 2.6, 3.0)))
