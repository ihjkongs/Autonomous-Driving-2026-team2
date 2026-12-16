"""Ground speed against the speed command and the ERPM/3350 wheel speed in field bags (read only). Ground = scan-to-scan ICP forward speed.
Steady = the command changed < 0.1 m/s over the last 0.6 s. The sim's plant factor s is ground/command. usage: ground_cmd.py BAG ..."""
import sys, os, numpy as np
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')); sys.path[:0] = [R + '/tools']
import field_contact_check as F
for b in sys.argv[1:]:
    d = F.load(os.path.join(os.path.expanduser('~/projects'), b)); t, w, vx = F.icp_rates(d); vw = np.interp(t, d['odom_t'], d['odom_v']); dt, dv = d['drive_t'], d['drive']
    c = np.interp(t - .05, dt, dv[:, 1]); u = abs(np.interp(t - .1, dt, dv[:, 0])); g = np.arange(0, .61, .05); h = np.stack([np.interp(t - x, dt, dv[:, 1]) for x in g]); st = (np.ptp(h, 0) < .1) & (c > 1.) & np.isfinite(vx) & (vx > .5)
    print(b[12:30])
    for n, m in (('steady |u|<.15', st & (u < .15)), ('steady .15-.35', st & (u >= .15) & (u < .35)), ('steady >=.35', st & (u >= .35)), ('all moving |u|>=.35', (c > 1) & (vw > 1) & (u >= .35) & np.isfinite(vx))):
        if m.sum() > 15: print('   %-20s n %4d  cmd %.2f  ground/cmd %.3f  wheel/cmd %.3f  ground/wheel %.3f' % (n, m.sum(), np.median(c[m]), np.median(vx[m] / c[m]), np.median(vw[m] / c[m]), np.median(vx[m] / vw[m])))
