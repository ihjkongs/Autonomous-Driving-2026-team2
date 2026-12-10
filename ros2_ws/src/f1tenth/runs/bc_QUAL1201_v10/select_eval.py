"""v10 checkpoint selection: every policy drives the same 96 episodes (seed 50000 + i, not the PPO eval seeds 900000+)
on 4 wall sets x localization error on/off, all in the v10 sim (steer_table v10 = measured real steering).
  .venv/Scripts/python.exe runs/bc_QUAL1201_v10/select_eval.py            -> select_eval.txt, select_eval.json
SEED0=60000 for the fresh-seed confirmation run (-> select_eval_s60000.*). POLS=name1,name2 to run a subset.
Old policies (v9 BC, v8 cand) get their own line; they were trained with the old steering table."""
import os, sys, json
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMBA_NUM_THREADS'):
    os.environ[k] = '1'
import numpy as np
from multiprocessing import get_context

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
R = 'runs/bc_QUAL1201_v10'
L10 = 'installation/maps/QUAL1201/QUAL1201_raceline_v10.csv'
L9B = 'installation/maps/QUAL1201/QUAL1201_raceline_alat9b.csv'
CK = R + '/residual_priv_b/ckpt/it%04d/policy.npz'
POLS = [('v8 cand', 'runs/bc_QUAL1201_v8/cand_it1300_g05/policy.npz', L9B),
        ('v9 BC', 'runs/bc_QUAL1201_v9/policy.npz', L9B),
        ('v10 BC', R + '/policy.npz', L10)] + [('v10b %d' % i, CK % i, L10) for i in (1550, 1750, 1800, 1900, 1950, 2200, 2343)]
MAPS = [('orig', 'QUAL1201:1'), ('S', 'QUAL1201S*:1'), ('L', 'QUAL1201L*:1'), ('W1207c', 'QUAL1201W1207c:1')]
LOCS = [1.0, 0.0]
N = 96
SEED0 = int(os.environ.get('SEED0', '50000'))


def run(job):
    pol_path, line, pool, loc, seed = job
    from racing.env import RaceEnv, RAND_PRESETS
    from racing.numpy_policy import NumpyPolicy
    os.chdir(ROOT)
    env = RaceEnv(seed=seed, max_steps=1500, raceline=line, rand={**RAND_PRESETS['v4'], 'loc_level': loc},
                  map_pool=pool, steer_table='v10')
    pol = NumpyPolicy(pol_path)
    o = env.reset(); done = trunc = False; tr = []; alat = []
    while not (done or trunc):
        o, r, done, trunc, info = env.step(pol(o))
        tr.append(info['turn_ratio']); alat.append(info['alat'])
    return {'crash': bool(done), 'laps': list(env.laps), 'map': env.cur_map, 'over_turn': float(np.mean(np.array(tr) > 1.0)),
            'turn99': float(np.percentile(tr, 99)), 'alat99': float(np.percentile(alat, 99)), 'progress': env.progress, 't': env.t}


if __name__ == '__main__':
    sel = os.environ.get('POLS')
    pols = [p for p in POLS if not sel or p[0] in sel.split(',')]
    jobs = [(p, l, pool, loc, SEED0 + i) for _, p, l in pols for _, pool in MAPS for loc in LOCS for i in range(N)]
    with get_context('spawn').Pool(22) as pool:
        res = pool.map(run, jobs, chunksize=4)
    out, lines, k = {}, [], 0
    for name, _, _ in pols:
        out[name] = {}
        for mname, _ in MAPS:
            for loc in LOCS:
                out[name][f'{mname}/loc{loc:g}'] = res[k:k + N]; k += N
    tag = '' if SEED0 == 50000 else f'_s{SEED0}'
    json.dump(out, open(os.path.join(ROOT, R, f'select_eval{tag}.json'), 'w'))
    conds = list(out[pols[0][0]])
    lines.append(f'seeds {SEED0}+, {N} episodes per condition, v4 randomization, sim steer table v10')
    lines.append('%-11s' % 'policy' + ''.join('%15s' % c for c in conds) + '%9s %7s %7s %6s %6s' % ('crash', 'lap2', 'n_lap2', 'ovT', 'alat99'))
    for name in out:
        cells, allr = [], []
        for c in conds:
            r = out[name][c]; allr += r
            l2 = [e['laps'][1] for e in r if len(e['laps']) >= 2]
            cells.append('%3d %6.2f' % (sum(e['crash'] for e in r), np.mean(l2) if l2 else np.nan))
        l2 = [e['laps'][1] for e in allr if len(e['laps']) >= 2]
        lines.append('%-11s' % name + ''.join('%15s' % x for x in cells) + '%5d/%d %7.2f %7d %6.3f %6.1f' % (
            sum(e['crash'] for e in allr), len(allr), np.mean(l2), len(l2), np.mean([e['over_turn'] for e in allr]),
            np.mean([e['alat99'] for e in allr])))
    lines.append('cells: crashes / 96 and mean lap2 (s) of the episodes that finished lap 2')
    txt = '\n'.join(lines); print(txt)
    open(os.path.join(ROOT, R, f'select_eval{tag}.txt'), 'w').write(txt + '\n')
