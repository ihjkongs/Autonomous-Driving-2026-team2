#!/usr/bin/env python3
"""Replay the hj LiDAR following guard on recorded rosbag2 (sqlite) drives. Analysis only: reads bags read-only.

    python guard_bag_replay.py PKG_SRC BAG_DIR OUT_JSON [--t0 S] [--t1 S] [--speed drive|zero] [--label NAME]

PKG_SRC  K package files/src/f1tenth (for hj_lidar_following_guard_v2 and utils.traffic_expert; nothing is written there)
BAG_DIR  rosbag2 folder with one .db3 (opened with sqlite immutable=1)
Per /scan frame it builds the 4321 guard input exactly like the node would (4 newest 1080-beam scans + ego speed) and runs:
  (V2 below: only car-like segments inside the predicted path count, static or moving)
  (V3: V2 with averaged steering, understeer, lateral-acceleration-clipped curvature, distance-growing width, 3-frame persistence)
  V0  hj guard v2 DEFAULT_PARAMS (motion test drops static-looking candidates)
  V1  same, but a static-looking candidate is KEPT when it lies in the predicted path of the current steering
      (bicycle arc, lateral distance <= sip_lat_m) within sip_range_m  -> stopped-car detection (restart-in-place rule)
Ego speed: last /drive speed before the scan (the node would use its last limited command), or '--speed odom' (wheel odometry
twist.linear.x), '--speed zero' for parked recordings.
Steering for the path test: last /drive steering_angle.
Output JSON: per-variant frame counts, kept-candidate gap histogram, events (contiguous kept frames) with time, gap, bearing,
speed, limit, and for V1 whether the candidate was kept only by the in-path rule.
"""
import argparse, glob, json, os, sqlite3, struct, sys
import numpy as np

BEAMS, FOV = 1080, 4.7
TARGETS = np.linspace(-FOV / 2, FOV / 2, BEAMS)
WHEELBASE = 0.33
SIP = dict(sip_range_m=8.0, sip_lat_m=0.35, sip_min_speed_mps=0.0)


def connect(db):
    return sqlite3.connect('file:%s?immutable=1' % os.path.abspath(db), uri=True)


def rows(c, topic):
    q = ("select m.timestamp, m.data from messages m join topics t on m.topic_id=t.id where t.name=? order by m.timestamp")
    return c.execute(q, (topic,)).fetchall()


def parse_scan(b):
    o = 4
    o += 8
    n = struct.unpack_from('<I', b, o)[0]; o += 4 + n; o = (o + 3) & ~3
    amin, amax, inc, ti, st, rmin, rmax = struct.unpack_from('<7f', b, o); o += 28
    n = struct.unpack_from('<I', b, o)[0]; o += 4
    r = np.frombuffer(b, '<f4', n, o).astype(np.float64)
    return amin, inc, rmin, rmax, r


def parse_drive(b):
    o = 4 + 8
    n = struct.unpack_from('<I', b, o)[0]; o += 4 + n; o = (o + 3) & ~3
    steer, steer_v, speed, acc, jerk = struct.unpack_from('<5f', b, o)
    return steer, speed


def parse_odom(b):
    """nav_msgs/Odometry CDR: twist.twist.linear.x (body forward speed, wheel odometry on this car)."""
    o = 4 + 8
    n = struct.unpack_from('<I', b, o)[0]; o += 4 + n
    o = (o + 3) & ~3; n = struct.unpack_from('<I', b, o)[0]; o += 4 + n      # child_frame_id
    al = lambda x: 4 + ((x - 4 + 7) & ~7)
    o = al(o); o += 7 * 8 + 36 * 8                                            # pose (point, quaternion), covariance
    vx = struct.unpack_from('<d', b, o)[0]
    return vx


