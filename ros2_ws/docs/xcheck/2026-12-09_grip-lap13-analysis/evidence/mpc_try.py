"""closed-loop test of the MPC teacher: python mpc_try.py <raceline|default> <preset> <eps> [key=val ...]"""
import os, sys, time
for _k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_k] = '1'
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, '.')

def run(job):
    line, preset, seed, kind, kw = job
    kw = kw if kind != 'stanley' else None
    import racing.env as E
    rand = E.NO_RAND if preset == 'none' else E.RAND_PRESETS[preset]
    env = E.RaceEnv(seed=seed, max_steps=1500, raceline=line, rand=rand, sim_rand=preset != 'none',
                    random_start=preset != 'none', expert=kind, expert_kw=kw)
    env.reset(); d = tr = False; ts = []; al = []
    while not (d or tr):
        t0 = time.perf_counter(); a = env.expert_action(); ts.append(time.perf_counter() - t0)
        _, _, d, tr, info = env.step(a); al.append(abs(env.speed * env.yaw_rate))
    return dict(crash=bool(d), laps=env.laps, s=float(env.line.s[env.i_true]), delay=env.delay, sc=env.env.real_steer_scale,
                t=float(np.median(ts)), t99=float(np.percentile(ts, 99)), fail=getattr(env.expert, 'n_fail', 0), alat=float(np.percentile(al, 99)), cause=('contact' if info['collision'] else 'off-line') if d else ('2 laps' if len(env.laps) > 1 else 'timeout'), steps=env.t)

if __name__ == '__main__':
    line = None if sys.argv[1] == 'default' else sys.argv[1]
    preset, eps = sys.argv[2], int(sys.argv[3])
    def _v(v):
        if v in ('True', 'False'): return v == 'True'
        try: return float(v)
        except ValueError: return v
    kw = {k: _v(v) for k, v in (o.split('=') for o in sys.argv[4:]) if k != 'kind'}
    kind = dict(o.split('=') for o in sys.argv[4:]).get('kind', 'mpc')
    jobs = [(line, preset, 30000 + i, kind, kw) for i in range(eps)]
    with get_context('spawn').Pool(min(24, eps)) as pool:
        res = pool.map(run, jobs)
    l2 = [r['laps'][1] for r in res if len(r['laps']) > 1]
    print(kind, 'alat p99 %.1f' % np.median([r['alat'] for r in res]), sys.argv[1][-30:], preset, kw, 'crash %d/%d' % (sum(r['crash'] for r in res), len(res)),
          'lap2 %.2f' % (np.mean(l2) if l2 else np.nan), 'by delay', {k: sum(r['crash'] for r in res if r['delay'] == k) for k in (0, 1, 2)},
          'by steer scale', {b: '%d/%d' % (sum(r['crash'] for r in res if b <= r['sc'] < b + 0.05), sum(1 for r in res if b <= r['sc'] < b + 0.05)) for b in (0.9, 0.95, 1.0, 1.05)}, 'crash s', sorted(round(r['s']) for r in res if r['crash']), 'causes', {c: sum(r['cause'] == c for r in res) for c in ('contact', 'off-line', '2 laps', 'timeout')}, 'per delay n', {k: sum(1 for r in res if r['delay'] == k) for k in (0, 1, 2)}, 'per delay end', {k: dict((c, sum(1 for r in res if r['delay'] == k and r['cause'] == c)) for c in ('contact', 'off-line')) for k in (0, 1, 2)}, 't %.1f ms p99 %.1f fails %d' % (1e3 * np.median([r['t'] for r in res]), 1e3 * max(r['t99'] for r in res), sum(r['fail'] for r in res)))
