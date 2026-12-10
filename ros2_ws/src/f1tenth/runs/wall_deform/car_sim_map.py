"""car_sim_test (racing/car_sim_test.py) on another sim map: the sim's walls come from SIM_MAP (e.g. 12/01 + the
12/07 wall changes), the car's localizer keeps the 12/01 map, as on race day. usage: car_sim_map.py <SIM_MAP> <policy> [eps] [raceline csv] [steer table, e.g. v10]"""
import os, sys
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[k] = '1'
import numpy as np
from multiprocessing import get_context
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, ROOT)
L9B = os.path.join(ROOT, 'installation/maps/QUAL1201/QUAL1201_raceline_alat9b.csv')
FOV = 4.7
def run(job):
    seed, i0, sim_map, policy = job[:4]
    line, st = (job[4], job[5]) if len(job) > 4 else (L9B, None)
    import racing.env as E
    from racing.car_driver import CarDriver
    E.MIRROR[sim_map] = E.MIRROR['QUAL1201']; E.MIRROR_DS[sim_map] = E.MIRROR_DS['QUAL1201']
    rng = np.random.default_rng(seed)
    env = E.RaceEnv(map_name=sim_map, seed=seed, max_steps=1400, raceline=line, rand={**E.DEFAULT_RAND, 'loc_level': 0.0}, steer_table=st)
    env.reset(start_index=i0); L = env.line
    j = (i0 + int(round(rng.uniform(-0.5, 0.5) / L.ds))) % L.n
    drv = CarDriver(os.path.join(ROOT, 'installation', 'maps', 'QUAL1201'), policy, hits=False, start_pose=(L.x[j], L.y[j], L.psi[j] + rng.uniform(-0.3, 0.3)),
                    raceline_path=line, v_limit=8.0, lidar_x=0.155, tinc=0.0)
    drv.set_enabled(True)
    amin, ainc = -FOV / 2, FOV / (len(env.scan) - 1); dt = env.args.timestep; err = []; done = False
    for k in range(1400):
        t = k * dt
        drv.on_core(t, env.speed * drv.erpm_per_mps)
        steer, cmd = drv.on_scan(t, env.scan, amin, ainc); drv.on_steer(t, steer)
        d = drv.last; err.append((np.hypot(d['x'] - env.x, d['y'] - env.y), d['quality']))
        _, _, done, trunc, info = env.step(env.to_action(steer, cmd * drv.cmd_erpm_gain / drv.erpm_per_mps))
        if done or trunc: break
    e = np.array(err)
    return dict(seed=seed, s0=float(L.s[i0]), crash=bool(done), coll=bool(info['collision']), laps=info['laps'],
                err_p50=float(np.median(e[:, 0])), err_p99=float(np.percentile(e[:, 0], 99)), err_max=float(e[:, 0].max()),
                t_err03=float(np.mean(e[:, 0] > 0.3)), q_med=float(np.median(e[:, 1])))
if __name__ == '__main__':
    sim_map, policy = sys.argv[1], sys.argv[2]; n = int(sys.argv[3]) if len(sys.argv) > 3 else 24
    line = os.path.join(ROOT, sys.argv[4]) if len(sys.argv) > 4 else L9B; st = sys.argv[5] if len(sys.argv) > 5 else None
    import racing.env as E
    from racing.obs import Raceline
    L = Raceline(line)
    starts = [int(np.argmin(np.abs(L.s - s))) for s in np.linspace(0, L.length, n, endpoint=False)]
    with get_context('spawn').Pool(min(24, n)) as p: R = p.map(run, [(70000 + i, starts[i], sim_map, policy, line, st) for i in range(n)])
    l2 = [r['laps'][1] for r in R if len(r['laps']) >= 2]
    print(f'{sim_map} {os.path.relpath(policy, ROOT)}: end {sum(r["crash"] for r in R)}/{n} (contact {sum(r["coll"] for r in R)}) lap2 n {len(l2)} mean {np.mean(l2) if l2 else float("nan"):.2f} | '
          f'loc err p50 {np.median([r["err_p50"] for r in R]):.3f} p99 mean {np.mean([r["err_p99"] for r in R]):.2f} worst {max(r["err_max"] for r in R):.2f} m, time > 0.3 m {100 * np.mean([r["t_err03"] for r in R]):.1f}% q med {np.median([r["q_med"] for r in R]):.2f}')
    print('   crashed at s0:', [round(r['s0']) for r in R if r['crash']])
