import os, sys, pickle
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[k] = '1'
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, '.')
L9B = 'installation/maps/QUAL1201/QUAL1201_raceline_alat9b.csv'
POLS = {'BC': 'runs/bc_QUAL1201_v8/policy.npz', 'P1300': 'runs/bc_QUAL1201_v8/residual_priv/ckpt/it1300/policy.npz',
        'P1464': 'runs/bc_QUAL1201_v8/residual_priv/ckpt/it1464/policy.npz'}
def run(job):
    name, seed = job
    import racing.env as E
    from racing.numpy_policy import NumpyPolicy
    env = E.RaceEnv(seed=seed, max_steps=1500, raceline=L9B, rand={**E.RAND_PRESETS['v4'], 'loc_level': 1.0})
    pol = NumpyPolicy(POLS[name]); o = env.reset(); d = tr = False; T = []
    while not (d or tr):
        abc, a = pol.parts(o)
        ex, ey, eyaw = env.est
        perr = float(np.hypot(ex - env.x, ey - env.y))
        o, r, d, tr, info = env.step(a)
        T.append(dict(t=env.t, s=float(env.line.s[env.i_true]), v=env.speed, vline=float(env.line.v[env.i_true]), mode=env.loc.mode, q=env.quality,
                      perr=perr, e=info['lat_err'], res=a - abc, abc=abc, a=a, wobs=float(o[114] * 4), w=env.yaw_rate, wall=float(np.min(env.scan))))
    return dict(name=name, seed=seed, crash=bool(d), laps=env.laps, delay=env.delay, wrong_start=env.wrong_start, kind=env.loc.kind,
                level=env.loc.level, T=T)
if __name__ == '__main__':
    jobs = [(n, 40000 + i) for n in POLS for i in range(96)]
    with get_context('spawn').Pool(24) as p: res = p.map(run, jobs, chunksize=2)
    pickle.dump(res, open(sys.argv[1], 'wb'))
    print('saved', len(res))
