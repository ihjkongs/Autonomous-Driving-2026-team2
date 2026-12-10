"""Behavior cloning of the racing-line expert (racing/expert.py), DART noise + DAgger.

  .venv\\Scripts\\python.exe -m racing.bc --map QUAL1201

Round 0 drives the expert with action noise (DART) and labels every state with the clean expert action,
so the data covers the small mistakes the student will make. DAgger rounds then drive a mix of student
and expert (expert weight beta) and label with the expert. The student sees only the noisy pose
estimate + LiDAR (racing/obs.py); the expert sees the true pose.

Output (--out, default runs/bc_<map>): bc.pt (torch), policy.npz (numpy weights for the car), log.json.
"""
import argparse, json, os, sys, time
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from racing.obs import OBS_DIM
if __name__ != '__mp_main__':  # spawned env workers re-import this module: keep torch/CUDA out of them
    import torch
    from racing.nets import BCPolicy, to_numpy
from racing.vec import VecRaceEnv, evaluate, evaluate_fixed, summarize


def collect(venv, steps, act_fn, rng):
    """returns obs, expert labels for `steps` total transitions."""
    O, E = [], []
    obs, exp = venv.reset()
    for _ in range(steps // venv.n):
        O.append(obs); E.append(exp)
        obs, exp, _, _, _, _ = venv.step(act_fn(obs, exp, rng))
    return np.concatenate(O), np.concatenate(E)


def train(pol, O, E, epochs, dev, lr=1e-3, batch=4096, w_steer=2.0):
    Ot = torch.as_tensor(O, device=dev); Et = torch.as_tensor(E, device=dev)
    opt = torch.optim.Adam(pol.parameters(), lr=lr)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs)
    w = torch.tensor([w_steer, 1.0], device=dev)
    n = len(Ot)
    for ep in range(epochs):
        perm = torch.randperm(n, device=dev); tot = 0.0
        for k in range(0, n, batch):
            idx = perm[k:k + batch]
            loss = ((pol(Ot[idx]) - Et[idx]) ** 2 * w).mean()
            opt.zero_grad(); loss.backward(); opt.step(); tot += loss.item() * len(idx)
        sched.step()
    return tot / n


def policy_fn(pol, dev):
    def f(obs):
        with torch.no_grad():
            return pol(torch.as_tensor(obs, device=dev)).cpu().numpy()
    return f


