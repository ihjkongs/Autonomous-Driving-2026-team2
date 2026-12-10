import os, sys
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[k] = '1'
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, '.')
from racing.evaluate import run_episode
L9B = 'installation/maps/QUAL1201/QUAL1201_raceline_alat9b.csv'
C = 'runs/bc_QUAL1201_v8/residual_priv/ckpt/'
POLS = [('v6 final', 'runs/bc_QUAL1201_v6/residual_priv/policy.npz', None),
        ('v7 it1300', 'runs/bc_QUAL1201_v7/residual_priv/ckpt/it1300/policy.npz', L9B), ('v8 BC', 'runs/bc_QUAL1201_v8/policy.npz', L9B)] +        [('v8 it%d' % i, C + 'it%04d/policy.npz' % i, L9B) for i in (1100, 1300, 1464)]
LOC = float(os.environ.get('LOC', '1.0'))  # localization-error level (v4 preset: 1.0; 0 = off)
N = 96
if __name__ == '__main__':
    jobs = [(p, 40000 + i, True, 1500, LOC, 'v4', l) for _, p, l in POLS for i in range(N)]
    with get_context('spawn').Pool(24) as pool: res = pool.map(run_episode, jobs, chunksize=4)
    for k, (name, _, _) in enumerate(POLS):
        r = res[k * N:(k + 1) * N]
        l2 = [e['laps'][1] for e in r if len(e['laps']) >= 2]
        bd = {d: '%d/%d' % (sum(e['crash'] for e in r if e['delay'] == d), sum(e['delay'] == d for e in r)) for d in (0, 1, 2)}
        print('%-10s crash %2d/%d  by delay %s  lap2 mean %.2f best %.2f (n %d)  alat99 mean %.1f max %.1f' % (
            name, sum(e['crash'] for e in r), N, bd, np.mean(l2), np.min(l2), len(l2), np.mean([e['alat99'] for e in r]), max(e['alat99'] for e in r)), flush=True)
