import pickle, numpy as np
from scipy.ndimage import median_filter, uniform_filter1d
L = 0.33
for name in ('c3', 'c5'):
    d = pickle.load(open(name + '.pkl', 'rb')); r = pickle.load(open(name + '_icp.pkl', 'rb')); t0 = d['scan_t'][0]
    t = r['t']; w = median_filter(r['dyaw'] / r['dt'], 5)
    vw = np.interp(t, d['odom_t'], d['odom_v'])
    st_drive = d['drive'][:, 0]
    # servo mapping
    sv = np.interp(d['servo_t'], d['drive_t'], st_drive)
    A = np.c_[sv, np.ones_like(sv)]; g = np.linalg.lstsq(A, d['servo'], rcond=None)[0]
    print('==', name, 'servo = %.3f*steer + %.3f' % tuple(g), 'servo range %.3f..%.3f' % (d['servo'].min(), d['servo'].max()))
    # best lag between commanded steer and measured curvature
    mov = vw > 0.8
    best = None
    for lag in np.arange(0.0, 0.40, 0.025):
        sc = np.interp(t - lag, d['drive_t'], st_drive)
        k_meas = w / np.maximum(vw, 0.1)
        k_cmd = np.tan(sc) / L
        m = mov & np.isfinite(k_meas)
        c = np.corrcoef(k_cmd[m], k_meas[m])[0, 1]
        if best is None or c > best[1]: best = (lag, c)
    lag = best[0]; print('best lag %.3f s corr %.3f' % best)
    sc = np.interp(t - lag, d['drive_t'], st_drive)
    k_meas = w / np.maximum(vw, 0.1); d_eff = np.arctan(L * k_meas)
    alat = w * vw
    print(' cmd steer bin | n | eff steer med (p25,p75) | wheel v med | alat med')
    for lo, hi in ((-0.49, -0.45), (-0.45, -0.3), (-0.3, -0.15), (-0.15, -0.05), (-0.05, 0.05), (0.05, 0.15), (0.15, 0.3), (0.3, 0.45), (0.45, 0.49)):
        m = mov & (sc >= lo) & (sc < hi) & np.isfinite(d_eff)
        if m.sum() < 5: continue
        print(' [%+.2f,%+.2f) %5d  %+.3f (%+.3f,%+.3f)  v %.2f  alat %+.1f' % (lo, hi, m.sum(), np.median(d_eff[m]), *np.percentile(d_eff[m], [25, 75]), np.median(vw[m]), np.median(alat[m])))
    # low speed, low lateral accel: steering gain check
    for vlo, vhi in ((0.8, 1.8), (1.8, 2.5), (2.5, 3.2), (3.2, 6)):
        m = mov & (vw >= vlo) & (vw < vhi) & (abs(sc) > 0.1) & np.isfinite(d_eff)
        if m.sum() < 10: continue
        ratio = d_eff[m] / sc[m]
        print('  wheel v %.1f-%.1f: n %d  eff/cmd median %.2f  (|cmd|>0.3: %s)' % (vlo, vhi, m.sum(), np.median(ratio), '%.2f n%d' % (np.median((d_eff / sc)[m & (abs(sc) > 0.3)]), (m & (abs(sc) > 0.3)).sum()) if (m & (abs(sc) > 0.3)).sum() > 5 else '-'))
    pickle.dump(dict(t=t, w=w, vw=vw, sc=sc, d_eff=d_eff, lag=lag), open(name + '_steer.pkl', 'wb'))
