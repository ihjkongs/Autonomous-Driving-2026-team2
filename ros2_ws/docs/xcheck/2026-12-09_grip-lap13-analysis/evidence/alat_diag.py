import os, sys
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[k] = '1'
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, '.')
import json
KW = json.loads(os.environ.get('KW', '{"wall_margin": 0.30}'))
LINE = 'installation/maps/QUAL1201/QUAL1201_raceline_alat9.csv'
def run(seed):
    import racing.env as E
    env = E.RaceEnv(seed=seed, max_steps=1500, raceline=LINE, rand=E.RAND_PRESETS['v4'], sim_rand=True, random_start=True,
                    expert='mpc', expert_kw=KW)
    env.reset(); d = tr = False; rows = []
    while not (d or tr):
        a = env.expert_action(); _, _, d, tr, _ = env.step(a)
        st = env.env._env.unwrapped.sim.agents[0].state
        rows.append((st[0], st[1], st[3], st[4], st[6], env.t, env.line.s[env.i_true], env.speed, env.speed * env.yaw_rate, abs(st[2]), E.real_kappa_max(env.speed, env.env.real_steer_scale), env.line.v[env.i_true]))
    return env.env.real_steer_scale, env.delay, np.array(rows)
if __name__ == '__main__':
    with get_context('spawn').Pool(12) as p: res = p.map(run, range(30000, 30012))
    print('crash', sum(len(r[2]) < 1400 and r[2][-1, 5] < 1499 for r in res))
    out = []
    for sc, dl, R in res:
        dt = env_dt = 0.025
        vx, vy = R[:, 2] * np.cos(R[:, 3] + R[:, 4]), R[:, 2] * np.sin(R[:, 3] + R[:, 4])  # velocity of the centre of gravity
        ax, ay = np.gradient(vx, dt), np.gradient(vy, dt)
        an = np.abs(vx * ay - vy * ax) / np.maximum(R[:, 2], 0.5)  # acceleration normal to the path (what the tyres carry)
        out.append((sc, dl, R[:, 5:], an))
    for sc, dl, R, an in out:
        mv = R[:, 2] > 1
        print('scale %.3f delay %d  v*r p99 %.1f | true a_lat p99 %.1f max %.1f, >10: %.1f%%' % (sc, dl, np.percentile(np.abs(R[mv, 3]), 99), np.percentile(an[mv], 99), an[mv].max(), 100 * np.mean(an[mv] > 10)))
    an = np.concatenate([o[3] for o in out]); A = np.concatenate([o[2] for o in out]); mv = A[:, 2] > 1
    print('ALL true a_lat p50 %.1f p90 %.1f p99 %.1f max %.1f' % tuple(np.percentile(an[mv], [50, 90, 99, 100])))
    import sys; sys.exit()
    al = np.abs(A[:, 3])
    print('steps', mv.sum(), 'p50 %.1f p90 %.1f p99 %.1f max %.1f' % tuple(np.percentile(al[mv], [50, 90, 99, 100])))
    for th in (9.5, 10, 11, 12): print('  > %.1f: %.2f%% of time' % (th, 100 * np.mean(al[mv] > th)))
    hi = al > 10
    print('speed when >10: p10 %.1f p50 %.1f p90 %.1f' % tuple(np.percentile(A[hi, 2], [10, 50, 90])))
    print('s when >10 (hist 2 m):', np.bincount((A[hi, 1] // 2).astype(int), minlength=27))
    # durations of excursions above 10
    for sc, dl, R in res:
        x = np.abs(R[:, 3]) > 10; runs = np.diff(np.r_[0, x.astype(int), 0]); st = np.where(runs == 1)[0]; en = np.where(runs == -1)[0]
        print('scale %.3f delay %d p99 %.1f  excursions>10: %d, longest %.2f s' % (sc, dl, np.percentile(np.abs(R[:, 3]), 99), len(st), (max(en - st) if len(st) else 0) * 0.025))
