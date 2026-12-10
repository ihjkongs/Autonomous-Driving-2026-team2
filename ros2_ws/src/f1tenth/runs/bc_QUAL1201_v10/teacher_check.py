"""v10 teacher check (v10 line and steering table, configs/task/steer_v10.yaml): the MPC teacher (privileged walls of each episode's map) on 96 fixed episodes, v4 randomization.
Pool = the v9 training pool; also the held-out 12/01 + 12/07 walls map, despeckled (QUAL1201W1207c)."""
import os, sys
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[k] = '1'
import numpy as np
sys.path.insert(0, '.')
from racing.vec import VecRaceEnv, evaluate_fixed, summarize
POOL = 'QUAL1201:0.4,QUAL1201S*:0.4,QUAL1201L*:0.2'
L9B = 'installation/maps/QUAL1201/QUAL1201_raceline_v10.csv'
if __name__ == '__main__':
    from racing.env import RAND_PRESETS, MIRROR, MIRROR_DS
    for name, kw in [('pool', dict(map_pool=POOL)), ('W1207c', dict(map_pool='QUAL1201W1207c:1'))]:
        ev = VecRaceEnv(20, seed=5, map_name='QUAL1201', raceline=L9B, max_steps=1500, rand=RAND_PRESETS['v4'],
                        expert='mpc', expert_kw={'wall_margin': 0.30}, steer_table='v10', **kw)
        eps = evaluate_fixed(ev, lambda o, e: e, 96); ev.close()
        s = summarize(eps)
        g = lambda m: 'orig' if m == 'QUAL1201' else ('S' if 'S' in m[8:] else ('L' if 'L' in m[8:] else m))
        grp = {}
        for e in eps: grp.setdefault(g(e['map']), []).append(e['crash'])
        print(f"{name}: crash {sum(e['crash'] for e in eps)}/96 | " + ' '.join(f'{k} {sum(v)}/{len(v)}' for k, v in sorted(grp.items())) +
              f" | lap2 {s['lap2']:.2f} (n {s['n_lap2']}) speed {s['avg_speed']:.2f} | crashed on {[e['map'] for e in eps if e['crash']]}", flush=True)
