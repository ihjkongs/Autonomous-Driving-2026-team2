"""where do the delay-0 crashes of a policy happen? (no localization error, default preset, extra delay forced to 0)"""
import os
import sys
for _k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_k] = '1'  # one BLAS thread per worker (inherited by spawned workers); without it the PC hung twice
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, '.')


def run(job):
    spec, seed, delay = job
    pol, line = (spec.split("@") + [None])[:2]
    import racing.env as E
    from racing.numpy_policy import NumpyPolicy
    p = NumpyPolicy(pol)
    env = E.RaceEnv(seed=seed, max_steps=1500, raceline=line, rand={**E.DEFAULT_RAND, 'loc_level': 0.0, 'max_delay': delay})
    o = env.reset()
    while env.delay != delay:  # force the extra delay
        o = env.reset()
    hist = []
    for k in range(1500):
        o, _, d, tr, _ = env.step(p(o))
        hist.append((env.line.s[env.i_true], env.speed, env.yaw_rate))
        if d or tr:
            break
    s, v, w = hist[-1]
    return spec, seed, bool(d), float(s), float(v), env.env.real_steer_scale, env.env.real_accel_scale, len(hist)


if __name__ == '__main__':
    pols = sys.argv[1:]
    jobs = [(p, 50_000 + i, dl) for p in pols for dl in (0,) for i in range(48)]
    with get_context('spawn').Pool(12) as pool:
        res = pool.map(run, [j for j in jobs])
    for p in pols:
        for dl in (0,):
            rr = [r for r, j in zip(res, jobs) if r[0] == p and j[2] == dl]
            cr = [r for r in rr if r[2]]
            print(p[-45:], 'delay', dl, 'crash %d/%d' % (len(cr), len(rr)),
                  's', sorted(round(r[3]) for r in cr))
