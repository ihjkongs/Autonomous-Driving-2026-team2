#!/usr/bin/env python3
"""Analyse hj_calib_record.py CSVs (numpy only; runs on the Jetson or this PC).

speed   : steady segments (commanded ERPM constant) while driving straight at a flat front wall.
          v_true = -d(front)/dt (LiDAR ruler), compared with measured ERPM and /odom.
          Prints per-segment table, gain_k = ERPM_meas / v_true, and the regression
          ERPM_meas = gain_new * v_true + offset_new over all segments.
straight: drive parallel to a side wall; lateral drift of the side distance per metre travelled
          (travel from the front-wall distance, or from odom if no front wall).
servo   : fraction of samples where the servo value sits at the 0 or 1 limit (driver clipping).

Usage:
  python3 hj_calib_analyze.py speed --gain 2500 run1.csv run2.csv ...
  python3 hj_calib_analyze.py straight --side left run.csv
  python3 hj_calib_analyze.py servo run.csv
"""
import argparse
import sys

import numpy as np

COLS = ['t', 'front_m', 'left_m', 'right_m', 'erpm_meas', 'odom_v', 'erpm_cmd', 'servo_cmd', 'servo_req']


def load(path):
    d = np.genfromtxt(path, delimiter=',', names=True)
    return {c: (np.asarray(d[c], dtype=float) if c in d.dtype.names else np.full(len(d), np.nan)) for c in COLS}


def segments(cmd, t, min_s, tol):
    """Index ranges where the commanded ERPM stays within tol (relative) of the segment median."""
    out, i, n = [], 0, len(cmd)
    while i < n:
        if not np.isfinite(cmd[i]) or abs(cmd[i]) < 300:
            i += 1
            continue
        j = i
        while j + 1 < n and np.isfinite(cmd[j + 1]) and abs(cmd[j + 1] - cmd[i]) <= tol * abs(cmd[i]):
            j += 1
        if t[j] - t[i] >= min_s:
            out.append((i, j + 1))
        i = j + 1
    return out


def robust_slope(t, y):
    ok = np.isfinite(y)
    t, y = t[ok], y[ok]
    if len(t) < 8:
        return float('nan'), 0
    a, b = np.polyfit(t, y, 1)
    r = y - (a * t + b)
    keep = np.abs(r) < 3 * max(np.median(np.abs(r)) * 1.4826, 0.01)
    if keep.sum() < 8:
        return float('nan'), 0
    a, b = np.polyfit(t[keep], y[keep], 1)
    return a, int(keep.sum())


def cmd_speed(args):
    rows = []
    for path in args.csv:
        d = load(path)
        for i, j in segments(d['erpm_cmd'], d['t'], args.min_seconds, args.cmd_tol):
            sl = slice(i, j)
            f = d['front_m'][sl].copy()
            f[(f < args.min_front) | (f > args.max_front)] = np.nan
            slope, n = robust_slope(d['t'][sl], f)
            if not np.isfinite(slope) or slope >= -0.05:
                continue
            v_true = -slope
            erpm = np.nanmean(d['erpm_meas'][sl])
            odom = np.nanmean(d['odom_v'][sl])
            cmd = np.nanmedian(d['erpm_cmd'][sl])
            rows.append(dict(file=path.split('/')[-1], t0=d['t'][i] - d['t'][0], dur=d['t'][j - 1] - d['t'][i],
                             n=n, erpm_cmd=cmd, v_cmd=(cmd - args.offset) / args.gain, v_true=v_true,
                             v_odom=odom, erpm_meas=erpm, gain_k=erpm / v_true,
                             odom_err=(odom - v_true) / v_true * 100))
    if not rows:
        print('No usable segment: need constant command >= %.1f s with front wall %.1f..%.1f m'
              % (args.min_seconds, args.min_front, args.max_front))
        return 1
    print('%-24s %6s %5s %8s %6s %6s %6s %8s %7s %7s' % (
        'file', 't0', 'dur', 'erpm_cmd', 'v_cmd', 'v_true', 'v_odom', 'erpm_meas', 'gain_k', 'odom%'))
    for r in rows:
        print('%-24s %6.1f %5.1f %8.0f %6.2f %6.2f %6.2f %8.0f %7.0f %+7.1f' % (
            r['file'][:24], r['t0'], r['dur'], r['erpm_cmd'], r['v_cmd'], r['v_true'], r['v_odom'],
            r['erpm_meas'], r['gain_k'], r['odom_err']))
    vt = np.array([r['v_true'] for r in rows])
    em = np.array([r['erpm_meas'] for r in rows])
    gk = np.array([r['gain_k'] for r in rows])
    print('\ngain_k mean %.0f, spread (max-min)/mean %.1f%%  (<=5%% means linear)' % (
        gk.mean(), (gk.max() - gk.min()) / gk.mean() * 100))
    if len(rows) >= 2 and np.ptp(vt) > 0.3:
        a, b = np.polyfit(vt, em, 1)
        pred = a * vt + b
        r2 = 1 - ((em - pred) ** 2).sum() / max(((em - em.mean()) ** 2).sum(), 1e-9)
        print('regression ERPM_meas = %.0f * v_true + %.0f   (R2 %.3f)' % (a, b, r2))
        print('-> speed_to_erpm_gain candidate %.0f; intercept %.0f ERPM = %.3f m/s' % (a, b, b / a))
    else:
        print('regression needs >= 2 speeds at least 0.3 m/s apart; use gain_k mean')
    print('odom error now: ' + ', '.join('%.1f m/s %+.1f%%' % (r['v_true'], r['odom_err']) for r in rows))
    return 0


