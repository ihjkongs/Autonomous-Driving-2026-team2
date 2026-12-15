#!/usr/bin/env python3
"""CloseStop gap x vmax sweep on recorded K9 drives (laptop analysis only; bags read-only via closestop_bag_replay; no driving sim).

    python closestop_gap_sweep.py OUT_JSON BAG_ROOT          # BAG_ROOT holds the drive_k9_* bag folders below
    python closestop_gap_sweep.py --table OUT_JSON           # moving short stops per variant (v_engage >= 0.3 m/s, < 100 frames)

Variants: gap 0.5/0.8/1.0/1.2/1.5 m x vmax 2.0/2.5/3.0 m/s, bumper 0.22 (real car), other CloseStop defaults (mzK_closestop.DEFAULT).
Ego speed: wheel odometry (/odom twist.linear.x) except 224201 (last /drive speed); the node feeds its last limited command instead.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
BAGS = [('drive_k9_limit8_a4_d7_cpu_20261214_220304', 'odom'), ('drive_k9_limit8_a4_d7_cpu_20261214_175243', 'odom'),
        ('drive_k9_limit8_a4_d7_cpu_20261214_224201', 'drive'), ('drive_k9_limit8_a4_d7_cpu_20261215_132428', 'odom'),
        ('drive_k9_limit8_a3_d8_cpu_20261215_132608', 'odom'), ('drive_k9_limit8_a4_d7_cpu_20261214_162702', 'odom')]


def table(R):
    print('bags', len(R), 'seconds', round(sum(v['duration_s'] for v in R.values()), 1))
    for k in sorted(next(iter(R.values()))['variants']):
        mv = [(b[-6:], e['t'], e['v_engage'], e['steer'], e['r_min'], e['frames']) for b, v in R.items() for e in v['variants'][k]['events']
              if e['v_engage'] >= 0.3 and e['frames'] < 100]
        print(k, 'moving_short', len(mv), mv if len(mv) <= 8 else '')


if __name__ == '__main__':
    if sys.argv[1:2] == ['--table']: table(json.load(open(sys.argv[2]))); raise SystemExit
    import closestop_bag_replay as R
    R.VARIANTS.clear()
    for g in (0.5, 0.8, 1.0, 1.2, 1.5):
        for v in (2.0, 2.5, 3.0): R.VARIANTS['C%02d_v%s' % (round(g * 10), v)] = dict(bumper=.22, gap=g, vmax=v)
    res = {b: R.replay(os.path.join(sys.argv[2], b), sp) for b, sp in BAGS}
    json.dump(res, open(sys.argv[1], 'w'), indent=1, default=str); table(res)
