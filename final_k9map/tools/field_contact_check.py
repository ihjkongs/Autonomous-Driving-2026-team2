#!/usr/bin/env python3
"""Wall-contact and steering-response check of a real-car drive bag (final_k9map, 2026-12-16 field analysis as one tool).
Laptop only, reads the bag (read-only sqlite, immutable), no ROS.

    python field_contact_check.py BAG_DIR_OR_DB3 [--json OUT.json] [--no-icp]

Prints
  - contact frames: LiDAR points inside the body box (x -0.35..+0.22 m, |y| <= 0.15 m from the LiDAR; bumper 0.22 as the close-stop),
    grouped into events (gap > 0.2 s), with side (L/R = which side of the car), x on the body, wheel speed, model steer range in
    the second before, and the time since |steer| first exceeded 0.40 in that steering episode
  - steering response (unless --no-icp): actual / commanded path curvature by wheel-speed bin, from scan-to-scan ICP yaw rate (2
    frames apart, median of 5) and the commanded steer 0.15 s earlier; ground/wheel speed ratio in corners
  - close-stop / assist log lines from /rosout and /agent/assist_status
Speeds: 'wheel' = /odom (ERPM / 3350), not ground speed; 'ground' = ICP forward displacement of the LiDAR frame.
Reference (12/14-12/16 bags): ratio 0.71-0.74 at wheel 1.5-2.5 m/s, 0.57-0.60 at 2.5-3.5 m/s; sim PF ~0.93 / ~0.70.
"""
import argparse, glob, json, os, struct, sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard_bag_replay as GB    # noqa: E402
import final_bag_check as FB     # noqa: E402

L_WB = 0.33
BOX = (-0.35, 0.22, 0.15)


def load(path):
    db = path if path.endswith('.db3') else sorted(glob.glob(os.path.join(path, '*.db3')))[0]
    c = GB.connect(db); T = lambda rr: np.array([r[0] for r in rr], float) * 1e-9
    d = {'db': db}
    D = GB.rows(c, '/drive'); d['drive_t'] = T(D); d['drive'] = np.array([FB.parse_drive(bytes(x)) for _, x in D]).reshape(-1, 2)
    O = GB.rows(c, '/odom'); d['odom_t'] = T(O); d['odom_v'] = np.array([GB.parse_odom(bytes(x)) for _, x in O])
    S = GB.rows(c, '/scan'); d['scan_t'] = T(S); sc = [GB.parse_scan(bytes(x)) for _, x in S]
    d['amin'], d['inc'] = sc[0][0], sc[0][1]; d['scan'] = np.array([s[4] for s in sc], np.float32)
    d['log'] = [(r[0] * 1e-9,) + FB.parse_log(bytes(r[1])) for r in GB.rows(c, '/rosout')]
    d['assist'] = [(r[0] * 1e-9, FB.cdr_string(bytes(r[1]), 4)[0]) for r in GB.rows(c, '/agent/assist_status')]
    return d


def contacts(d):
    S = d['scan'].astype(float); th = d['amin'] + d['inc'] * np.arange(S.shape[1])
    x = S * np.cos(th); y = S * np.sin(th); ok = (S > 0.05) & np.isfinite(S)
    x0, x1, hw = BOX
    cl = np.where(ok, np.hypot(np.maximum(np.maximum(x0 - x, x - x1), 0), np.maximum(abs(y) - hw, 0)), np.inf)
    i = np.argmin(cl, 1); r = np.arange(len(cl)); c = cl[r, i]; side = np.where(y[r, i] > 0, 'L', 'R'); cx = x[r, i]
    t = d['scan_t']; t0 = t[0]; vw = np.interp(t, d['odom_t'], d['odom_v'])
    dt_, st = d['drive_t'], d['drive'][:, 0]
    idx = np.flatnonzero((c < 0.03) & (vw > 0.3)); ev = []
    if len(idx):
        for g in np.split(idx, np.flatnonzero(np.diff(idx) > 8) + 1):
            j = g[np.argmin(c[g])]; te = t[g[0]]
            w = (dt_ > te - 1) & (dt_ <= te)
            lo = np.flatnonzero((dt_ > te - 3) & (dt_ <= te) & (abs(st) < 0.25)); s0 = dt_[lo[-1]] if len(lo) else te - 3
            hi = np.flatnonzero((dt_ > s0) & (dt_ <= te) & (abs(st) > 0.40))
            ev.append(dict(t=round(te - t0, 2), dur=round(t[g[-1]] - te, 2), clear_cm=round(100 * float(c[j]), 1), side=str(side[j]),
                           x=round(float(cx[j]), 2), wheel_v=round(float(vw[g[0]]), 2),
                           steer_1s=[round(float(st[w].min()), 2), round(float(st[w].max()), 2)] if w.any() else None,
                           hard_steer_s=round(float(te - dt_[hi[0]]), 2) if len(hi) else None))
    mv = vw > 0.5
    # min_cm (12/16 11:4x): same statistic as the sim's minclr (W015b C3/C4 cap 2: 13.9/14.3 cm vs field cap 2 13.8 cm)
    return ev, dict(p1_cm=round(100 * float(np.percentile(c[mv], 1)), 1) if mv.any() else None, frames_lt3cm=int(((c < 0.03) & mv).sum()),
                    min_cm=round(100 * float(c[mv & np.isfinite(c)].min()), 1) if (mv & np.isfinite(c)).any() else None)


