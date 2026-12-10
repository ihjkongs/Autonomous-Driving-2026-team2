"""post-hoc residual gate on the v8 it1300 PPO (no retraining): same 96 seeds as cand_eval_loc.py.
variants: BC, PPO (g=1), gate g(q)=clip((q-lo)/w,0,1) applied before the final clip, constant g, constant g = mean gate.
Run from src/f1tenth with PYTHONPATH=. ; LOC env = localization error level."""
import os, sys
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[k] = '1'
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, '.')
L9B = 'installation/maps/QUAL1201/QUAL1201_raceline_alat9b.csv'
PPO = 'runs/bc_QUAL1201_v8/residual_priv/ckpt/it1300/policy.npz'
LOC = float(os.environ.get('LOC', '1.0'))
SEED0 = int(os.environ.get('SEED0', '40000'))  # 40000: the cand_eval seeds; 41000: fresh check set
def gated(pol, o, mode):
    x = (o[:len(pol.mean)] - pol.mean) / pol.std
    elu = lambda z: np.where(z > 0, z, np.expm1(np.minimum(z, 0)))
    abc = np.tanh(pol._run(pol.bc, x, elu))
    if mode == 'bc': return abc, 0.0
    u = np.clip(pol._run(pol.res, np.concatenate([x, abc]), np.tanh), -1, 1)
    q = float(o[87])
    if mode == 'ppo': g = 1.0
    elif mode.startswith('gate'): lo, w = map(float, mode[4:].split('_')); g = float(np.clip((q - lo) / w, 0, 1))
    else: g = float(mode[5:])  # 'const0.5'
    return np.clip(abc + pol.scale * g * u, -1, 1), g
def run(job):
    mode, seed = job
    import racing.env as E
    from racing.numpy_policy import NumpyPolicy
    env = E.RaceEnv(seed=seed, max_steps=1500, raceline=L9B, rand={**E.RAND_PRESETS['v4'], 'loc_level': LOC})
    pol = NumpyPolicy(PPO); o = env.reset(); d = tr = False; G = []; alat = []; yaw0 = env.yaw
    while not (d or tr):
        a, g = gated(pol, o, mode); G.append(g)
        o, r, d, tr, info = env.step(a)
        alat.append(info['alat'])
    stale = env.loc.kind == 'stale' and env.loc.level > 0
    return dict(mode=mode, seed=seed, crash=bool(d), coll=bool(info['collision']), laps=env.laps, g=float(np.mean(G)), stale=stale,
                alat99=float(np.percentile(alat, 99)), over_turn=env.over_turn_steps / env.t, over_alat=env.over_alat_steps / env.t)
if __name__ == '__main__':
    modes = sys.argv[1].split(',')
    jobs = [(m, SEED0 + i) for m in modes for i in range(96)]
    with get_context('spawn').Pool(24) as p: res = p.map(run, jobs, chunksize=2)
    base = {r['seed']: r for r in res if r['mode'] == modes[0]}
    for m in modes:
        R = [r for r in res if r['mode'] == m]
        l2 = {r['seed']: r['laps'][1] for r in R if len(r['laps']) >= 2}
        bl2 = {s: base[s]['laps'][1] for s in base if len(base[s]['laps']) >= 2}
        com = sorted(set(l2) & set(bl2))
        st = [r for r in R if r['stale']]; ns = [r for r in R if not r['stale']]
        print('LOC %.1f %-14s crash %2d (collision %2d) stale %2d/%d other %d/%d | lap2 n %d mean %.2f | common %d diff vs %s %+.3f | mean g %.2f | alat99 %.1f over_turn %.4f over_alat %.4f' % (
            LOC, m, sum(r['crash'] for r in R), sum(r['coll'] for r in R), sum(r['crash'] for r in st), len(st), sum(r['crash'] for r in ns), len(ns),
            len(l2), np.mean(list(l2.values())), len(com), modes[0], np.mean([l2[s] - bl2[s] for s in com]), np.mean([r['g'] for r in R]),
            np.mean([r['alat99'] for r in R]), np.mean([r['over_turn'] for r in R]), np.mean([r['over_alat'] for r in R])), flush=True)
        by = {r['seed']: r['crash'] for r in R}
        print('        paired vs %s: only this %d, only %s %d, both %d' % (modes[0], sum(by[s] and not base[s]['crash'] for s in base),
              modes[0], sum(base[s]['crash'] and not by[s] for s in base), sum(base[s]['crash'] and by[s] for s in base)), flush=True)
