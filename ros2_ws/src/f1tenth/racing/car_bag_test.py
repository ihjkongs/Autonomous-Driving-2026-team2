"""Open-loop replay of a real bag through CarDriver, message by message as race_node gets them
(/scan, /sensors/core, /ackermann_cmd in receive order). Checks the localization against an offline reference
(tools/mapping/loc_reference.py output) and prints what the policy would have commanded.

  python -m racing.car_bag_test <bag_dir> --ref <ref.npy> [--hits PREFIX] [--start X Y YAW] [--t1 S] [--save out.npy]
"""
import argparse
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'tools', 'mapping'))
import bagdec  # noqa: E402
from racing.car_driver import CarDriver  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('bag')
    ap.add_argument('--map', default=os.path.join(ROOT, 'installation', 'maps', 'QUAL1201'))
    ap.add_argument('--policy', default=os.path.join(ROOT, 'runs', 'bc_QUAL1201_v6', 'residual', 'policy.npz'))
    ap.add_argument('--hits', default=None)
    ap.add_argument('--ref', default=None)
    ap.add_argument('--start', type=float, nargs=3, default=None)
    ap.add_argument('--t1', type=float, default=1e9)
    ap.add_argument('--save', default=None, help='save per-scan output (.npy)')
    ap.add_argument('--loc_opt', nargs='+', default=[], metavar='KEY=VAL', help='RobustLocalizer options, e.g. fast_track=0')
    a = ap.parse_args()
    opts = {k: float(v) for k, v in (o.split('=') for o in a.loc_opt)}
    drv = CarDriver(a.map, a.policy, hits=a.hits, start_pose=a.start, loc_opts=opts)
    drv.set_enabled(True)
    msgs = [(t, 'scan', m) for t, m in bagdec.read(a.bag, '/scan')]
    msgs += [(t, 'core', m) for t, m in bagdec.read(a.bag, '/sensors/core')]
    msgs += [(t, 'cmd', m) for t, m in bagdec.read(a.bag, '/ackermann_cmd')]
    msgs.sort(key=lambda x: x[0])
    t_first = msgs[0][0]
    cmd_hist, out = [], []
    for t, kind, m in msgs:
        if t - t_first > a.t1:
            break
        if kind == 'core':
            drv.on_core(m['stamp'], m['speed'])
        elif kind == 'cmd':
            drv.on_steer(m['stamp'], m['steer']); cmd_hist.append((m['stamp'], m['steer'], m['speed']))
        elif kind == 'scan':
            steer, cmd = drv.on_scan(m['stamp'], m['ranges'], m['amin'], m['ainc'])
            d = drv.last
            out.append([m['stamp'] + drv.loc.T, d['x'], d['y'], d['yaw'], d['quality'], d['v_wheel'], steer, cmd, d['t_total']])
    out = np.array(out); ch = np.array(cmd_hist)
    print(f'{len(out)} scans, compute median {1e3 * np.median(out[:, 8]):.1f} ms, p99 {1e3 * np.percentile(out[:, 8], 99):.1f} ms, '
          f'first scan {1e3 * out[0, 8]:.0f} ms, re-localized {drv.loc.n_reloc}x')
    mv = out[:, 5] > 0.3
    if a.ref:
        r = np.load(a.ref)
        m = mv & (out[:, 0] >= r[0, 0]) & (out[:, 0] <= r[-1, 0])
        x = np.interp(out[m, 0], r[:, 0], r[:, 1]); y = np.interp(out[m, 0], r[:, 0], r[:, 2])
        e = np.hypot(out[m, 1] - x, out[m, 2] - y)
        print(f'localization vs reference (moving): p50 {np.median(e):.3f} m, p95 {np.percentile(e, 95):.2f} m, '
              f'>0.5 m {100 * np.mean(e > 0.5):.1f}%, >1 m {100 * np.mean(e > 1):.1f}%, first {e[0]:.2f} m')
    # what the policy wanted vs what the car was told (model24 drove these bags)
    st_real = np.interp(out[:, 0], ch[:, 0], ch[:, 1]); sp_real = np.interp(out[:, 0], ch[:, 0], ch[:, 2])
    print(f'policy steer vs driven steer: corr {np.corrcoef(out[mv, 6], st_real[mv])[0, 1]:.2f}; '
          f'policy speed cmd mean {out[mv, 7].mean():.2f} (real {out[mv, 7].mean() * drv.cmd_erpm_gain / drv.erpm_per_mps:.2f} m/s) '
          f'vs driven cmd mean {sp_real[mv].mean():.2f}')
    print(f'quality median {np.median(out[mv, 4]):.2f}')
    if a.save:  # columns: t, x, y, yaw, quality, wheel speed, steer, speed command, compute time
        np.save(a.save, out)


if __name__ == '__main__':
    main()
