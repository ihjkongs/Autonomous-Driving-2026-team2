#!/usr/bin/env python3
"""Would a distance speed cap along the steering arc brake during normal driving? Analysis only: rosbag2 opened read-only
(sqlite immutable=1, via guard_bag_replay); nothing is driven or simulated; the cap is NOT in the node.

    python arc_cap_bag_replay.py OUT_JSON BAG_DIR[:LABEL[:T0:T1]] [...]

T0:T1 (s from the first /scan) keeps only that window, e.g. the forward outer run of the final-map survey.

Idea under review (review/W008_review.md): B touched every stopped car in the W008 sim at 2-5 m/s. A node rule
    v_cap = sqrt(2 * A * max(d - D0, 0)),  d = free distance (m, beyond the bumper) along the averaged steering arc
would slow the car before a stopped car, but it also sees walls that lie on the arc (corner entry, steering lag).
Per /scan frame: the 1080 policy beams (guard_bag_replay.to_obs); beams within HALF_W of the arc of the last STEER_AVG /drive
steering commands (mzK_closestop geometry: kappa = tan(steer)/wheelbase about the rear axle, xr behind the LiDAR), |angle| <= FOV;
d = arc length of the MIN_BEAMS-th nearest such beam minus the bumper (0.22 m real car), capped at LMAX.
Compared with the recorded /drive speed (the node's limited command, NOT ground speed): a frame "bites" when v_cap < cmd - MARGIN.
Per bag and variant: moving frames (cmd >= 1.0), biting frames, bite events (>= 2 frames), and per event time, cmd, v_cap, d, steer.
"""
import glob, json, math, os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'overlay', 'files', 'src', 'f1tenth')]
import guard_bag_replay as GB      # noqa: E402

ANG = np.linspace(-2.35, 2.35, 1080); COS = np.cos(ANG); SIN = np.sin(ANG)
GEOM = dict(bumper=0.22, xr=0.32, wheelbase=0.33, fov_deg=60., min_beams=5, steer_avg=4, lmax=6.0)
VARIANTS = {
    'A6_w15': dict(A=6., D0=0.3, half_w=0.15),
    'A6_w10': dict(A=6., D0=0.3, half_w=0.10),
    'A4_w10': dict(A=4., D0=0.3, half_w=0.10),
    'A8_w10': dict(A=8., D0=0.3, half_w=0.10),
}
MARGIN = 0.3


def arc_free(obs, steer, half_w, g=GEOM):
    r = obs; x = r * COS; y = r * SIN
    ok = (np.abs(ANG) <= math.radians(g['fov_deg'])) & (r > .02)
    kap = math.tan(steer) / g['wheelbase']
    if abs(kap) < 1e-3:
        s = x; dev = np.abs(y)
    else:
        R = 1. / kap; X = x + g['xr']
        dev = np.abs(np.hypot(X, y - R) - abs(R))
        phi = np.arctan2(X, (R - y) * np.sign(R)); s = abs(R) * phi - g['xr']
    m = ok & (s > 0) & (dev <= half_w)
    ss = np.sort(s[m])
    if len(ss) < g['min_beams']: return g['lmax']
    return float(min(max(ss[g['min_beams'] - 1] - g['bumper'], 0.), g['lmax']))


def replay(bag, t_lo=-1., t_hi=1e9):
    db = sorted(glob.glob(os.path.join(bag, '*.db3')))[0]; c = GB.connect(db)
    S = GB.rows(c, '/scan'); D = GB.rows(c, '/drive')
    td = np.array([t for t, _ in D], np.int64); DV = np.array([GB.parse_drive(bytes(b)) for _, b in D]).reshape(-1, 2)
    t0 = S[0][0] * 1e-9; sh = []
    st = {k: dict(moving=0, bite=0, events=[]) for k in VARIANTS}; cur = {k: None for k in VARIANTS}
    for ts, b in S:
        t = ts * 1e-9 - t0
        if not (t_lo <= t <= t_hi): continue
        amin, inc, rmin, rmax, r = GB.parse_scan(bytes(b)); obs = np.asarray(GB.to_obs(amin, inc, r), np.float64)[-1080:]
        j = int(np.searchsorted(td, ts, side='right')) - 1
        steer, cmd = (float(DV[j, 0]), float(DV[j, 1])) if j >= 0 else (0., 0.)
        sh.append(steer); del sh[:-GEOM['steer_avg']]; sa = float(np.mean(sh))
        for k, p in VARIANTS.items():
            s = st[k]
            if cmd < 1.0:
                if cur[k] is not None: s['events'].append(cur[k]); cur[k] = None
                continue
            s['moving'] += 1
            d = arc_free(obs, sa, p['half_w']); cap = math.sqrt(2 * p['A'] * max(d - p['D0'], 0.))
            if cap < cmd - MARGIN:
                s['bite'] += 1
                e = cur[k]
                if e is None: e = cur[k] = dict(t=round(t, 2), frames=0, cmd_max=0., deficit_max=0., cap_min=99., d_min=99., steer=round(sa, 3))
                e['frames'] += 1; e['cmd_max'] = round(max(e['cmd_max'], cmd), 2); e['deficit_max'] = round(max(e['deficit_max'], cmd - cap), 2)
                e['cap_min'] = round(min(e['cap_min'], cap), 2); e['d_min'] = round(min(e['d_min'], d), 2)
            elif cur[k] is not None: s['events'].append(cur[k]); cur[k] = None
    out = {}
    for k in VARIANTS:
        if cur[k] is not None: st[k]['events'].append(cur[k])
        s = st[k]; ev = [e for e in s['events'] if e['frames'] >= 2]
        s['n_events'] = len(ev); s['bite_s'] = round(s['bite'] / 40., 2); s['moving_s'] = round(s['moving'] / 40., 1)
        s['bite_frac'] = round(s['bite'] / max(s['moving'], 1), 3); s['events'] = ev[:80]; out[k] = s
    return dict(frames=len(S), duration_s=round(S[-1][0] * 1e-9 - t0, 1), cmd_max=round(float(DV[:, 1].max()), 2) if len(DV) else 0.,
                variants=out)


def main():
    if len(sys.argv) < 3: print(__doc__); sys.exit(2)
    res = dict(geom=GEOM, variants=VARIANTS, margin=MARGIN, bags={})
    for spec in sys.argv[2:]:
        parts = spec.split(':'); bag = parts[0]; lab = parts[1] if len(parts) > 1 and parts[1] else os.path.basename(bag.rstrip('/'))
        win = (float(parts[2]), float(parts[3])) if len(parts) > 3 else (-1., 1e9)
        r = replay(bag, *win); res['bags'][lab] = dict(bag=os.path.abspath(bag), window=win, **r)
        print(lab, r['duration_s'], 's cmd_max', r['cmd_max'],
              ' '.join(f"{k}:{v['n_events']}ev/{v['bite_s']}s/{v['moving_s']}s" for k, v in r['variants'].items()), flush=True)
    json.dump(res, open(sys.argv[1], 'w'), indent=1)


if __name__ == '__main__':
    main()