def save(pol, out, log):
    os.makedirs(out, exist_ok=True)
    torch.save({'state_dict': pol.state_dict(), 'obs_dim': OBS_DIM, 'hidden': pol.hidden}, os.path.join(out, 'bc.pt'))
    layers = to_numpy(pol.net)
    npz = {'obs_mean': pol.obs_mean.cpu().numpy(), 'obs_std': pol.obs_std.cpu().numpy(), 'bc_n': len(layers)}
    for i, (W, b) in enumerate(layers):
        npz[f'bc_W{i}'], npz[f'bc_b{i}'] = W, b
    np.savez(os.path.join(out, 'policy.npz'), **npz)
    json.dump(log, open(os.path.join(out, 'log.json'), 'w'), indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--map', default='QUAL1201')
    ap.add_argument('--raceline', default=None)
    ap.add_argument('--envs', type=int, default=24)
    ap.add_argument('--dart_steps', type=int, default=200000)
    ap.add_argument('--dart_sigma', type=float, nargs=2, default=[0.10, 0.10], help='normalized steer, speed')
    ap.add_argument('--dagger_rounds', type=int, default=4)
    ap.add_argument('--dagger_steps', type=int, default=100000)
    ap.add_argument('--epochs', type=int, default=40)
    ap.add_argument('--eval_episodes', type=int, default=48)
    ap.add_argument('--map_pool', default=None, help='maps drawn per episode (racing/env.py parse_pool); also for the rand eval')
    ap.add_argument('--steer_table', default=None, help='configs/task/steer_<name>.yaml, e.g. v10 (default: f1tenth.yaml tables)')
    ap.add_argument('--save_data', action='store_true', help='also save the DAgger data set (dagger_data.npz)')
    ap.add_argument('--out', default=None)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--rand', default='default', help='randomization preset (racing/env.py RAND_PRESETS)')
    ap.add_argument('--expert', default='stanley', choices=['stanley', 'mpc', 'mpcc', 'mppi'], help='teacher: racing/expert.py, mpc_expert.py (mpc, mpcc) or mppi_expert.py')
    ap.add_argument('--expert_kw', default='{}', help='JSON keyword arguments for the teacher, e.g. {"g_scale": 0.85}')
    a = ap.parse_args()
    out = a.out or os.path.join(ROOT, 'runs', f'bc_{a.map}')
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    torch.manual_seed(a.seed); rng = np.random.default_rng(a.seed)
    t0 = time.time()
    from racing.env import RAND_PRESETS
    xkw = dict(expert=a.expert, expert_kw=json.loads(a.expert_kw), steer_table=a.steer_table)
    kw = dict(map_name=a.map, raceline=a.raceline, max_steps=1000, rand=RAND_PRESETS[a.rand], map_pool=a.map_pool, **xkw)
    venv = VecRaceEnv(a.envs, seed=a.seed, **kw)
    sig = np.array(a.dart_sigma, np.float32)
    log = {'args': vars(a), 'rounds': []}

    # round 0: DART
    O, E = collect(venv, a.dart_steps, lambda o, e, r: np.clip(e + sig * r.standard_normal(e.shape), -1, 1), rng)
    pol = BCPolicy(OBS_DIM).to(dev)
    pol.obs_mean.copy_(torch.as_tensor(O.mean(0))); pol.obs_std.copy_(torch.as_tensor(O.std(0) + 1e-3))
    print(f'DART data {len(O)} ({time.time() - t0:.0f}s)', flush=True)

    betas = ([0.5, 0.25, 0.1] + [0.0] * a.dagger_rounds)[:a.dagger_rounds]  # expert share of the driving per round
    for rnd in range(a.dagger_rounds + 1):
        loss = train(pol, O, E, a.epochs, dev)
        print(f'round {rnd}: {len(O)} samples, loss {loss:.5f} ({time.time() - t0:.0f}s)', flush=True)
        log['rounds'].append({'round': rnd, 'samples': len(O), 'loss': loss, 'time': time.time() - t0})
        if rnd == a.dagger_rounds:
            break
        b, f = betas[rnd], policy_fn(pol, dev)
        On, En = collect(venv, a.dagger_steps,
                         lambda o, e, r: np.clip(b * e + (1 - b) * f(o) + 0.3 * sig * r.standard_normal(e.shape), -1, 1), rng)
        O, E = np.concatenate([O, On]), np.concatenate([E, En])
    venv.close()
    if a.save_data:  # the DAgger data set, so more rounds can be added later from it (float16: ~0.25 KB per sample)
        os.makedirs(out, exist_ok=True)
        np.savez(os.path.join(out, 'dagger_data.npz'), O=O.astype(np.float16), E=E.astype(np.float32))
        print(f'saved data {len(O)} samples', flush=True)

    f = policy_fn(pol, dev)
    res = {}
    from racing.env import NO_RAND
    for name, ekw in [('no_rand', dict(rand=NO_RAND, sim_rand=False)), ('rand', dict(rand=RAND_PRESETS[a.rand], map_pool=a.map_pool))]:
        ev = VecRaceEnv(min(a.envs, a.eval_episodes), seed=a.seed + 100, map_name=a.map, raceline=a.raceline, max_steps=1500, **ekw, **xkw)
        n = a.eval_episodes if name == 'rand' else min(a.envs, 8)
        ev_fn = evaluate_fixed if name == 'rand' else evaluate  # rand: the same episodes for student and expert
        res[name] = {'student': summarize(ev_fn(ev, lambda o, e: f(o), n)),
                     'expert': summarize(ev_fn(ev, lambda o, e: e, n))}
        ev.close()
        print(name, json.dumps(res[name]), flush=True)
    log['eval'] = res; log['time'] = time.time() - t0
    save(pol, out, log)
    print(f'saved {out} ({time.time() - t0:.0f}s)')


if __name__ == '__main__':
    main()
