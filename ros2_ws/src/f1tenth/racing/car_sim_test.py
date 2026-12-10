"""Closed-loop check of the car pipeline in the simulator: CarDriver (the real localizer on the simulated scans, the
policy, the speed command conversion) drives the sim car, exactly as race_node does on the car. The simulator's own
localization-error model is off: the errors come from the real localizer.

  python -m racing.car_sim_test [--eps 24] [--steps 1400] [--start_err 0.5 0.3]
Each episode starts at rest on a straight, the driver gets a rough start (raceline point up to start_err m away,
raceline heading +- start_err rad).
"""
import argparse
import os
import sys
from multiprocessing import get_context

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POLICY = os.path.join(ROOT, 'runs', 'bc_QUAL1201_v6', 'residual', 'policy.npz')
FOV = 4.7
MIRROR_DS = 31.1  # m along the line between the two look-alike straights


def run(job):
    seed, i0, steps, err_xy, err_th, policy, mirror, line = job[:8]
    steer_table = job[8] if len(job) > 8 else None
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    sys.path.insert(0, ROOT)
    import racing.env as E
    from racing.car_driver import CarDriver
    rng = np.random.default_rng(seed)
    env = E.RaceEnv(seed=seed, max_steps=steps, raceline=line, rand={**E.DEFAULT_RAND, 'loc_level': 0.0}, steer_table=steer_table)
    env.reset(start_index=i0)
    L = env.line
    j = (i0 + int(round(rng.uniform(-err_xy, err_xy) / L.ds))) % L.n
    if mirror:  # rough start on the other straight: QUAL1201 is point-symmetric there (s 14-25 <-> s 45-56)
        j = (j + int(round((MIRROR_DS if L.s[j] < L.length / 2 else -MIRROR_DS) / L.ds))) % L.n
    rough = (L.x[j], L.y[j], L.psi[j] + rng.uniform(-err_th, err_th))
    drv = CarDriver(os.path.join(ROOT, 'installation', 'maps', 'QUAL1201'), policy, hits=False, start_pose=rough, raceline_path=line, v_limit=8.0,
                    lidar_x=0.155, tinc=0.0)  # sim: LiDAR 0.155 m ahead of the pose, scans taken at one instant
    drv.set_enabled(True)
    amin, ainc = -FOV / 2, FOV / (len(env.scan) - 1)
    dt = env.args.timestep
    errs, tl, done = [], [], False
    for k in range(steps):
        t = k * dt
        drv.on_core(t, env.speed * drv.erpm_per_mps)
        steer, cmd = drv.on_scan(t, env.scan, amin, ainc)
        drv.on_steer(t, steer)
        v_real = cmd * drv.cmd_erpm_gain / drv.erpm_per_mps
        d = drv.last
        errs.append((np.hypot(d['x'] - env.x, d['y'] - env.y), abs((d['yaw'] - env.yaw + np.pi) % (2 * np.pi) - np.pi), d['quality']))
        tl.append(d['t_total'])
        _, _, done, trunc, info = env.step(env.to_action(steer, v_real))
        if done or trunc:
            break
    e = np.array(errs)
    big = np.where(e[:, 0] > 1.0)[0]
    return dict(seed=seed, s0=float(L.s[i0]), crash=bool(done), laps=info['laps'], steps=k + 1, first_err=float(e[0, 0]),
                t_fix=float((big[-1] + 1) * dt) if len(big) else 0.0, n_reloc=drv.loc.n_reloc,
                err_p50=float(np.median(e[:, 0])), err_p99=float(np.percentile(e[:, 0], 99)), err_max=float(e[:, 0].max()),
                yaw_p99=float(np.percentile(e[:, 1], 99)), q_med=float(np.median(e[:, 2])), t_ms=1e3 * float(np.median(tl)),
                t_ms_p99=1e3 * float(np.percentile(tl, 99)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--eps', type=int, default=24)
    ap.add_argument('--steps', type=int, default=1400)
    ap.add_argument('--start_err', type=float, nargs=2, default=(0.5, 0.3), help='rough start error: along (m), heading (rad)')
    ap.add_argument('--policy', default=POLICY)
    ap.add_argument('--workers', type=int, default=24)
    ap.add_argument('--raceline', default=None, help='raceline csv the policy was trained on (default <map>_raceline.csv)')
    ap.add_argument('--steer_table', default=None, help='sim steering table configs/task/steer_<name>.yaml (v10 policies: v10)')
    ap.add_argument('--mirror', action='store_true', help='give the rough start on the wrong (look-alike) straight')
    a = ap.parse_args()
    sys.path.insert(0, ROOT)
    import racing.env as E
    L = E.RaceEnv(rand=E.NO_RAND, raceline=a.raceline).line
    k = np.abs(L.kappa)
    straight = [i for i in range(0, L.n, 10) if np.all(k[(i + np.arange(-10, 20)) % L.n] < 0.15)]
    jobs = [(1000 + e, straight[e % len(straight)], a.steps, a.start_err[0], a.start_err[1], a.policy, a.mirror, a.raceline, a.steer_table) for e in range(a.eps)]
    with get_context('spawn').Pool(min(a.workers, a.eps)) as pool:
        res = pool.map(run, jobs)
    for r in res:
        print(f"s0 {r['s0']:5.1f}  {'CRASH' if r['crash'] else 'ok   '} steps {r['steps']:4d} laps {[round(x, 2) for x in r['laps']]}  "
              f"loc err first {r['first_err']:.2f} (>1 m until {r['t_fix']:.1f} s, reloc {r['n_reloc']}) p50 {r['err_p50']:.3f} p99 {r['err_p99']:.2f} max {r['err_max']:.2f} m  q {r['q_med']:.2f}  "
              f"compute {r['t_ms']:.1f} ms (p99 {r['t_ms_p99']:.1f})")
    lap2 = [r['laps'][1] for r in res if len(r['laps']) > 1]
    print(f"\ncrash {sum(r['crash'] for r in res)}/{len(res)}, lap 2 mean {np.mean(lap2):.2f} s ({len(lap2)} eps), "
          f"loc err p50 {np.median([r['err_p50'] for r in res]):.3f} m, worst max {max(r['err_max'] for r in res):.2f} m, "
          f"compute {np.median([r['t_ms'] for r in res]):.1f} ms")


if __name__ == '__main__':
    main()
