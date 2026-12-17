#!/usr/bin/env python3
"""Wheel speed (ERPM/3350) against the scan-matched forward speed in every first-bend pass (read only). Forward = along the car's nose only, from scan-to-scan
ICP in a curved corridor, so it has errors and cannot tell wheel spin from sliding sideways. usage: slip_check.py NAME=BAG ...   (needs NAME_zones.txt from drive_check.sh)"""
import os, re, sys, numpy as np
from pathlib import Path
H = Path(__file__).resolve().parent; sys.path[:0] = [str(H.parents[2] / 'tools')]; import field_contact_check as F
for a in sys.argv[1:]:
    n, bag = a.split('='); d = F.load(os.path.expanduser('~/projects/') + bag); t0 = d['scan_t'][0]; o = F.icp_rates(d); t = o[0] - t0 if o[0][0] > 1e6 else o[0]; vx = o[2]
    vw = np.interp(t, d['odom_t'] - t0, d['odom_v']); cm = np.interp(t, d['drive_t'] - t0, d['drive'][:, 1]); z = (H.parent / (n + '_zones.txt')).read_text().split('bend (s')[1].split('passes')[0]
    print('== %s  first bend: pass time, clearance, entry wheel (0.9 s before), largest wheel - forward gap within 0.6 s of the tightest point' % n)
    for m in re.finditer(r't\s+([\d.]+)\s+clr\s+(-?[\d.]+)', z):
        p, c = float(m[1]), float(m[2]); k = (abs(t - p) < .6) & np.isfinite(vx); g = np.convolve((vw - vx)[k], np.ones(3) / 3, 'same') if k.sum() > 4 else np.array([np.nan]); i = int(np.argmax(g)); T = t[k]
        print('  t %6.1f clr %5.1f cm | entry wheel %.2f | gap max %+.2f at t %+.2f s: wheel %.2f forward %.2f cmd %.2f' % (p, c, np.interp(p - .9, t, vw), g[i], T[i] - p, vw[k][i], vx[k][i], cm[k][i]))
