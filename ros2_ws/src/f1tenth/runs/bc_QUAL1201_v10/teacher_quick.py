"""v10 teacher sanity check in one process (v9 is using the worker budget): MPC teacher on the v10 line with the v10
steering table, original walls. no_rand from s 0, then v4 randomization episodes."""
import os, sys, time
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[k] = '1'
import numpy as np
sys.path.insert(0, '.')
import racing.env as E
LINE = 'installation/maps/QUAL1201/QUAL1201_raceline_v10.csv'
n_rand = int(sys.argv[1]) if len(sys.argv) > 1 else 3
for name, rand, sim_rand, seeds in [('no_rand', E.NO_RAND, False, [0]), ('v4', E.RAND_PRESETS['v4'], True, list(range(n_rand)))]:
    for sd in seeds:
        env = E.RaceEnv(seed=1000 + sd, raceline=LINE, rand=rand, sim_rand=sim_rand, expert='mpc', expert_kw={'wall_margin': 0.30},
                        steer_table='v10', max_steps=1500, random_start=(name != 'no_rand'))
        env.reset(); t0 = time.time(); wall = []; d = tr = False
        while not (d or tr):
            _, _, d, tr, info = env.step(env.expert_action()); wall.append(float(np.min(env.scan)))
        print(f'{name} seed {sd}: crash {bool(d)} at s {env.line.s[env.i_true]:.1f} | laps {np.round(env.laps, 2).tolist()} | delay {env.delay} '
              f'steer x{env.env.real_steer_scale:.2f} | wall p1 {np.percentile(wall, 1):.2f} m | mpc fails {env.expert.n_fail} | {time.time() - t0:.0f} s', flush=True)
