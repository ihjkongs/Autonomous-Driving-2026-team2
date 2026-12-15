#!/usr/bin/env python3
"""Replay the close-range stop rule (overlay mzK_closestop.CloseStop) on recorded rosbag2 drives. Analysis only: bags are opened
read-only (sqlite immutable=1); nothing is driven or simulated.

    python closestop_bag_replay.py OUT_JSON BAG_DIR:SPEED[:LABEL] [BAG_DIR:SPEED[:LABEL] ...]

SPEED  odom (wheel odometry twist.linear.x) | drive (last /drive speed, as the node's last command) | zero (parked recordings)
Steering for a bent box: last /drive steering_angle (0 when the bag has no /drive).
Each /scan frame is turned into the 1080 policy beams (guard_bag_replay.to_obs) and fed to several rule variants (VARIANTS).
Per bag and variant: frames, frames with a hit (>= min_beams in the box), engagements, stopped seconds, and each engagement
(time, ego speed and averaged steering at engage, nearest range in the box, frames).
"""
import glob, json, os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'overlay', 'files', 'src', 'f1tenth')]
import guard_bag_replay as GB      # noqa: E402
import mzK_closestop as CS         # noqa: E402

VARIANTS = {
    'P08_nogate': dict(gap=.8, half_w=.20, min_beams=5, vmax=99., kappa_gain=0., bumper=.22),   # PLAN draft: straight, 0.8 m, no gate
    'S05': dict(bumper=.22, kappa_gain=0., vmax=3.),                                            # straight box 0.5 m
    'S03': dict(bumper=.22, kappa_gain=0., gap=.3, half_w=.10, vmax=3.),
    'C05_v3': dict(bumper=.22, vmax=3.),                                                        # box bent along the steering arc
    'C05_v2': dict(bumper=.22),                                                                 # = node default (vmax 2.0)
    'C05_v2_sim': dict(),                                                                       # = sim default (bumper 0.13)
}


def replay(bag, speed):
    db = sorted(glob.glob(os.path.join(bag, '*.db3')))[0]; c = GB.connect(db)
    S = GB.rows(c, '/scan')
    if speed == 'odom':
        Od = GB.rows(c, '/odom'); to = np.array([t for t, _ in Od], np.int64); ov = np.array([GB.parse_odom(bytes(b)) for _, b in Od])
    D = GB.rows(c, '/drive'); td = np.array([t for t, _ in D], np.int64); DV = np.array([GB.parse_drive(bytes(b)) for _, b in D]).reshape(-1, 2)
    dv = DV[:, 1]; dsteer = DV[:, 0]
    R = {k: CS.CloseStop(**p) for k, p in VARIANTS.items()}
    st = {k: dict(frames=0, hit_frames=0, events=[]) for k in VARIANTS}; cur = {k: None for k in VARIANTS}
    t_first = S[0][0] * 1e-9; vmax_seen = 0.
    for ts, b in S:
        t = ts * 1e-9 - t_first
        amin, inc, rmin, rmax, r = GB.parse_scan(bytes(b)); obs = GB.to_obs(amin, inc, r)
        if speed == 'zero': v = 0.
        else:
            tt, vv = (to, ov) if speed == 'odom' else (td, dv)
            i = int(np.searchsorted(tt, ts, side='right')) - 1; v = abs(float(vv[i])) if i >= 0 else 0.
        vmax_seen = max(vmax_seen, v)
        j = int(np.searchsorted(td, ts, side='right')) - 1; steer = float(dsteer[j]) if j >= 0 else 0.
        for k, cs in R.items():
            nh = cs.hits(obs, steer); a = cs.update(obs, v, steer); s = st[k]; s['frames'] += 1; s['hit_frames'] += int(nh >= cs.p['min_beams'])
            if a:
                e = cur[k]
                if e is None:
                    m = cs.box(obs, float(np.mean(cs.sh)))
                    e = cur[k] = dict(t=round(t, 2), v_engage=round(v, 2), steer=round(float(np.mean(cs.sh)), 3),
                                      r_min=round(float(obs[m].min()), 3) if m.any() else None, frames=0)
                e['frames'] += 1
            elif cur[k] is not None: s['events'].append(cur[k]); cur[k] = None
    out = {}
    for k in VARIANTS:
        if cur[k] is not None: st[k]['events'].append(cur[k])
        s = st[k]; s['n_engage'] = len(s['events']); s['stop_s'] = round(sum(e['frames'] for e in s['events']) / 40., 2)
        s['events'] = s['events'][:40]; out[k] = s
    return dict(frames=len(S), duration_s=round(S[-1][0] * 1e-9 - t_first, 1), v_max=round(vmax_seen, 2), variants=out)


def main():
    if len(sys.argv) < 3: print(__doc__); sys.exit(2)
    res = dict(variants=VARIANTS, default=CS.DEFAULT, bags={})
    for spec in sys.argv[2:]:
        parts = spec.split(':'); bag, speed = parts[0], parts[1]; lab = parts[2] if len(parts) > 2 else os.path.basename(bag.rstrip('/'))
        r = replay(bag, speed); res['bags'][lab] = dict(bag=os.path.abspath(bag), speed=speed, **r)
        print(lab, r['duration_s'], 's vmax', r['v_max'], ' '.join(f"{k}:{v['n_engage']}/{v['stop_s']}s" for k, v in r['variants'].items()), flush=True)
    json.dump(res, open(sys.argv[1], 'w'), indent=1)


if __name__ == '__main__':
    main()
