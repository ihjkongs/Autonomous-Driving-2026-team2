"""default preset, 96 eps, with the sim acceleration limit overridden (real_a_acc); spec = policy[@raceline]"""
import os, sys, json
for _k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_k] = '1'
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, '.')

def run(job):
    spec, seed, acc = job
    pol, line = (spec.split('@') + [None])[:2]
    import racing.env as E
    from racing.numpy_policy import NumpyPolicy
    p = NumpyPolicy(pol)
    env = E.RaceEnv(seed=seed, max_steps=1500, raceline=line, rand=E.DEFAULT_RAND)
    env.env.real_a_acc = acc
    o = env.reset(); d = tr = False
    while not (d or tr):
        o, _, d, tr, _ = env.step(p(o))
    return spec, acc, bool(d), env.laps[1] if len(env.laps) > 1 else None, env.delay

if __name__ == '__main__':
    specs = sys.argv[1:]
    jobs = [(sp, 30000 + i, acc) for sp in specs for acc in (3.5, 5.0) for i in range(96)]
    with get_context('spawn').Pool(24) as pool:
        res = pool.map(run, jobs)
    for sp in specs:
        for acc in (3.5, 5.0):
            rr = [r for r in res if r[0] == sp and r[1] == acc]; l2 = [r[3] for r in rr if r[3]]
            print(sp[-48:].ljust(48), 'acc', acc, 'crash %d/%d' % (sum(r[2] for r in rr), len(rr)), 'lap2 %.2f' % np.mean(l2),
                  'by delay', {k: sum(r[2] for r in rr if r[4] == k) for k in (0, 1, 2)})
