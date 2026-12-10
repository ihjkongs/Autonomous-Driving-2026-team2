"""BC vs candidate on a sim map with the sim's own localization model (LOC env, default 0 = near-perfect pose):
separates collisions caused by the walls themselves from those caused by the real localizer. usage: simmap_eval.py <MAP>"""
import os, sys
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[k] = '1'
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, '.')
L9B = 'installation/maps/QUAL1201/QUAL1201_raceline_alat9b.csv'
POLS = {'BC': 'runs/bc_QUAL1201_v8/policy.npz', 'cand': 'runs/bc_QUAL1201_v8/cand_it1300_g05/policy.npz'}
LOC = float(os.environ.get('LOC', '0.0'))
def run(job):
    name, mp, seed = job
    import racing.env as E
    E.MIRROR[mp] = E.MIRROR['QUAL1201']; E.MIRROR_DS[mp] = E.MIRROR_DS['QUAL1201']
    from racing.numpy_policy import NumpyPolicy
    env = E.RaceEnv(map_name=mp, seed=seed, max_steps=1500, raceline=L9B, rand={**E.RAND_PRESETS['v4'], 'loc_level': LOC})
    pol = NumpyPolicy(POLS[name]); o = env.reset(); d = tr = False
    while not (d or tr): o, r, d, tr, info = env.step(pol(o))
    return name, bool(d), bool(info['collision']), env.laps, float(env.line.s[env.i_true])
if __name__ == '__main__':
    mp = sys.argv[1]
    with get_context('spawn').Pool(24) as p: res = p.map(run, [(n, mp, 42000 + i) for n in POLS for i in range(96)], chunksize=2)
    for n in POLS:
        R = [r for r in res if r[0] == n]; l2 = [r[3][1] for r in R if len(r[3]) >= 2]
        h = np.histogram([r[4] for r in R if r[1]], bins=np.arange(0, 60, 4))[0]
        print('LOC %.0f %s %-4s end %2d/96 (contact %2d) lap2 n %d mean %.2f | crash s histogram (4 m bins from 0): %s' % (LOC, mp, n, sum(r[1] for r in R), sum(r[2] for r in R), len(l2), np.mean(l2), list(h)))
