"""BC vs candidate on slightly deformed QUAL1201 walls (tools/mapping/deform_walls.py). Same seeds per level;
the variant is seed % 4. LOC env: localization-error level of the sim's model (0 or 1)."""
import os, sys
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[k] = '1'
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, '.')
L9B = 'installation/maps/QUAL1201/QUAL1201_raceline_alat9b.csv'
POLS = {'BC': 'runs/bc_QUAL1201_v8/policy.npz', 'cand': 'runs/bc_QUAL1201_v8/cand_it1300_g05/policy.npz'}
LOC = float(os.environ.get('LOC', '0.0'))
def run(job):
    name, lvl, seed = job
    import racing.env as E
    mp = 'QUAL1201D0v0' if lvl == 0 else f'QUAL1201D{lvl}v{seed % 4}'
    E.MIRROR[mp] = E.MIRROR['QUAL1201']; E.MIRROR_DS[mp] = E.MIRROR_DS['QUAL1201']
    from racing.numpy_policy import NumpyPolicy
    env = E.RaceEnv(map_name=mp, seed=seed, max_steps=1500, raceline=L9B, rand={**E.RAND_PRESETS['v4'], 'loc_level': LOC})
    pol = NumpyPolicy(POLS[name]); o = env.reset(); d = tr = False; wall = []
    while not (d or tr):
        o, r, d, tr, info = env.step(pol(o)); wall.append(float(np.min(env.scan)))
    return dict(name=name, lvl=lvl, seed=seed, crash=bool(d), coll=bool(info['collision']), laps=env.laps,
                wall_p1=float(np.percentile(wall[:-1] if d else wall, 1)))
if __name__ == '__main__':
    lvls = [int(x) for x in sys.argv[1].split(',')]
    jobs = [(n, l, 42000 + i) for l in lvls for n in POLS for i in range(96)]
    with get_context('spawn').Pool(24) as p: res = p.map(run, jobs, chunksize=2)
    for l in lvls:
        B = {r['seed']: r for r in res if r['name'] == 'BC' and r['lvl'] == l}
        for n in POLS:
            R = {r['seed']: r for r in res if r['name'] == n and r['lvl'] == l}
            l2 = {s: r['laps'][1] for s, r in R.items() if len(r['laps']) >= 2}
            b2 = {s: r['laps'][1] for s, r in B.items() if len(r['laps']) >= 2}
            com = sorted(set(l2) & set(b2))
            print('LOC %.0f walls +-%2d cm %-5s end %2d (contact %2d) | lap2 n %d mean %.2f | common %d diff vs BC %+.3f | wall dist p1 %.3f m | only this %d only BC %d' % (
                LOC, l, n, sum(r['crash'] for r in R.values()), sum(r['coll'] for r in R.values()), len(l2), np.mean(list(l2.values())), len(com),
                np.mean([l2[s] - b2[s] for s in com]), np.mean([r['wall_p1'] for r in R.values()]),
                sum(R[s]['crash'] and not B[s]['crash'] for s in B), sum(B[s]['crash'] and not R[s]['crash'] for s in B)), flush=True)
