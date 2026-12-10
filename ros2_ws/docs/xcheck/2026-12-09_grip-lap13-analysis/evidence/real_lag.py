"""lag from the steering command (/ackermann_cmd, header stamp) to the SLAM yaw rate: lag maximizing correlation (v > 1.5 m/s).
Compare with sim_lag.py (same metric in the sim with known delay 50/75/100 ms)."""
import os, numpy as np
H = os.path.dirname(os.path.abspath(__file__))
for f in ['m24slam_dyn.npz', 'm24l8_dyn.npz']:
    d = np.load(os.path.join(H, f)); t, v, w, st = d['t'], d['v'], d['w'], d['steer']
    tg = np.arange(t[0], t[-1], 0.005); W, S, V = np.interp(tg, t, w), np.interp(tg, t, st), np.interp(tg, t, v)
    m = V > 1.5; c = []
    for lag in range(60):
        Ss = np.r_[np.full(lag, np.nan), S[:len(S) - lag]] if lag else S
        ok = m & np.isfinite(Ss); c.append(np.corrcoef(Ss[ok], W[ok])[0, 1])
    c = np.array(c); k = int(np.nanargmax(c))
    print(f, 'best lag %d ms corr %.3f | corr at 0/50/100/150 ms %s' % (5 * k, c[k], np.round(c[[0, 10, 20, 30]], 3)))
