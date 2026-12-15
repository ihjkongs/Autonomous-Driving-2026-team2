#!/usr/bin/env python3
"""Replay the approach slow-down rule (overlay mzK_approach.ApproachSlow) on recorded rosbag2 drives. Laptop analysis only: bags are
opened read-only (sqlite immutable=1); nothing is driven or simulated. Written 2026-12-16 for orders/W014.

    python approach_bag_replay.py OUT_JSON BAG_DIR:SPEED[:LABEL] ...      SPEED odom | drive | zero (as closestop_bag_replay)
    APPROACH_OVER='{"arcs_extra": [0.0]}' python approach_bag_replay.py ...   rule overrides (W014b variants), real-car bumper kept
    python approach_bag_replay.py --table OUT_JSON

Real car: bumper 0.22 (CloseStop REAL_CAR). Per bag: frames, seconds, engagements and slow-downs. A slow-down = an engagement during
which the cap fell below the ego speed (odom wheel speed, or last /drive speed) by more than 0.1 m/s at least once, i.e. the node
would have lowered the command. For a drive with no car ahead every slow-down is a false one.
"""
import glob, json, os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'overlay', 'files', 'src', 'f1tenth')]
import guard_bag_replay as GB      # noqa: E402
import mzK_approach as AP          # noqa: E402

REAL = dict(bumper=0.22)


def replay(bag, speed, over=None):
    db = sorted(glob.glob(os.path.join(bag, '*.db3')))[0]; c = GB.connect(db)
    S = GB.rows(c, '/scan')
    if speed == 'odom':
        Od = GB.rows(c, '/odom'); to = np.array([t for t, _ in Od], np.int64); ov = np.array([GB.parse_odom(bytes(b)) for _, b in Od])
    D = GB.rows(c, '/drive')
    td = np.array([t for t, _ in D], np.int64); DV = np.array([GB.parse_drive(bytes(b)) for _, b in D]).reshape(-1, 2)
    g = AP.ApproachSlow(**dict(REAL, **(over or {}))); t_first = S[0][0] * 1e-9; vmax = 0.; slow_frames = 0; det_frames = 0
    for ts, b in S:
        t = ts * 1e-9 - t_first
        amin, inc, rmin, rmax, r = GB.parse_scan(bytes(b)); obs = GB.to_obs(amin, inc, r)
        if speed == 'zero': v = 0.
        else:
            tt, vv = (to, ov) if speed == 'odom' else (td, DV[:, 1])
            i = int(np.searchsorted(tt, ts, side='right')) - 1; v = abs(float(vv[i])) if i >= 0 else 0.
        vmax = max(vmax, v)
        j = int(np.searchsorted(td, ts, side='right')) - 1; steer = float(DV[j, 0]) if j >= 0 and len(DV) else 0.
        cap = g.update(obs, v, steer, t); det_frames += int(g.last is not None)
        if cap < v - .1:
            slow_frames += 1
            if g.cur is not None: g.cur['slowed'] = True; g.cur['v_slow_max'] = round(max(g.cur.get('v_slow_max', 0.), v), 2)
    ev = g.close()
    return dict(frames=len(S), duration_s=round(S[-1][0] * 1e-9 - t_first, 1), v_max=round(vmax, 2), det_frames=det_frames,
                n_engage=len(ev), n_slow=sum(bool(e.get('slowed')) for e in ev), slow_s=round(slow_frames / 40., 2),
                events=ev[:60], params=g.p)


def table(R):
    print('label | sec | v_max | det_frames | engage | slow-downs | slow s | first slow-downs (t, v, d, w, n, ang, cap_min)')
    for k, v in R['bags'].items():
        sl = [(e['t'], e['v'], e['d'], e['w'], e['n'], e['ang'], e['cap_min']) for e in v['events'] if e.get('slowed')][:6]
        print(k, '|', v['duration_s'], '|', v['v_max'], '|', v['det_frames'], '|', v['n_engage'], '|', v['n_slow'], '|', v['slow_s'], '|', sl)


def main():
    if sys.argv[1:2] == ['--table']: table(json.load(open(sys.argv[2]))); return
    if len(sys.argv) < 3: print(__doc__); sys.exit(2)
    over = json.loads(os.environ.get('APPROACH_OVER', '{}'))
    res = dict(default=AP.DEFAULT, real=REAL, over=over, bags={})
    for spec in sys.argv[2:]:
        parts = spec.split(':'); bag, speed = parts[0], parts[1]; lab = parts[2] if len(parts) > 2 else os.path.basename(bag.rstrip('/'))
        r = replay(bag, speed, over); res['bags'][lab] = dict(bag=os.path.abspath(bag), speed=speed, **r)
        print(lab, r['duration_s'], 's vmax', r['v_max'], 'det', r['det_frames'], 'engage', r['n_engage'], 'slow', r['n_slow'], r['slow_s'], 's', flush=True)
    json.dump(res, open(sys.argv[1], 'w'), indent=1, default=str)


if __name__ == '__main__':
    main()
