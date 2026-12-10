import os, sys
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[k] = '1'
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, '.')
from racing.evaluate import run_episode
if __name__ == '__main__':
    pol, line = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)
    jobs = [(pol, 40000 + i, True, 1500, 0.0, 'v4', line) for i in range(48)]
    with get_context('spawn').Pool(24) as p: res = p.map(run_episode, jobs)
    for d in (0, 1, 2):
        r = [e for e in res if e['delay'] == d]
        print(pol.split('/')[1], 'delay', d, 'n', len(r), 'crash', sum(e['crash'] for e in r), 'alat99 mean %.1f max %.1f' % (np.mean([e['alat99'] for e in r]), max(e['alat99'] for e in r)))