def cmd_straight(args):
    d = load(args.csv)
    side = d[args.side + '_m']
    seg = segments(d['erpm_cmd'], d['t'], args.min_seconds, args.cmd_tol)
    if not seg:
        print('No steady segment')
        return 1
    for i, j in seg:
        sl = slice(i, j)
        t = d['t'][sl]
        if np.isfinite(d['front_m'][sl]).sum() > 8 and np.nanmax(d['front_m'][sl]) < 30:
            travel = d['front_m'][sl][0] - d['front_m'][sl]
        else:
            v = np.nan_to_num(d['odom_v'][sl])
            travel = np.concatenate([[0], np.cumsum(0.5 * (v[1:] + v[:-1]) * np.diff(t))])
        ok = np.isfinite(side[sl]) & np.isfinite(travel)
        if ok.sum() < 8 or np.ptp(travel[ok]) < 1.0:
            continue
        a, _ = np.polyfit(travel[ok], side[sl][ok], 1)
        sign = 'toward' if a < 0 else 'away from'
        print('segment %.1f s, travel %.2f m: drift %+.1f cm per 5 m (%s the %s wall)' % (
            t[-1] - t[0], np.ptp(travel[ok]), a * 500, sign, args.side))
    print('target: |drift| <= 5 cm per 5 m. Drift toward the LEFT wall = car pulls left.')
    return 0


def cmd_servo(args):
    d = load(args.csv)
    s = d['servo_cmd'][np.isfinite(d['servo_cmd'])]
    if not len(s):
        print('no servo samples')
        return 1
    hi = (s >= args.servo_max - 1e-3).mean() * 100
    lo = (s <= args.servo_min + 1e-3).mean() * 100
    print('servo range %.3f..%.3f, at max %.1f%%, at min %.1f%% of samples' % (s.min(), s.max(), hi, lo))
    r = d['servo_req'][np.isfinite(d['servo_req'])]
    if len(r):
        over = (r > args.servo_max + 1e-6).mean() * 100
        under = (r < args.servo_min - 1e-6).mean() * 100
        print('requested servo %.3f..%.3f: above max %.1f%%, below min %.1f%% of samples -> clipped' % (r.min(), r.max(), over, under))
        print('requested max %.3f vs servo_max %.3f: left-limit shortfall %.3f servo units' % (r.max(), args.servo_max, max(0, r.max() - args.servo_max)))
    print('values at a limit mean the driver clipped the command (vesc_driver "clipping" warning).')
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='mode', required=True)
    s = sub.add_parser('speed')
    s.add_argument('csv', nargs='+')
    s.add_argument('--gain', type=float, required=True, help='current speed_to_erpm_gain')
    s.add_argument('--offset', type=float, default=0.0, help='current speed_to_erpm_offset')
    s.add_argument('--min-seconds', type=float, default=0.8)
    s.add_argument('--cmd-tol', type=float, default=0.01)
    s.add_argument('--min-front', type=float, default=1.0)
    s.add_argument('--max-front', type=float, default=10.0)
    s = sub.add_parser('straight')
    s.add_argument('csv')
    s.add_argument('--side', choices=['left', 'right'], required=True)
    s.add_argument('--min-seconds', type=float, default=0.8)
    s.add_argument('--cmd-tol', type=float, default=0.01)
    s = sub.add_parser('servo')
    s.add_argument('csv')
    s.add_argument('--servo-min', type=float, default=0.0)
    s.add_argument('--servo-max', type=float, default=1.0)
    a = p.parse_args()
    return {'speed': cmd_speed, 'straight': cmd_straight, 'servo': cmd_servo}[a.mode](a)


if __name__ == '__main__':
    sys.exit(main())
