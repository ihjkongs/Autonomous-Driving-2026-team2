import os, sys
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[k] = '1'
import numpy as np
from collections import deque
from multiprocessing import get_context
sys.path.insert(0, '.')
def run(extra):
    import racing.env as E
    env = E.RaceEnv(seed=1, rand=E.NO_RAND, sim_rand=False, random_start=False, expert='mpc', expert_kw={'wall_margin': 0.30},
                    raceline='installation/maps/QUAL1201/QUAL1201_raceline_alat85.csv', max_steps=700)
    env.reset(); env.delay = extra; env.queue = deque([np.zeros(2, np.float32)] * extra); env.expert.delay = env.expert.base_delay + 0.025 * extra
    d = tr = False; rows = []
    while not (d or tr):
        t_cmd = env.t * 0.025; a = env.expert_action(); _, _, d, tr, _ = env.step(a)
        # command stamped at its issue time (= the observation it was computed from, like the real scan header);
        # yaw rate stamped at the end of the step
        rows.append((t_cmd, a[0] * env.max_steer, env.yaw_rate, env.speed, env.t * 0.025))
    R = np.array(rows); tc, S, W, V, ty = R.T
    tg = np.arange(ty[0], tc[-1], 0.005); S, W, V = np.interp(tg, tc, S, left=0), np.interp(tg, ty, W), np.interp(tg, ty, V)
    if os.environ.get('SMOOTH'):  # same as calib_from_slam.py: 7-sample centred moving average at the 26 ms scan rate
        n = int(round(7 * 0.026 / 0.005)); W = np.convolve(np.pad(W, n // 2, mode='edge'), np.ones(n) / n, 'valid')[:len(W)]
    m = V > 1.5; c = []
    for lag in range(60):
        Ss = np.r_[np.full(lag, np.nan), S[:len(S) - lag]] if lag else S
        ok = m & np.isfinite(Ss); c.append(np.corrcoef(Ss[ok], W[ok])[0, 1])
    c = np.array(c)
    return extra, int(np.nanargmax(c)) * 5, float(np.nanmax(c)), bool(d)
if __name__ == '__main__':
    with get_context('spawn').Pool(3) as p:
        for extra, lag, cc, crash in p.map(run, [0, 1, 2]):
            print('sim total delay %d ms -> best lag %d ms (corr %.3f) crash %s' % (50 + 25 * extra, lag, cc, crash))
