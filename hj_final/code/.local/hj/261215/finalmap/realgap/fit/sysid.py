"""R8Lon(first-order, asym tau, acc/dec clip, delay) fit to real wheel speed driven by /drive (x s). units: erpm/3350 ('cmd units'), s cancels."""
import numpy as np, itertools
R = '/home/rtoslab/workspace/2026-2-rccar/Autonomous-Driving-2026-team2/.local/hj/261215/finalmap/realgap/'
data = []
for b, lo, hi in (('hj1216_F62_lim8_2214', 36.6, 92.8), ('hj1216_F62_lim5_2213', 30.7, 66.0)):
    g = np.load(R + 'g_' + b + '.npz'); t = g['t']; m = (t > lo) & (t < hi)
    tt = np.arange(lo, hi, .025); data.append((np.interp(tt, t, g['drv_v']), np.interp(tt, t, g['v'])))
def sim(c, v0, tu, td, acc, dec, dl, s=1.1):
    # true units: target s*c ; real v true = s*v_meas ; compare in cmd units (divide by s)
    v = v0 * s; out = np.empty(len(c)); q = [c[0] * s] * dl
    for i in range(len(c)):
        q.append(c[i] * s); d = q.pop(0); e = d - v; a = e / (tu if e > 0 else td); a = max(-dec, min(acc, a)); v = max(0., v + a * .025); out[i] = v / s
    return out
def cost(p):
    return np.sqrt(np.mean(np.concatenate([(sim(c, v[0], *p) - v) ** 2 for c, v in data])))
base = (0.36, 0.18, 8.0, 6.5, 0); print('R8 nominal rms', round(cost(base), 3))
best = None
for tu, td, acc, dec, dl in itertools.product((0.3, 0.36, 0.42, 0.5, 0.6), (0.1, 0.14, 0.18, 0.24), (2.9, 3.5, 4.5, 8.0), (5.0, 6.5, 8.0), (0, 2, 4, 6, 8)):
    c_ = cost((tu, td, acc, dec, dl))
    if best is None or c_ < best[0]: best = (c_, (tu, td, acc, dec, dl))
print('best rms', round(best[0], 3), 'params tau_up, tau_dn, acc, dec, delay_steps(25ms)', best[1])
tu, td, acc, dec, dl = best[1]
for p in ((tu, td, acc, dec, 0), (0.36, 0.18, 8.0, 6.5, dl), (tu, td, 8.0, 6.5, dl), (0.36, 0.18, 2.9, 6.5, 0)): print(p, round(cost(p), 3))
