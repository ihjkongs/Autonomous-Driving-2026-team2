"""fixed weights on maps not used for training or selection (with that map's own raceline): BC vs candidate."""
import os, sys
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[k] = '1'
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, '.')
POLS = {'BC': 'runs/bc_QUAL1201_v8/policy.npz', 'cand g0.5': 'runs/bc_QUAL1201_v8/cand_it1300_g05/policy.npz',
        'PPO g1': 'runs/bc_QUAL1201_v8/residual_priv/ckpt/it1300/policy.npz'}
def run(job):
    name, mp, seed = job
    import racing.env as E
    from racing.numpy_policy import NumpyPolicy
    env = E.RaceEnv(map_name=mp, seed=seed, max_steps=2000, rand={**E.RAND_PRESETS['v4'], 'loc_level': 0.0})
    pol = NumpyPolicy(POLS[name]); o = env.reset(); d = tr = False
    while not (d or tr): o, r, d, tr, info = env.step(pol(o))
    return name, mp, bool(d), bool(info['collision']), env.progress, env.t
if __name__ == '__main__':
    maps = sys.argv[1].split(',')
    jobs = [(n, m, 50000 + i) for m in maps for n in POLS for i in range(24)]
    with get_context('spawn').Pool(24) as p: res = p.map(run, jobs, chunksize=1)
    for m in maps:
        for n in POLS:
            R = [r for r in res if r[0] == n and r[1] == m]
            print('%-12s %-10s end %2d/24 (contact %2d)  mean progress %.0f m in %.0f s  speed %.2f m/s' % (
                m, n, sum(r[2] for r in R), sum(r[3] for r in R), np.mean([r[4] for r in R]), np.mean([r[5] for r in R]) * 0.025,
                np.mean([r[4] / (r[5] * 0.025) for r in R])), flush=True)
