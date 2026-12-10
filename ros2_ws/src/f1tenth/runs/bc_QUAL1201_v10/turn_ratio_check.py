"""v10 BC turn-ratio distribution: how often and how far the BC (≈ teacher) goes over the real effective
steering limit, and how much turn penalty that costs per lap for several margins.
  .venv/Scripts/python.exe runs/bc_QUAL1201_v10/turn_ratio_check.py
"""
import os, sys, json
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMBA_NUM_THREADS'):
    os.environ[k] = '1'
import numpy as np
import multiprocessing as mp

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
R = 'runs/bc_QUAL1201_v10'
LINE = 'installation/maps/QUAL1201/QUAL1201_raceline_v10.csv'
POOL = 'QUAL1201:0.4,QUAL1201S*:0.4,QUAL1201L*:0.2'
N_EP, WORKERS = 48, 16


def run(k):
    import torch
    torch.set_num_threads(1)
    from racing.env import RaceEnv, RAND_PRESETS
    from racing.residual_ppo import load_bc
    os.chdir(ROOT)
    bc = load_bc(R, 'cpu')
    env = RaceEnv(seed=k, map_name='QUAL1201', raceline=LINE, max_steps=1500, rand=RAND_PRESETS['v4'],
                  map_pool=POOL, steer_table='v10')
    env.reseed(900000 + k)
    o = env.reset()
    ratios, speeds, ds = [], [], []
    done = trunc = False
    while not (done or trunc):
        with torch.no_grad():
            a = bc(torch.as_tensor(o[None], dtype=torch.float32))[0].numpy()
        o, r, done, trunc, info = env.step(a)
        ratios.append(info['turn_ratio']); speeds.append(info['speed']); ds.append(info['ds'])
    return {'crash': bool(done), 'map': env.cur_map, 'ratio': ratios, 'speed': speeds, 'ds': ds}


if __name__ == '__main__':
    with mp.get_context('spawn').Pool(WORKERS) as p:
        eps = p.map(run, range(N_EP))
    r = np.concatenate([e['ratio'] for e in eps]); dsum = sum(sum(e['ds']) for e in eps)
    lines = [f"BC v10, {N_EP} episodes (rand v4, pool), crash {sum(e['crash'] for e in eps)}/{N_EP}, steps {len(r)}"]
    rr = r[r > 0]
    lines.append('turn ratio quantiles (speed>1): ' + ' '.join(f'p{q}={np.percentile(rr, q):.3f}' for q in (50, 80, 90, 95, 98, 99, 99.5)))
    for th in (1.0, 1.05, 1.10, 1.15, 1.20, 1.30):
        lines.append(f'  ratio > {th:.2f}: {np.mean(r > th) * 100:.1f}% of steps')
    lines.append('turn penalty (x10) per 100 m of progress, by margin:')
    for m in (0.05, 0.10, 0.15, 0.20, 0.30):
        pen = 10 * np.clip(r - 1 - m, 0, None).sum()
        lines.append(f'  margin {m:.2f}: {pen / dsum * 100:.2f} (progress 100)')
    # last 1 s before each crash
    pre = [np.max(e['ratio'][-40:]) for e in eps if e['crash']]
    lines.append('max ratio in the last 1 s before crashes: ' + ' '.join(f'{x:.2f}' for x in pre))
    txt = '\n'.join(lines); print(txt)
    open(os.path.join(ROOT, R, 'turn_ratio_check.txt'), 'w').write(txt + '\n')