def all_candidates(scan, G, p):
    """Every car-like segment of hj _candidate (same rules), as (range_min, bearing) list."""
    n = len(scan); TH, C, S = G.THETA, G.COS, G.SIN
    d = np.abs(np.diff(scan)); thr = p['break_abs_m'] + p['break_rel'] * np.minimum(scan[:-1], scan[1:])
    br = np.flatnonzero(d > thr); i0 = np.r_[0, br + 1]; i1 = np.r_[br, n - 1]; out = []
    bmax = np.deg2rad(p['bearing_max_deg'])
    for a, b in zip(i0, i1):
        if b - a + 1 < p['beams_min']:
            continue
        seg = scan[a:b + 1]; rm = float(seg.min())
        if rm > p['range_max_m'] or rm >= 29.9 or rm <= p['invalid_low_m']:
            continue
        j = a + int(np.argmin(seg))
        if abs(TH[j]) > bmax or (rm < p['near_range_m'] and abs(TH[j]) > np.deg2rad(p['near_bearing_max_deg'])):
            continue
        rM = float(seg.max())
        if rM - rm > p['depth_var_max_m']:
            continue
        width = float(np.hypot(seg[-1] * C[b] - seg[0] * C[a], seg[-1] * S[b] - seg[0] * S[a]))
        if not p['width_min_m'] <= width <= p['width_max_m']:
            continue
        if p['exclude_invalid_neighbors'] and ((a > 0 and not (p['invalid_low_m'] < scan[a - 1] < p['invalid_high_m'])) or
                                               (b < n - 1 and not (p['invalid_low_m'] < scan[b + 1] < p['invalid_high_m']))):
            continue
        jl = scan[a - 1] - rM if a > 0 else -9.; jr = scan[b + 1] - rM if b < n - 1 else -9.
        if max(jl, jr) <= p['jump_min_m']:
            continue
        out.append((rm, float(TH[j])))
    return out


def to_obs(amin, inc, r):
    """Lenient version of policy_input.scan_to_observation: non-finite -> 30 m, clip [0, 30], interpolate to training angles."""
    v = np.where(np.isfinite(r), r, 30.)
    v = np.clip(v, 0., 30.)
    a = amin + np.arange(len(v)) * inc
    if inc < 0:
        a, v = a[::-1], v[::-1]
    return np.interp(TARGETS, a, v)


def in_path(cand, steer, p):
    rm, th = cand
    x, y = rm * np.cos(th), rm * np.sin(th)
    if x <= 0 or rm > p['sip_range_m']:
        return False
    k = np.tan(steer) / WHEELBASE
    if abs(k) < 1e-4:
        dev = abs(y)
    else:
        R = 1. / k
        dev = abs(np.hypot(x, y - R) - abs(R))
    return dev <= p['sip_lat_m']


V3 = dict(steer_avg_frames=8, ku=0.008, alat_max=8.0, lat0=0.35, lat_per_m=0.03, range_max=8.0, range_min=0.25, persist=3, kappa_gain=1.0)
V4S = dict(V3, kappa_gain=0.0)     # straight corridor ahead
V4H = dict(V3, kappa_gain=0.3)     # 30 % of the steering curvature


def in_path3(cand, kappa, q):
    rm, th = cand
    x, y = rm * np.cos(th), rm * np.sin(th)
    if x <= 0 or rm > q['range_max'] or rm < q['range_min']:
        return False
    dev = abs(y) if abs(kappa) < 1e-4 else abs(np.hypot(x, y - 1. / kappa) - abs(1. / kappa))
    return dev <= q['lat0'] + q['lat_per_m'] * x


def make_v3(G, q):
    """V2 with a usable path prediction: steering averaged over the last frames, gym understeer, curvature clipped by a lateral
    acceleration limit, lateral tolerance growing with distance, candidate must persist q['persist'] frames, near returns ignored."""
    def guard_v3(obs, steer, p, memory):
        scan = np.clip(obs[3240:4320].astype(np.float64), 0., 30.)
        speed = max(0., float(obs[4320]))
        h = memory.setdefault('steer_hist', []); h.append(float(steer)); del h[:-q['steer_avg_frames']]
        st = float(np.mean(h)); kap = np.tan(st) / (WHEELBASE * (1. + q['ku'] * speed ** 2))
        kmax = q['alat_max'] / max(speed, 1.) ** 2; kap = float(np.clip(q['kappa_gain'] * kap, -kmax, kmax))
        cs = [c for c in all_candidates(scan, G, p) if in_path3(c, kap, q)]
        cand = min(cs) if cs else None
        memory['p_run'] = memory.get('p_run', 0) + 1 if cand is not None else 0
        if memory['p_run'] < q['persist']:
            cand = None
        limit, source, gap = np.inf, None, None
        if cand is not None:
            gap = cand[0] - p['sensor_to_bumper_m']; limit, source = G._limit_for_gap(gap, p), 'visible'
        if cand is not None:
            memory['run'] += 1
            if memory['run'] >= p['confirm_steps'] and gap <= p['hold_gap_max_m']:
                memory.update(gap=gap, age_s=0., travel=0., leader_speed=0., slow=False)
        else:
            memory['run'] = 0
            if memory['gap'] is not None:
                memory['age_s'] += p['dt_s']; memory['travel'] += speed * p['dt_s']
                if memory['age_s'] <= p['hold_s']:
                    held_gap = max(0., memory['gap'] - memory['travel'])
                    held_gap = max(held_gap, min(memory['gap'], G._gap_for_speed(p['hold_floor_mps'], p)))
                    held = G._limit_for_gap(held_gap, p)
                    if held < limit:
                        limit, source = held, 'held'
                else:
                    memory['gap'] = None
        return limit, dict(source=source, gap_m=gap, candidate=cand, sip=cand is not None)
    return guard_v3


