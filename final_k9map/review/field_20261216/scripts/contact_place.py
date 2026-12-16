"""Distance driven (wheel speed integral, slip ignored) and heading turned (ICP yaw, else none) from the first motion of each autonomous
start to each contact: where on the lap did the contact happen? Read only."""
import os, sys, numpy as np
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
sys.path[:0] = [R + '/tools']
import field_contact_check as F
for b in sys.argv[1:]:
    d = F.load(os.path.expanduser('~/projects/') + b); ev, _ = F.contacts(d); t0 = d['scan_t'][0]; ot = d['odom_t']; ov = d['odom_v']
    dist = np.r_[0, np.cumsum(np.maximum(ov[:-1], 0) * np.diff(ot))]
    st = [x[0] - t0 for x in d['log'] if 'enabled by' in str(x)]; sp = [x[0] - t0 for x in d['log'] if 'isabled' in str(x) or 'stop' in str(x).lower()]
    print(b, 'l at', [round(x, 2) for x in st], 'stops', [round(x, 2) for x in sp][:12])
    dt = d['drive_t'] - t0
    for e in ev:
        s0 = max([x for x in st if x <= e['t']] or [0.]); ds = np.interp(e['t'] + t0, ot, dist) - np.interp(s0 + t0, ot, dist)
        w = (dt > e['t'] - 1.5) & (dt <= e['t'] + .3)
        print('  contact t %.2f  since l %.2f s  driven %.1f m  side %s x %.2f  wheel %.2f  steer last 1.5 s %s' % (e['t'], e['t'] - s0, ds, e['side'], e['x'], e['wheel_v'], np.round(d['drive'][w, 0][::6], 2).tolist()))
