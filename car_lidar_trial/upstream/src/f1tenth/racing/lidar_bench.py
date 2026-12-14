"""Compute time and sanity of the LiDAR-only car path (CarDriver obs_mode='lidar': no map, no localizer), no ROS:
run it ON THE CAR (Jetson) before driving.

Replays recorded scans + wheel speed (default racing/bench_scans_1207.npz: 60 s of a 12/07 run) through CarDriver in
message order, open loop (the recorded car drove with another policy, so the policy's actions do not steer the replay),
and reports per scan: compute time (whole act(), and the policy alone), and the commands (steering, target speed).

  cd ~/ros2_ws/src/f1tenth
  python3 -m racing.lidar_bench                                       # it0650
  python3 -m racing.lidar_bench --policy runs/bc_QUAL1201_lidar/res_rl_w_ns/ckpt/it0850/policy.npz
  python3 -m racing.lidar_bench --scans other.npz --repeat 3
  python3 -m racing.lidar_bench --gate                                # + other-car gate (r850_2100 near a car)
"""
import argparse
import os
import sys
import time

for _k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_k, '1')
import numpy as np  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from racing.car_driver import CarDriver  # noqa: E402

DEFAULT_POLICY = 'runs/bc_QUAL1201_lidar/res_mpc_w/ckpt/it0650/policy.npz'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--policy', default=DEFAULT_POLICY)
    ap.add_argument('--scans', default=os.path.join(ROOT, 'racing', 'bench_scans_1207.npz'))
    ap.add_argument('--v_limit', type=float, default=8.0)
    ap.add_argument('--repeat', type=int, default=2, help='passes over the scans (the first is warm-up, not timed)')
    ap.add_argument('--gate', nargs='?', const='runs/h2h/res2_0850/ckpt/it2100/policy.npz', default=None,
                    help='other-car gate on, with this head-to-head policy')
    a = ap.parse_args()
    pol = a.policy if os.path.isabs(a.policy) else os.path.join(ROOT, a.policy)
    z = np.load(a.scans)
    st, R, core = z['scan_t'], z['ranges'], z['core']
    tt, tp, steer, vt = [], [], [], []
    for rep in range(a.repeat):
        gp = None if a.gate is None else (a.gate if os.path.isabs(a.gate) else os.path.join(ROOT, a.gate))
        drv = CarDriver('', pol, obs_mode='lidar', v_limit=a.v_limit, log=lambda s: None, gate_policy=gp, gate_opts=dict(ramp=8.0))
        drv.set_enabled(True)
        ic = 0
        for i in range(len(st)):
            while ic < len(core) and core[ic, 0] <= st[i]:
                drv.on_core(core[ic, 0], core[ic, 1]); ic += 1
            t0 = time.perf_counter()
            s, c = drv.act(float(st[i]), R[i], t0=t0)
            t1 = time.perf_counter()
            if rep:
                tt.append(t1 - t0)
                tp0 = time.perf_counter(); drv.policy.parts(drv.last['obs']); tp.append(time.perf_counter() - tp0)
                steer.append(s); vt.append(drv.last['v_target'])
    q = lambda x: f'p50 {1e3 * np.median(x):.2f} p99 {1e3 * np.percentile(x, 99):.2f} max {1e3 * np.max(x):.2f} ms'
    print(f'policy {a.policy}' + (f', gate {a.gate}' if a.gate else ''))
    print(f'scans {len(st)} x {a.repeat - 1} timed (scan period {1e3 * np.median(np.diff(st)):.1f} ms)')
    print(f'whole act()   {q(tt)}')
    print(f'policy alone  {q(tp)}')
    steer, vt = np.array(steer), np.array(vt)
    print(f'steering rad  min {steer.min():+.2f} max {steer.max():+.2f} mean |.| {np.abs(steer).mean():.2f}')
    print(f'target m/s    min {vt.min():.2f} p50 {np.median(vt):.2f} max {vt.max():.2f}')
    print(f'non-finite commands: {int((~np.isfinite(steer)).sum() + (~np.isfinite(vt)).sum())}')


if __name__ == '__main__':
    main()