def icp_rates(d, K=2):
    from scipy.spatial import cKDTree
    from scipy.ndimage import median_filter
    S = d['scan']; th = d['amin'] + d['inc'] * np.arange(S.shape[1])

    def pts(r):
        m = (r > 0.12) & (r < 12) & np.isfinite(r); return np.c_[r[m] * np.cos(th[m]), r[m] * np.sin(th[m])][::2]

    def icp(A, B, x0):
        tree = cKDTree(A); a, tx, ty = x0
        for _ in range(25):
            c, s = np.cos(a), np.sin(a); Bt = B @ np.array([[c, s], [-s, c]]) + [tx, ty]
            dist, idx = tree.query(Bt, distance_upper_bound=0.3); m = np.isfinite(dist)
            if m.sum() < 30: return None
            P, Q = B[m], A[idx[m]]; pm, qm = P.mean(0), Q.mean(0)
            U, _, Vt = np.linalg.svd((P - pm).T @ (Q - qm)); R = Vt.T @ U.T
            if np.linalg.det(R) < 0: Vt[1] *= -1; R = Vt.T @ U.T
            an = np.arctan2(R[1, 0], R[0, 0]); tt = qm - R @ pm; done = abs(an - a) < 1e-5 and abs(tt[0] - tx) < 1e-5
            a, tx, ty = an, tt[0], tt[1]
            if done: break
        return a, tx, ty
    n = len(S); out = np.full((n, 3), np.nan); x = (0., 0., 0.); P = [pts(S[i]) for i in range(n)]
    for i in range(n - K):
        r = icp(P[i], P[i + K], x)
        if r is None: x = (0., 0., 0.); continue
        out[i] = r; x = r
    dt = d['scan_t'][K:] - d['scan_t'][:-K]; t = d['scan_t'][:-K] + dt / 2
    w = median_filter(out[:-K, 0] / dt, 5); vx = median_filter(out[:-K, 1] / dt, 5)
    return t, w, vx


def response(d):
    t, w, vx = icp_rates(d)
    vw = np.interp(t, d['odom_t'], d['odom_v']); sc = np.interp(t - 0.15, d['drive_t'], d['drive'][:, 0])
    km = w / np.maximum(vw, .1) * L_WB; kc = np.tan(sc); out = {}
    for lo, hi in ((0.5, 1.5), (1.5, 2.5), (2.5, 3.5), (3.5, 5.0), (5.0, 8.0)):
        m = (vw >= lo) & (vw < hi) & (abs(sc) > 0.15) & np.isfinite(km)
        g = (vw >= lo) & (vw < hi) & (abs(w) > 1.0) & np.isfinite(vx)
        out['%.1f-%.1f' % (lo, hi)] = dict(n=int(m.sum()), ratio=round(float(np.median(km[m] / kc[m])), 2) if m.sum() > 20 else None,
                                           ground_over_wheel=round(float(np.median(vx[g] / vw[g])), 2) if g.sum() > 20 else None)
    sat = (abs(sc) > 0.45) & (vw > 0.5)
    out['frac_steer_gt_0.45'] = round(float(sat.sum() / max((vw > 0.5).sum(), 1)), 3)
    return out


