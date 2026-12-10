import os, sys
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[k] = '1'
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, '.')
L9B = 'installation/maps/QUAL1201/QUAL1201_raceline_alat9b.csv'
def run(seed):
    import racing.env as E
    from racing.numpy_policy import NumpyPolicy
    env = E.RaceEnv(seed=seed, max_steps=1200, raceline=L9B, rand=E.RAND_PRESETS['v4'])
    pol = NumpyPolicy('runs/bc_QUAL1201_v8/policy.npz'); o = env.reset(); d = tr = False; X = []
    while not (d or tr):
        o, r, d, tr, info = env.step(pol(o))
        X.append((info['turn_ratio'], info['alat'] / (env.env.real_grip * env.env.real_grip_scale), info['quality'], env.loc.mode))
    return X
if __name__ == '__main__':
    with get_context('spawn').Pool(24) as p: X = [x for r in p.map(run, range(60000, 60048)) for x in r]
    tr = np.array([x[0] for x in X]); al = np.array([x[1] for x in X]); q = np.array([x[2] for x in X]); m = np.array([x[3] for x in X])
    for th in (1.0, 1.03, 1.05, 1.1, 1.2):
        print('ratio > %.2f : turn %.4f  alat %.4f' % (th, np.mean(tr > th), np.mean(al > th)))
    print('turn ratio p99 %.3f max %.3f | alat ratio p99 %.3f max %.3f' % (np.percentile(tr, 99), tr.max(), np.percentile(al, 99), al.max()))
    for mm in ('track', 'glitch', 'stale', 'lost'):
        qq = q[m == mm]
        if len(qq): print('quality %-6s n %6d p5 %.2f p50 %.2f p95 %.2f' % (mm, len(qq), *np.percentile(qq, [5, 50, 95])))
