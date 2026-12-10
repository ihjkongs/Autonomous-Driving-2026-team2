"""RaceEnv in worker processes. Each step returns the next observation, the privileged expert's action
for it (the BC / DAgger label), and auto-resets finished episodes.

Must be created under `if __name__ == '__main__':` (Windows spawns the workers)."""
import multiprocessing as mp
import os
import numpy as np


def _worker(conn, kw, seed, priv=False):
    from racing.env import RaceEnv
    env = RaceEnv(seed=seed, **kw)
    while True:
        cmd, data = conn.recv()
        if cmd == 'reset':
            if data is not None:  # fixed evaluation episode
                env.reseed(int(data))
            o = env.reset()
            conn.send((o, env.expert_action()) + ((env.priv(),) if priv else ()))
        elif cmd == 'step':
            o, r, done, trunc, info = env.step(data)
            ep = None
            if done or trunc:
                ep = {'crash': bool(done), 'map': env.cur_map, 'collision': bool(info.get('collision', False)), 'progress': env.progress, 'laps': list(env.laps), 't': env.t,
                      'final_obs': o, 'delay': env.delay,
                      'over_turn': env.over_turn_steps / max(env.t, 1), 'over_alat': env.over_alat_steps / max(env.t, 1)}
                if priv:
                    ep['final_priv'] = env.priv()
                o = env.reset()
            conn.send((o, env.expert_action(), r, done, trunc, ep) + ((env.priv(),) if priv else ()))
        elif cmd == 'close':
            conn.close()
            break


class VecRaceEnv:
    def __init__(self, n, seed=0, priv=False, **kw):
        """priv: reset / step also return the privileged state (RaceEnv.priv) as the last item."""
        # one BLAS/OpenMP thread per worker: with the default (one per core) each worker commits ~1.6 GB of
        # thread buffers and 24 workers exhaust the Windows commit limit
        for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMBA_NUM_THREADS'):
            os.environ.setdefault(k, '1')
        ctx = mp.get_context('spawn')
        self.n, self.priv = n, priv
        self.conns, self.procs = [], []
        for i in range(n):
            a, b = ctx.Pipe()
            p = ctx.Process(target=_worker, args=(b, kw, seed * 1000 + i, priv), daemon=True)
            p.start()
            self.conns.append(a); self.procs.append(p)

    def reset(self):
        for c in self.conns:
            c.send(('reset', None))
        out = [c.recv() for c in self.conns]
        if self.priv:
            return np.stack([x[0] for x in out]), np.stack([x[1] for x in out]), np.stack([x[2] for x in out])
        return np.stack([o for o, _ in out]), np.stack([e for _, e in out])

    def step(self, actions):
        for c, a in zip(self.conns, actions):
            c.send(('step', np.asarray(a, np.float32)))
        out = [c.recv() for c in self.conns]
        if self.priv:
            obs, exp, rew, done, trunc, eps, pv = zip(*out)
            return (np.stack(obs), np.stack(exp), np.array(rew, np.float32), np.array(done), np.array(trunc), list(eps), np.stack(pv))
        obs, exp, rew, done, trunc, eps = zip(*out)
        return (np.stack(obs), np.stack(exp), np.array(rew, np.float32), np.array(done), np.array(trunc), list(eps))

    def close(self):
        for c in self.conns:
            try:
                c.send(('close', None))
            except (BrokenPipeError, EOFError):
                pass
        for p in self.procs:
            p.join(timeout=5)


def evaluate(venv, act_fn, episodes):
    """runs until `episodes` episodes finish; act_fn(obs batch, expert batch) -> actions.
    returns the finished-episode dicts."""
    obs, exp = venv.reset()
    done_eps = []
    while len(done_eps) < episodes:
        obs, exp, _, _, _, eps = venv.step(act_fn(obs, exp))
        done_eps += [e for e in eps if e is not None]
    return done_eps[:episodes]


def evaluate_fixed(venv, act_fn, episodes, seed0=900000):
    """the same `episodes` episodes for every policy: episode k is reset with seed seed0 + k (RaceEnv.reseed), and
    every episode runs to its end (evaluate() keeps the first ones to finish, which favours short crashes).
    Returns the episode dicts in order k."""
    n = venv.n; out = [None] * episodes; cur = [None] * n; nxt = 0
    obs, exp = [None] * n, [None] * n
    def start(i):
        nonlocal nxt
        venv.conns[i].send(('reset', seed0 + nxt)); cur[i] = nxt; nxt += 1
    for i in range(n):
        if nxt < episodes: start(i)
    for i in range(n):
        if cur[i] is not None:
            r = venv.conns[i].recv(); obs[i], exp[i] = r[0], r[1]
    while any(c is not None for c in cur):
        act = [i for i in range(n) if cur[i] is not None]
        a = act_fn(np.stack([obs[i] for i in act]), np.stack([exp[i] for i in act]))
        for j, i in enumerate(act):
            venv.conns[i].send(('step', np.asarray(a[j], np.float32)))
        for i in act:
            r = venv.conns[i].recv(); ep = r[5]
            if ep is not None:
                out[cur[i]] = ep; cur[i] = None
                if nxt < episodes:
                    start(i); r2 = venv.conns[i].recv(); obs[i], exp[i] = r2[0], r2[1]
            else:
                obs[i], exp[i] = r[0], r[1]
    return out


def summarize(eps):
    crash = np.mean([e['crash'] for e in eps])
    lap1 = [e['laps'][0] for e in eps if len(e['laps']) >= 1]
    lap2 = [e['laps'][1] for e in eps if len(e['laps']) >= 2]
    prog = np.mean([e['progress'] / (e['t'] * 0.025) for e in eps])
    return {'crash': float(crash), 'avg_speed': float(prog), 'over_turn': float(np.mean([e['over_turn'] for e in eps])),
            'over_alat': float(np.mean([e.get('over_alat', 0.0) for e in eps])),
            'lap1': float(np.mean(lap1)) if lap1 else None, 'lap2': float(np.mean(lap2)) if lap2 else None,
            'n_lap2': len(lap2), 'n': len(eps)}
