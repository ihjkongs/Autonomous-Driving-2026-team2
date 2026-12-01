#!/usr/bin/env python3
"""Speed-scale check: compare a tape-measured distance with the wheel (ERPM) and LiDAR distances of one
straight move recorded by hj_calib_record.py.   hj_tape_check.py <csv> <tape_m> [gain=3350]
ratio > 1 means the car really travels farther (is faster) than the wheel odometry says."""
import sys
import numpy as np
csv, tape = sys.argv[1], float(sys.argv[2]); gain = float(sys.argv[3]) if len(sys.argv) > 3 else 3350.0
d = np.genfromtxt(csv, delimiter=',', names=True)
t = d['t']; ok = np.isfinite(d['erpm_meas']) & np.isfinite(t)
wheel = float(np.trapz(d['erpm_meas'][ok] / gain, t[ok]))
odom = float(np.trapz(np.nan_to_num(d['odom_v'][ok]), t[ok]))
f = d['front_m']; f = f[np.isfinite(f)]
lidar = float(np.median(f[:5]) - np.median(f[-5:])) if len(f) > 10 else float('nan')
gap = np.diff(t[ok]); print('rows %d, duration %.1f s, largest gap between rows %.2f s' % (ok.sum(), t[ok][-1] - t[ok][0], gap.max() if len(gap) else 0))
print('tape  %.3f m' % tape)
print('wheel %.3f m (ERPM/%.0f)   tape/wheel = %.3f' % (wheel, gain, tape / wheel if wheel else float('nan')))
print('odom  %.3f m (/odom twist)  tape/odom  = %.3f' % (odom, tape / odom if odom else float('nan')))
print('lidar %.3f m (front wall)   tape/lidar = %.3f  (only valid if a flat wall was straight ahead)' % (lidar, tape / lidar if lidar else float('nan')))
print('=> gain that would match the tape: %.0f (current %.0f). Do not edit vesc.yaml on this alone; repeat 3 times.' % (gain * wheel / tape if tape else float('nan'), gain))
