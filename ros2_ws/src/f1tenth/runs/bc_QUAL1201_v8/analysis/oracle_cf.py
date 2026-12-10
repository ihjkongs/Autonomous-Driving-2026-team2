import os, sys, copy
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[k] = '1'
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, '.')
L9B = 'installation/maps/QUAL1201/QUAL1201_raceline_alat9b.csv'
POLS = {'BC': 'runs/bc_QUAL1201_v8/policy.npz', 'P1300': 'runs/bc_QUAL1201_v8/residual_priv/ckpt/it1300/policy.npz'}
def run(job):
    name, seed = job
    import racing.env as E
    from racing.obs import make_obs
    from racing.numpy_policy import NumpyPolicy
    env = E.RaceEnv(seed=seed, max_steps=1500, raceline=L9B, rand={**E.RAND_PRESETS['v4'], 'loc_level': 1.0})
    pol = NumpyPolicy(POLS[name]); o = env.reset()
    if not (env.loc.kind == 'stale' and env.loc.level > 0): return None
    d = tr = False; out = []
    while not (d or tr):
        if env.loc.mode == 'stale':
            # same scan, history and quality, but the line features from the true pose
            it = env.line.nearest(env.x, env.y, env.i_true)
            ot = make_obs(env.scan, env.x, env.y, env.yaw, env.speed, env.prev_action, env.line, it, env.quality, hist=env.hist)
            ot[:54] = o[:54]  # keep the noisy LiDAR the policy actually saw
            ab, a = pol.parts(o); abt, at = pol.parts(ot)
            out.append((a - at, ab - abt, np.hypot(env.est[0] - env.x, env.est[1] - env.y), env.quality))
        o, r, d, tr, info = env.step(pol(o))
    return name, out
if __name__ == '__main__':
    jobs = [(n, 40000 + i) for n in POLS for i in range(96)]
    with get_context('spawn').Pool(24) as p: res = [r for r in p.map(run, jobs, chunksize=2) if r]
    for n in POLS:
        X = [x for nm, o in res if nm == n for x in o]
        da = np.array([x[0] for x in X]); db = np.array([x[1] for x in X]); pe = np.array([x[2] for x in X])
        for lo, hi in ((0, 0.5), (0.5, 1.5), (1.5, 99)):
            m = (pe >= lo) & (pe < hi)
            print('%-6s pose err %.1f-%.1f m steps %5d | final action change |steer| %.3f |speed| %.3f | BC part |steer| %.3f |speed| %.3f | residual part |steer| %.3f |speed| %.3f' % (
                n, lo, hi, m.sum(), *np.abs(da[m]).mean(0), *np.abs(db[m]).mean(0), *np.abs(da[m] - db[m]).mean(0)))
