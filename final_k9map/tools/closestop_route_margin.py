#!/usr/bin/env python3
"""Close-range stop margin along recorded drives (laptop only, bag and trajectory read-only).

    python closestop_route_margin.py BAG_DIR TRAJECTORY_CSV NAME:T0:T1 [NAME:T0:T1 ...]

For every /scan frame inside each window [T0, T1] (seconds from the first bag message) it counts the beams inside the node's
close-stop box (mzK_closestop.CloseStop with the real-car bumper 0.22 m, steering = last /drive steering_angle), whatever the
speed. Engagement needs >= min_beams (8) in 3 consecutive frames AND a previous command <= 2 m/s; this tool ignores the speed gate,
so it shows how close the walls come to triggering it on that line. Per window: frames, path length (from TRAJECTORY_CSV
base_x_m/base_y_m by bag_time_s), frames with >= min_beams, longest consecutive run, max beams and the 3 frames with most
beams (t, beams, steer, x, y).
Used 2026-12-16 on survey_model5_v1_20261215_203419 with final_map_20261215_203419/map/trajectory.csv (see
final_k9map/review/closestop_final_survey.md).
"""
import glob, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'overlay', 'files', 'src', 'f1tenth')]
import guard_bag_replay as GB   # noqa: E402
import mzK_closestop as CS      # noqa: E402


def main():
    if len(sys.argv) < 4:
        print(__doc__); sys.exit(2)
    bag, traj, wins = sys.argv[1], sys.argv[2], sys.argv[3:]
    c = GB.connect(sorted(glob.glob(os.path.join(bag, '*.db3')))[0])
    t_first = c.execute('select min(timestamp) from messages').fetchone()[0]
    S = GB.rows(c, '/scan'); D = GB.rows(c, '/drive')
    td = np.array([t for t, _ in D]); DV = np.array([GB.parse_drive(bytes(b)) for _, b in D]).reshape(-1, 2)
    P = np.genfromtxt(traj, delimiter=',', names=True)
    cs = CS.CloseStop(bumper=0.22); mb = cs.p['min_beams']
    print('rule', dict(cs.p))
    for w in wins:
        name, a, b = w.rsplit(':', 2); a, b = float(a), float(b)
        H, T, ST = [], [], []
        for ts, blob in S:
            t = (ts - t_first) * 1e-9
            if t < a or t > b:
                continue
            amin, inc, rmin, rmax, r = GB.parse_scan(bytes(blob)); obs = GB.to_obs(amin, inc, r)
            j = int(np.searchsorted(td, ts, side='right')) - 1; steer = float(DV[j, 0]) if j >= 0 else 0.
            H.append(cs.hits(obs, steer)); T.append(t); ST.append(steer)
        H = np.array(H); T = np.array(T); hit = H >= mb
        best = cur = 0
        for h in hit:
            cur = cur + 1 if h else 0; best = max(best, cur)
        sel = (P['bag_time_s'] >= a) & (P['bag_time_s'] <= b)
        xy = np.c_[P['base_x_m'][sel], P['base_y_m'][sel]]
        L = float(np.sum(np.hypot(*np.diff(xy, axis=0).T))) if len(xy) > 1 else 0.
        top = []
        for i in np.argsort(-H)[:3]:
            k = int(np.argmin(np.abs(P['bag_time_s'] - T[i])))
            top.append((round(float(T[i]), 1), int(H[i]), round(ST[i], 3), round(float(P['base_x_m'][k]), 2), round(float(P['base_y_m'][k]), 2)))
        print('%s: frames %d, path %.1f m, frames>=%d beams %d, longest consecutive %d, max beams %d, top %s' % (
            name, len(H), L, mb, int(hit.sum()), best, int(H.max()) if len(H) else 0, top))


if __name__ == '__main__':
    main()
