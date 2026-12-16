"""Floor line in front of the car without using the map (read only): share of fast, near-straight scans whose beams within +-5 deg form one flat line 6-10.5 m ahead, and the share of beams there with no return. Wheel > 4.2 m/s, |steer| < 0.12.
usage: floor_line.py BAG [...]"""
import sys, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../tools')); import field_contact_check as F
for b in sys.argv[1:]:
    try: d = F.load(os.path.expanduser('~/projects/') + b)
    except Exception: print('%-58s unreadable' % b[12:]); continue
    th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); v = np.interp(d['scan_t'], d['odom_t'], d['odom_v']); st = abs(np.interp(d['scan_t'], d['drive_t'], d['drive'][:, 0])); k = (v > 4.2) & (st < .12)
    if k.sum() < 40: print('%-58s fast straight scans %4d: too few' % (b[12:], k.sum())); continue
    s = d['scan'][k].astype(float); m = abs(th) < np.radians(5); x = (s * np.cos(th))[:, m]; g = np.isfinite(x) & (x < 60); sp = np.array([np.percentile(q[w], 90) - np.percentile(q[w], 10) if w.mean() > .6 else 9 for q, w in zip(x, g)]); md = np.array([np.median(q[w]) if w.any() else 99 for q, w in zip(x, g)]); h = (sp < 1.2) & (md > 6) & (md < 10.5)
    print('%-58s fast straight scans %4d | flat line 6-10.5 m ahead %3.0f%% (median %.1f m) | no return in front %3.0f%%' % (b[12:], k.sum(), 100 * h.mean(), np.median(md[h]) if h.any() else np.nan, 100 * (~g).mean()))
