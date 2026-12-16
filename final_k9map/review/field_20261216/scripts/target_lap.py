"""What the lap would be if the wheels followed (a) the limited command or (b) the model's own target exactly (read only; same path, the model would see other scans, so this is an upper bound on the gain).
usage: target_lap.py NAME=BAG:T0:T1 [...]   T0 T1 = whole laps in seconds from the first scan"""
import sys, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../tools')); import field_contact_check as F
for a in sys.argv[1:]:
    n, r = a.split('='); b, t0, t1, k = r.split(':'); k = int(k); d = F.load(os.path.expanduser('~/projects/') + b); c = F.GB.connect(d['db']); z = d['scan_t'][0]; P = F.GB.rows(c, '/agent/prediction'); pt = np.array([x[0] for x in P]) * 1e-9 - z; pv = np.array([F.FB.parse_drive(bytes(x)) for _, x in P]).reshape(-1, 2)[:, 1]
    g = np.arange(float(t0), float(t1), .01); w = np.interp(g, d['odom_t'] - z, d['odom_v']); cm = np.interp(g, d['drive_t'] - z, d['drive'][:, 1]); tg = np.clip(np.interp(g, pt, pv), .5, 8.)
    f = lambda v: .01 * np.sum(w / np.maximum(v, .5)) / k; print('%-10s %d laps: driven %.2f s/lap | wheels = limited command %.2f | wheels = model target (no limiter, no lag) %.2f | 0.94 x target %.2f | mean target %.2f mean wheel %.2f, target max %.2f' % (n, k, (float(t1) - float(t0)) / k, f(cm), f(tg), f(.94 * tg), tg.mean(), w.mean(), tg.max()))
