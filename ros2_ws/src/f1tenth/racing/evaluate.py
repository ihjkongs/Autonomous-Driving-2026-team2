"""Compare the expert, BC and BC + residual in the randomized sim.

  .venv\\Scripts\\python.exe -m racing.evaluate runs\\bc_QUAL1201\\policy.npz runs\\bc_QUAL1201\\residual\\policy.npz

Each policy drives the same episodes (same seeds -> same randomization). Per episode: crash, lap times,
peak lateral acceleration (speed x yaw rate, 99th percentile), largest distance from the racing line.
"""
import argparse, json, os, sys
import numpy as np
from multiprocessing import get_context

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def run_episode(job):
    policy, seed, rand, steps, loc, preset = job[:6]
    line = job[6] if len(job) > 6 else None
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    from racing.env import RaceEnv, NO_RAND, RAND_PRESETS
    from racing.numpy_policy import NumpyPolicy
    env = RaceEnv(seed=seed, max_steps=steps, raceline=line, **(dict(rand={**RAND_PRESETS[preset], 'loc_level': loc}) if rand else
                                                  dict(rand=NO_RAND, sim_rand=False, random_start=False)))
    pol = None if policy == 'expert' else NumpyPolicy(policy)
    o = env.reset()
    yaw0, alat, emax, steer, spd, tr, wall = env.yaw, [], 0.0, [], [], [], []
    done = trunc = False
    while not (done or trunc):
        a = env.expert_action() if pol is None else pol(o)
        o, r, done, trunc, info = env.step(a)
        dyaw = (env.yaw - yaw0 + np.pi) % (2 * np.pi) - np.pi; yaw0 = env.yaw
        alat.append(abs(env.speed * dyaw / env.args.timestep)); emax = max(emax, abs(info['lat_err']))
        steer.append(a[0]); spd.append(env.speed); tr.append(info['turn_ratio']); wall.append(float(np.min(env.scan)))
    return {'crash': bool(done), 'laps': env.laps, 'alat99': float(np.percentile(alat, 99)), 'emax': emax,
            'vmax': float(max(spd)), 'turn99': float(np.percentile(tr, 99)), 'over_turn': float(np.mean(np.array(tr) > 1.0)), 'wall_min': float(np.min(wall[:-1] if done else wall)), 'delay': env.delay, 'steer_scale': env.env.real_steer_scale,
            'accel_scale': env.env.real_accel_scale, 'progress': env.progress,
            'loc_bad': sum(env.loc_steps.values()) / max(env.t, 1), 'loc_lost': env.loc_steps['lost'] > 0,
            'loc_kind': env.loc.kind if env.loc.level > 0 else 'off',
            'crash_loc': bool(done) and env.t - env.loc_last_bad <= 40,  # crash within 1 s of a localization fault
            'wrong_start': bool(getattr(env, 'wrong_start', False))}


def summary(eps):
    l2 = [e['laps'][1] for e in eps if len(e['laps']) >= 2]
    return {'n': len(eps), 'crash': round(float(np.mean([e['crash'] for e in eps])), 3),
            'lap2_mean': round(float(np.mean(l2)), 2) if l2 else None, 'lap2_best': round(float(np.min(l2)), 2) if l2 else None,
            'alat99_mean': round(float(np.mean([e['alat99'] for e in eps])), 1),
            'emax_mean': round(float(np.mean([e['emax'] for e in eps])), 2),
            'vmax': round(float(np.mean([e['vmax'] for e in eps])), 2),
            'turn99': round(float(np.mean([e['turn99'] for e in eps])), 2),
            'over_turn': round(float(np.mean([e['over_turn'] for e in eps])), 3),
            'wall_min': round(float(np.mean([e['wall_min'] for e in eps if not e['crash']] or [np.nan])), 3),
            'crash_by_delay': {d: round(float(np.mean([e['crash'] for e in eps if e['delay'] == d])), 2)
                               for d in sorted({e['delay'] for e in eps})},
            'loc_bad': round(float(np.mean([e['loc_bad'] for e in eps])), 3),
            'crash_if_lost': round(float(np.mean([e['crash'] for e in eps if e['loc_lost']] or [np.nan])), 2),
            'crash_during_loc_fault': int(sum(e['crash_loc'] for e in eps)),
            'crash_by_map': {k: round(float(np.mean([e['crash'] for e in eps if e['loc_kind'] == k])), 3)
                             for k in sorted({e['loc_kind'] for e in eps})},
            'crash_wrong_start': (round(float(np.mean([e['crash'] for e in eps if e['wrong_start']])), 2),
                                  int(sum(e['wrong_start'] for e in eps)))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('policies', nargs='+', help="policy.npz files; 'expert' for the teacher")
    ap.add_argument('--episodes', type=int, default=96)
    ap.add_argument('--steps', type=int, default=1500)
    ap.add_argument('--workers', type=int, default=24)
    ap.add_argument('--no_expert', action='store_true')
    ap.add_argument('--loc_level', type=float, default=1.0, help='localization failure model (racing/locnoise.py); 0 = off')
    ap.add_argument('--rand', default='default', help='randomization preset (racing/env.py RAND_PRESETS)')
    ap.add_argument('--seed0', type=int, default=10_000)
    ap.add_argument('--raceline', default=None, help='raceline csv (default <map>_raceline.csv); give a policy the line it was trained on')
    a = ap.parse_args()
    pols = ([] if a.no_expert else ['expert']) + a.policies
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    res = {}
    with get_context('spawn').Pool(a.workers) as pool:
        for p in pols:
            nr = pool.map(run_episode, [(p, 7, False, a.steps, 0.0, a.rand, a.raceline)])
            rd = pool.map(run_episode, [(p, a.seed0 + i, True, a.steps, a.loc_level, a.rand, a.raceline) for i in range(a.episodes)])
            res[p] = {'no_rand': summary(nr), 'rand': summary(rd)}
            print(p, json.dumps(res[p]), flush=True)
    return res


if __name__ == '__main__':
    main()