def parse_core(b):
    """vesc_msgs/VescStateStamped: 13 float64 (temp_fet, temp_motor, current_motor, current_input, avg_id, avg_iq, duty, speed ERPM,
    voltage_input, charge/energy x4) then int32 displacement, distance_traveled, fault_code."""
    o = 4 + 8; n = struct.unpack_from('<I', b, o)[0]; o += 4 + n; o = 4 + ((o - 4 + 7) & ~7)
    v = struct.unpack_from('<13d', b, o); fault = struct.unpack_from('<3i', b, o + 13 * 8)[2]
    return v[2], v[6], v[7], v[8], fault


def restart(d, path, window=8.0):
    """Each 'Autonomous drive enabled by l': what happened in the next `window` s (or until the next stop): control messages,
    close-stop / assist, model and limited speed commands, motor ERPM command, wheel speed, VESC voltage / fault, and the close-stop
    box (mzK_closestop.CloseStop, bumper 0.22, node defaults) on the newest scans with the model steering."""
    import importlib.util
    db = d['db']; c = GB.connect(db); T = lambda rr: np.array([r[0] for r in rr], float) * 1e-9
    ctl = [(r[0] * 1e-9, FB.cdr_string(bytes(r[1]), 4)[0]) for r in GB.rows(c, '/agent/control')]
    M = GB.rows(c, '/commands/motor/speed'); mt = T(M); mv = np.array([struct.unpack_from('<d', bytes(x), 4)[0] for _, x in M]) if M else np.zeros(0)
    C = GB.rows(c, '/sensors/core'); ct = T(C); core = np.array([parse_core(bytes(x)) for _, x in C]) if C else np.zeros((0, 5))
    P = GB.rows(c, '/agent/prediction'); pt = T(P); pv = np.array([FB.parse_drive(bytes(x)) for _, x in P]).reshape(-1, 2)
    rule = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'overlay/files/src/f1tenth/mzK_closestop.py')
    spec = importlib.util.spec_from_file_location('mzK_closestop_fcc', rule); CS = importlib.util.module_from_spec(spec); spec.loader.exec_module(CS)
    t0 = d['scan_t'][0]; logs = d['log']
    starts = [t for t, lv, n, m in logs if 'enabled by l' in m]; stops = [t for t, lv, n, m in logs if 'stopped by s' in m or 'heartbeat lost' in m]
    out = []
    for ts in starts:
        te = min([s for s in stops if s > ts] + [ts + window, d['scan_t'][-1]])
        w = lambda t: (t >= ts) & (t <= te)
        dw = w(d['drive_t']); ow = w(d['odom_t']); cw = w(ct) if len(ct) else np.zeros(0, bool); mw = w(mt) if len(mt) else np.zeros(0, bool)
        moved = np.flatnonzero(dw & (d['drive'][:, 1] > 0.3))
        sw = np.flatnonzero(w(d['scan_t'])); box = []
        if len(sw):
            g = CS.CloseStop(bumper=0.22)
            for i in sw:
                obs = GB.to_obs(d['amin'], d['inc'], d['scan'][i].astype(np.float64))
                st = float(np.interp(d['scan_t'][i], d['drive_t'], d['drive'][:, 0])) if len(d['drive_t']) else 0.
                box.append(g.hits(obs, st))
            obs0 = GB.to_obs(d['amin'], d['inc'], d['scan'][sw[0]].astype(np.float64)); ang = np.linspace(-2.35, 2.35, 1080)
            front = obs0[np.abs(ang) <= np.radians(30)]
            front_gap = float(np.min(front * np.cos(ang[np.abs(ang) <= np.radians(30)])) - 0.22)
        else:
            front_gap = None
        pw = w(pt)
        r = dict(t=round(ts - t0, 2), until=round(te - t0, 2),
                 control={k: sum(1 for t, m in ctl if ts - 1 <= t <= te and m == k) for k in ('start', 'stop', 'heartbeat')},
                 logs=[('%.2f' % (t - t0), m[:150]) for t, lv, n, m in logs if ts - 0.5 <= t <= te and 'scan=' not in m],
                 assist=[('%.2f' % (t - t0), m) for t, m in d['assist'] if ts - 0.5 <= t <= te],
                 model_speed_max=round(float(pv[pw, 1].max()), 2) if pw.any() else None,
                 drive_speed_max=round(float(d['drive'][dw, 1].max()), 2) if dw.any() else None,
                 first_drive_gt_0p3_s=round(float(d['drive_t'][moved[0]] - ts), 2) if len(moved) else None,
                 motor_erpm_max=round(float(mv[mw].max()), 0) if mw.any() else None,
                 wheel_v_max=round(float(np.abs(d['odom_v'][ow]).max()), 2) if ow.any() else None,
                 vesc_voltage_min=round(float(core[cw, 3].min()), 2) if cw.any() else None,
                 vesc_current_max=round(float(np.abs(core[cw, 0]).max()), 2) if cw.any() else None,
                 vesc_faults=sorted({int(x) for x in core[cw, 4]}) if cw.any() else None,
                 closestop_box_hits_first5=box[:5], closestop_frames_ge8=int(sum(h >= 8 for h in box)), scans=len(box),
                 front_gap_m_at_start=round(front_gap, 2) if front_gap is not None else None)
        out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('bag'); ap.add_argument('--json'); ap.add_argument('--no-icp', action='store_true')
    ap.add_argument('--restart', action='store_true', help='also analyse every l-start (close-stop, commands, motor, VESC)')
    a = ap.parse_args()
    d = load(a.bag); t0 = d['scan_t'][0]
    ev, cs = contacts(d)
    res = dict(bag=d['db'], seconds=round(float(d['scan_t'][-1] - t0), 1), wheel_v_max=round(float(d['odom_v'].max()), 2),
               cmd_v_max=round(float(d['drive'][:, 1].max()), 2), contacts=ev, clearance=cs,
               log=[('%.2f' % (t - t0), m[:160]) for t, lv, n, m in d['log'] if any(k in m for k in ('Close-range', 'Steer-linked', 'assist', 'stopped', 'enabled', 'speed_limit='))],
               assist=[('%.2f' % (t - t0), m) for t, m in d['assist']])
    print('== %s  %.1f s, cmd max %.2f, wheel max %.2f m/s (wheel = ERPM/3350, not ground)' % (res['bag'], res['seconds'], res['cmd_v_max'], res['wheel_v_max']))
    print('contact events (body box, < 3 cm): %d   moving clearance p1 %s cm, min %s cm (sim minclr), frames < 3 cm %d' % (len(ev), cs['p1_cm'], cs['min_cm'], cs['frames_lt3cm']))
    for e in ev:
        print('  t %7.2f dur %.2f clr %4.1f cm side %s x %+.2f | wheel %.2f m/s steer(1s) %s | |steer|>0.40 for %s s' % (
            e['t'], e['dur'], e['clear_cm'], e['side'], e['x'], e['wheel_v'], e['steer_1s'], e['hard_steer_s']))
    if not a.no_icp:
        res['response'] = response(d)
        print('steering response actual/commanded curvature by wheel speed (ref 12/14-16: 0.71-0.74 @1.5-2.5, 0.57-0.60 @2.5-3.5):')
        for k, v in res['response'].items():
            print('  %s %s' % (k, v))
    for t, m in res['log']: print('  log %s %s' % (t, m))
    for t, m in res['assist'][:20]: print('  assist %s %s' % (t, m))
    if a.restart:
        res['restart'] = restart(d, a.bag)
        print('l-starts: %d' % len(res['restart']))
        for r in res['restart']:
            print('  start t %.2f (to %.2f) control %s | model v max %s, drive v max %s, first drive>0.3 after %s s, motor ERPM max %s, wheel max %s'
                  % (r['t'], r['until'], r['control'], r['model_speed_max'], r['drive_speed_max'], r['first_drive_gt_0p3_s'], r['motor_erpm_max'], r['wheel_v_max']))
            print('    VESC V min %s, |I| max %s, faults %s | close-stop box hits first5 %s, frames>=8 %d/%d, front gap at start %s m'
                  % (r['vesc_voltage_min'], r['vesc_current_max'], r['vesc_faults'], r['closestop_box_hits_first5'], r['closestop_frames_ge8'], r['scans'], r['front_gap_m_at_start']))
            for t, m in r['logs']: print('    log %s %s' % (t, m))
            for t, m in r['assist']: print('    assist %s %s' % (t, m))
    if a.json:
        json.dump(res, open(a.json, 'w'), indent=1, ensure_ascii=False); print('[OK]', a.json)


if __name__ == '__main__':
    main()