def make_variant(G, sip, mode='sip'):
    """guard_speed copy. mode 'sip' (V1): only the motion-test branch changes (static candidate kept if in path).
    mode 'path' (V2): only in-path candidates count (nearest in-path one), moving or static; no creep floor for them."""
    def guard_v1(obs, steer, p, memory):
        scan = np.clip(obs[3240:4320].astype(np.float64), 0., 30.)
        speed = max(0., float(obs[4320]))
        leader_est = 0.; sip_kept = False
        if mode == 'path':
            cs = [c for c in all_candidates(scan, G, p) if in_path(c, steer, sip)]
            cand = min(cs) if cs else None; ncand = len(cs); sip_kept = cand is not None
        else:
            cand, ncand = G._candidate(scan, p)
        if cand is not None and p['motion_test'] and mode != 'path':
            closing = G._closing(obs, cand, speed, p)
            if closing is not None and closing >= p['static_rho'] * speed * np.cos(cand[1]):
                if sip is not None and speed >= sip['sip_min_speed_mps'] and in_path(cand, steer, sip):
                    sip_kept = True
                else:
                    cand = None
            elif closing is not None:
                leader_est = float(np.clip(speed * np.cos(cand[1]) - closing, 0., 8.))
        limit, source, gap = np.inf, None, None
        if cand is not None:
            gap = cand[0] - p['sensor_to_bumper_m']
            limit, source = G._limit_for_gap(gap, p), 'visible'
            if speed < p['motion_min_speed_mps'] and not sip_kept:
                limit = max(limit, p['creep_floor_mps'])
        if memory is not None and not p['stateless']:
            if cand is not None:
                memory['run'] += 1
                if memory['run'] >= p['confirm_steps'] and gap <= p['hold_gap_max_m']:
                    memory.update(gap=gap, age_s=0., travel=0., leader_speed=leader_est if p['held_leader_speed'] else 0.,
                                  slow=speed < p['motion_min_speed_mps'])
            else:
                memory['run'] = 0
                if memory['gap'] is not None:
                    memory['age_s'] += p['dt_s']
                    memory['travel'] += (speed - memory['leader_speed']) * p['dt_s']
                    if memory['age_s'] <= p['hold_s']:
                        held_gap = max(0., memory['gap'] - memory['travel'])
                        if p['hold_floor_mode'] == 'gap_clamp':
                            held_gap = max(held_gap, min(memory['gap'], G._gap_for_speed(p['hold_floor_mps'], p)))
                        held = G._limit_for_gap(held_gap, p)
                        if p['held_slow_floor'] and memory['slow']:
                            held = max(held, p['creep_floor_mps'])
                        if p['hold_floor_mode'] == 'speed':
                            held = max(held, p['hold_floor_mps'])
                        if held < limit:
                            limit, source = held, 'held'
                    else:
                        memory['gap'] = None
        return limit, dict(source=source, gap_m=gap, candidate=cand, sip=sip_kept)
    return guard_v1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pkg_src'); ap.add_argument('bag'); ap.add_argument('out')
    ap.add_argument('--t0', type=float, default=None); ap.add_argument('--t1', type=float, default=None)
    ap.add_argument('--speed', choices=['drive', 'zero', 'odom'], default='drive'); ap.add_argument('--label', default=None)
    ap.add_argument('--sip_range', type=float, default=SIP['sip_range_m']); ap.add_argument('--sip_lat', type=float, default=SIP['sip_lat_m'])
    a = ap.parse_args()
    sys.path[:0] = [a.pkg_src, os.path.join(a.pkg_src, 'installation')]
    import hj_lidar_following_guard_v2 as G
    sip = dict(SIP, sip_range_m=a.sip_range, sip_lat_m=a.sip_lat)
    P = dict(G.DEFAULT_PARAMS)
    db = sorted(glob.glob(os.path.join(a.bag, '*.db3')))[0]
    c = connect(db)
    S = rows(c, '/scan'); D = rows(c, '/drive')
    td = np.array([t for t, _ in D], dtype=np.int64); dv = [parse_drive(bytes(b)) for _, b in D]
    if a.speed == 'odom':
        Od = rows(c, '/odom'); to = np.array([t for t, _ in Od], dtype=np.int64); ov = np.array([parse_odom(bytes(b)) for _, b in Od])
    t_first = S[0][0] * 1e-9
    variants = {'V0': (lambda o, s, p, m: G.guard_speed(o, s, p, m)), 'V1': make_variant(G, sip), 'V2': make_variant(G, sip, 'path'), 'V3': make_v3(G, V3), 'V4S': make_v3(G, V4S), 'V4H': make_v3(G, V4H)}
    mem = {k: G.new_memory() for k in variants}
    hist = []
    stats = {k: dict(frames=0, kept=0, limited=0, sip_kept=0, gap_hist={}, events=[]) for k in variants}
    cur = {k: None for k in variants}
    bins = [0, 1, 2, 3, 4, 6, 8, 12]
    n_used = 0
    for ts, b in S:
        t = ts * 1e-9 - t_first
        amin, inc, rmin, rmax, r = parse_scan(bytes(b))
        hist.append(to_obs(amin, inc, r))
        if len(hist) > 4:
            hist.pop(0)
        if len(hist) < 4 or (a.t0 is not None and t < a.t0) or (a.t1 is not None and t > a.t1):
            continue
        i = int(np.searchsorted(td, ts, side='right')) - 1
        steer, cmd = dv[i] if i >= 0 else (0., 0.)
        if a.speed == 'zero':
            ego = 0.
        elif a.speed == 'odom':
            j = int(np.searchsorted(to, ts, side='right')) - 1
            ego = abs(float(ov[j])) if j >= 0 else 0.
        else:
            ego = abs(float(cmd))
        obs = np.r_[np.concatenate(hist), ego].astype(np.float32)
        n_used += 1
        for k, f in variants.items():
            lim, dbg = f(obs, float(steer), P, mem[k])
            st = stats[k]; st['frames'] += 1
            kept = dbg.get('candidate') is not None
            if kept:
                st['kept'] += 1
                g = dbg['gap_m']; lab = next((f'{lo}-{hi}' for lo, hi in zip(bins[:-1], bins[1:]) if lo <= g < hi), '12+')
                st['gap_hist'][lab] = st['gap_hist'].get(lab, 0) + 1
                if dbg.get('sip'):
                    st['sip_kept'] += 1
            limited = np.isfinite(lim) and lim < ego - 1e-6
            st['limited'] += int(limited)
            active = kept or limited
            if active:
                e = cur[k]
                if e is None:
                    e = cur[k] = dict(t_start=round(t, 3), t_end=round(t, 3), frames=0, min_gap=None, bearing_deg_at_min=None,
                                      min_limit=None, ego_at_min_limit=None, sip_frames=0, held_frames=0)
                e['t_end'] = round(t, 3); e['frames'] += 1
                if kept and (e['min_gap'] is None or dbg['gap_m'] < e['min_gap']):
                    e['min_gap'] = round(float(dbg['gap_m']), 3); e['bearing_deg_at_min'] = round(float(np.rad2deg(dbg['candidate'][1])), 1)
                if np.isfinite(lim) and (e['min_limit'] is None or lim < e['min_limit']):
                    e['min_limit'] = round(float(lim), 3); e['ego_at_min_limit'] = round(ego, 3)
                e['sip_frames'] += int(bool(dbg.get('sip'))); e['held_frames'] += int(dbg.get('source') == 'held')
            elif cur[k] is not None:
                stats[k]['events'].append(cur[k]); cur[k] = None
    for k in variants:
        if cur[k] is not None:
            stats[k]['events'].append(cur[k])
        ev = stats[k]['events']
        stats[k]['n_events'] = len(ev)
        stats[k]['n_events_slowing'] = sum(1 for e in ev if e['min_limit'] is not None and e['ego_at_min_limit'] is not None and e['min_limit'] < e['ego_at_min_limit'])
    out = dict(label=a.label or os.path.basename(a.bag.rstrip('/')), bag=os.path.abspath(db), frames_used=n_used,
               window=[a.t0, a.t1], speed_source=a.speed, sip=sip, v3=V3, v4s=V4S, v4h=V4H, guard_params='hj_lidar_following_guard_v2.DEFAULT_PARAMS',
               drive_speed_stats=dict(median=float(np.median([abs(s) for _, s in dv])) if dv else None,
                                      p95=float(np.percentile([abs(s) for _, s in dv], 95)) if dv else None),
               variants=stats)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(out, open(a.out, 'w'), indent=1)
    for k in variants:
        s = stats[k]
        print(out['label'], k, 'frames', s['frames'], 'kept', s['kept'], 'sip', s['sip_kept'], 'limited', s['limited'],
              'events', s['n_events'], 'slowing', s['n_events_slowing'], 'gaps', s['gap_hist'])


if __name__ == '__main__':
    main()
