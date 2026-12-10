"""Residual PPO on top of the frozen BC policy.

  .venv\\Scripts\\python.exe -m racing.residual_ppo --bc runs\\bc_QUAL1201

Action = clip(a_bc + scale * clip(u, -1, 1), -1, 1), u ~ N(mu(obs, a_bc), std). mu starts at exactly 0,
so training starts at the BC policy. The env randomizes what the BC teacher cannot see (steering limit,
acceleration limits, extra delay, pose error), so the residual learns the corrections for those.
Reward per step: progress along the racing line (m) - crash_penalty on a crash - res_cost * |u|^2
- turn_penalty * (how much tighter than the measured real-car limit the car is turning, see racing/env.py)
- alat_penalty * (how far the true lateral acceleration is over the episode's grip limit).
--priv: asymmetric critic, the value function also gets the simulator's hidden state (RaceEnv.priv: true pose,
the localization error and its mode, upcoming stale-map zones, delay, steering / acceleration scales), so the
advantages are not swamped by episode-to-episode differences the policy cannot see. Only the actor is exported.
--rand v3: the 12/08 randomization (env.RAND_V3: wider starts, wrong start, wrong locks).

Output (--out, default <bc>/residual): residual.pt, policy.npz (BC + residual, numpy), log.json.
"""
import argparse, json, os, sys, time
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from racing.obs import OBS_DIM
from racing.env import PRIV_DIM, RAND_PRESETS
if __name__ != '__mp_main__':  # spawned env workers re-import this module: keep torch/CUDA out of them
    import torch
    from racing.nets import BCPolicy, ResidualActorCritic, to_numpy
from racing.vec import VecRaceEnv, evaluate, evaluate_fixed, summarize


def load_bc(path, dev):
    ck = torch.load(os.path.join(path, 'bc.pt'), map_location=dev)
    pol = BCPolicy(ck['obs_dim'], hidden=tuple(ck['hidden'])).to(dev)
    pol.load_state_dict(ck['state_dict']); pol.eval()
    for p in pol.parameters():
        p.requires_grad_(False)
    return pol


class Agent:
    def __init__(self, bc, ac, scale, dev):
        self.bc, self.ac, self.dev = bc, ac, dev
        self.scale = torch.as_tensor(scale, dtype=torch.float32, device=dev)

    def inputs(self, obs):
        with torch.no_grad():
            o = torch.as_tensor(obs, device=self.dev)
            a_bc = self.bc(o)
            return torch.cat([self.bc.norm(o), a_bc], -1), a_bc

    def critic_in(self, x, priv):
        return x if priv is None else torch.cat([x, torch.as_tensor(priv, device=self.dev)], -1)

    def apply(self, a_bc, u):
        return torch.clamp(a_bc + self.scale * torch.clamp(u, -1, 1), -1, 1)

    def act_det(self, obs):
        with torch.no_grad():
            x, a_bc = self.inputs(obs)
            return self.apply(a_bc, self.ac.actor(x)).cpu().numpy()


def save(agent, out, log, bc_dir):
    os.makedirs(out, exist_ok=True)
    torch.save({'state_dict': agent.ac.state_dict(), 'scale': agent.scale.cpu().numpy(), 'bc': bc_dir}, os.path.join(out, 'residual.pt'))
    npz = dict(np.load(os.path.join(bc_dir, 'policy.npz')))
    layers = to_numpy(agent.ac.actor)
    npz['res_n'] = len(layers); npz['res_scale'] = agent.scale.cpu().numpy()
    for i, (W, b) in enumerate(layers):
        npz[f'res_W{i}'], npz[f'res_b{i}'] = W, b
    np.savez(os.path.join(out, 'policy.npz'), **npz)
    json.dump(log, open(os.path.join(out, 'log.json'), 'w'), indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bc', required=True)
    ap.add_argument('--map', default='QUAL1201')
    ap.add_argument('--raceline', default=None)
    ap.add_argument('--envs', type=int, default=32)
    ap.add_argument('--n_steps', type=int, default=256)
    ap.add_argument('--total_steps', type=int, default=4_000_000)
    ap.add_argument('--scale', type=float, nargs=2, default=[0.3, 0.3])
    ap.add_argument('--init_std', type=float, default=0.3)
    ap.add_argument('--res_cost', type=float, default=0.01)
    ap.add_argument('--crash_penalty', type=float, default=10.0)
    ap.add_argument('--turn_penalty', type=float, default=10.0, help='per step, x (curvature / real-car limit - 1)')
    ap.add_argument('--turn_margin', type=float, default=0.0, help='turn penalty starts at ratio 1 + this')
    ap.add_argument('--alat_margin', type=float, default=0.0, help='lateral-accel penalty starts at ratio 1 + this')
    ap.add_argument('--alat_penalty', type=float, default=10.0,
                    help="per step, x (true |v yaw rate| / the episode's grip limit - 1); 0 = off (v7 and before)")
    ap.add_argument('--gamma', type=float, default=0.995)
    ap.add_argument('--lam', type=float, default=0.95)
    ap.add_argument('--lr', type=float, default=3e-4)
    ap.add_argument('--lr_warmup', type=float, default=None, help='learning rate during the critic warm-up (actor frozen); --lr after it')
    ap.add_argument('--lr_end', type=float, default=None, help='decay the learning rate linearly to this by the last iteration')
    ap.add_argument('--epochs', type=int, default=5)
    ap.add_argument('--minibatch', type=int, default=2048)
    ap.add_argument('--clip', type=float, default=0.2)
    ap.add_argument('--critic_warmup', type=int, default=5, help='iterations that train only the critic')
    ap.add_argument('--eval_every', type=int, default=25)
    ap.add_argument('--eval_episodes', type=int, default=48)
    ap.add_argument('--eval_envs', type=int, default=None,
                    help='worker processes of the evaluation pool (default min(envs, eval_episodes)); keep envs + eval_envs <= 24')
    ap.add_argument('--map_pool', default=None, help="maps drawn per episode, racing/env.py parse_pool, e.g. 'QUAL1201:0.4,QUAL1201S*:0.4,QUAL1201L*:0.2'")
    ap.add_argument('--steer_table', default=None, help='configs/task/steer_<name>.yaml, e.g. v10')
    ap.add_argument('--stop_rule', action='store_true',
                    help='stop when (on the fixed eval set) crashes - BC crashes >= 4 and >= 2x BC, or mean speed < 0.95 BC by iteration 100+')
    ap.add_argument('--out', default=None)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--priv', action='store_true', help='asymmetric critic (privileged simulator state)')
    ap.add_argument('--rand', default='default', choices=sorted(RAND_PRESETS))
    a = ap.parse_args()
    out = a.out or os.path.join(a.bc, 'residual')
    rand = RAND_PRESETS[a.rand]
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    torch.manual_seed(a.seed)
    t0 = time.time()

    bc = load_bc(a.bc, dev)
    ac = ResidualActorCritic(OBS_DIM, init_std=a.init_std, priv_dim=PRIV_DIM if a.priv else 0).to(dev)
    agent = Agent(bc, ac, a.scale, dev)
    opt = torch.optim.Adam(ac.parameters(), lr=a.lr, eps=1e-5)
    venv = VecRaceEnv(a.envs, seed=a.seed, priv=a.priv, map_name=a.map, raceline=a.raceline, max_steps=1000,
                      crash_penalty=a.crash_penalty, turn_penalty=a.turn_penalty, alat_penalty=a.alat_penalty,
                      turn_margin=a.turn_margin, alat_margin=a.alat_margin, rand=rand, map_pool=a.map_pool, steer_table=a.steer_table)
    ev = VecRaceEnv(a.eval_envs or min(a.envs, a.eval_episodes), seed=a.seed + 100, map_name=a.map, raceline=a.raceline,
                    max_steps=1500, rand=rand, map_pool=a.map_pool, steer_table=a.steer_table)
    bc_crash = bc_over = None

    def run_eval():
        # the same episodes every time (evaluate_fixed), so each eval pairs with the BC-only one at iteration 0
        nonlocal bc_crash, bc_over
        eps = evaluate_fixed(ev, lambda o, e: agent.act_det(o), a.eval_episodes)
        s = summarize(eps)
        c = np.array([e['crash'] for e in eps])
        if bc_crash is None:
            bc_crash = c; bc_over = (s['over_turn'], s['over_alat'])
        s['n_crash'] = int(c.sum()); s['only_this'] = int((c & ~bc_crash).sum()); s['only_bc'] = int((~c & bc_crash).sum())
        # over-limit terms count only the increase over the BC policy (the v10 line itself is over the limit ~11% of steps)
        s['score'] = (s['avg_speed'] * (1 - s['crash']) ** 2 * (1 - min(1.0, 10 * max(0.0, s['over_turn'] - bc_over[0])))
                      * (1 - min(1.0, 10 * max(0.0, s['over_alat'] - bc_over[1]))))
        return s

    log = {'args': vars(a), 'iters': [], 'evals': []}
    base = run_eval(); base['iter'] = 0; log['evals'].append(base); best = base['score']
    print('BC only:', json.dumps(base), flush=True)
    save(agent, out, log, a.bc)

    N, T = a.envs, a.n_steps
    PD = PRIV_DIM if a.priv else 0
    r0 = venv.reset(); obs = r0[0]; pv = r0[2] if a.priv else None
    iters = a.total_steps // (N * T)
    for it in range(1, iters + 1):
        if a.lr_warmup is not None and it <= a.critic_warmup:
            for g in opt.param_groups:
                g['lr'] = a.lr_warmup
        elif a.lr_end is not None:
            for g in opt.param_groups:
                g['lr'] = a.lr + (a.lr_end - a.lr) * (it - 1) / max(iters - 1, 1)
        elif a.lr_warmup is not None:
            for g in opt.param_groups:
                g['lr'] = a.lr
        X = torch.zeros(T, N, OBS_DIM + 2, device=dev); U = torch.zeros(T, N, 2, device=dev)
        XC = torch.zeros(T, N, OBS_DIM + 2 + PD, device=dev)
        LP = torch.zeros(T, N, device=dev); V = torch.zeros(T, N, device=dev)
        R = torch.zeros(T, N, device=dev); D = torch.zeros(T, N, device=dev)
        eps_done = []
        for t in range(T):
            x, a_bc = agent.inputs(obs)
            with torch.no_grad():
                dist = ac.dist(x); u = dist.sample(); xc = agent.critic_in(x, pv)
                X[t], XC[t], U[t], LP[t], V[t] = x, xc, u, dist.log_prob(u).sum(-1), ac.value(xc)
            act = agent.apply(a_bc, u).cpu().numpy()
            st = venv.step(act)
            obs, _, rew, done, trunc, eps = st[:6]
            pv = st[6] if a.priv else None
            r = torch.as_tensor(rew, device=dev) - a.res_cost * (torch.clamp(u, -1, 1) ** 2).sum(-1)
            tr = [i for i in range(N) if trunc[i] and not done[i]]
            if tr:  # time limit: bootstrap from the final observation
                xf, _ = agent.inputs(np.stack([eps[i]['final_obs'] for i in tr]))
                xf = agent.critic_in(xf, np.stack([eps[i]['final_priv'] for i in tr]) if a.priv else None)
                with torch.no_grad():
                    r[tr] += a.gamma * ac.value(xf)
            R[t] = r; D[t] = torch.as_tensor(done | trunc, device=dev, dtype=torch.float32)
            eps_done += [e for e in eps if e is not None]
        with torch.no_grad():
            last_v = ac.value(agent.critic_in(agent.inputs(obs)[0], pv))
        A = torch.zeros_like(R); gae = 0
        for t in reversed(range(T)):
            nv = last_v if t == T - 1 else V[t + 1]
            delta = R[t] + a.gamma * nv * (1 - D[t]) - V[t]
            gae = delta + a.gamma * a.lam * (1 - D[t]) * gae
            A[t] = gae
        RET = A + V
        X, XC, U, LP, A, RET = X.reshape(N * T, -1), XC.reshape(N * T, -1), U.reshape(N * T, -1), LP.reshape(-1), A.reshape(-1), RET.reshape(-1)
        A = (A - A.mean()) / (A.std() + 1e-8)
        warm = it <= a.critic_warmup
        stats = []
        for _ in range(a.epochs):
            perm = torch.randperm(N * T, device=dev)
            for k in range(0, N * T, a.minibatch):
                idx = perm[k:k + a.minibatch]
                v_loss = ((ac.value(XC[idx]) - RET[idx]) ** 2).mean()
                if warm:
                    loss, pi_loss, kl = v_loss, torch.zeros(()), torch.zeros(())
                else:
                    d = ac.dist(X[idx]); lp = d.log_prob(U[idx]).sum(-1)
                    ratio = (lp - LP[idx]).exp()
                    pi_loss = -torch.min(ratio * A[idx], torch.clamp(ratio, 1 - a.clip, 1 + a.clip) * A[idx]).mean()
                    loss = pi_loss + 0.5 * v_loss
                    kl = (LP[idx] - lp).mean()
                opt.zero_grad(); loss.backward()
                torch.nn.utils.clip_grad_norm_(ac.parameters(), 0.5)
                if warm:
                    for p in ac.actor.parameters():
                        p.grad = None
                    ac.log_std.grad = None
                opt.step()
                stats.append((pi_loss.item(), v_loss.item(), kl.item()))
        s = summarize(eps_done) if eps_done else {}
        row = {'iter': it, 'steps': it * N * T, 'time': time.time() - t0, 'std': ac.log_std.exp().tolist(),
               'pi': float(np.mean([x[0] for x in stats])), 'v': float(np.mean([x[1] for x in stats])),
               'kl': float(np.mean([x[2] for x in stats])), **{k: s.get(k) for k in ('crash', 'avg_speed', 'n')}}
        log['iters'].append(row)
        if it % 5 == 0:
            print(f"it {it} steps {row['steps']} t {row['time']:.0f}s crash {row['crash']} v {row['avg_speed']} "
                  f"std {np.round(row['std'], 3)} kl {row['kl']:.4f}", flush=True)
        if it % a.eval_every == 0 or it == iters:
            e = run_eval(); e['iter'] = it; log['evals'].append(e)
            print('eval', json.dumps(e), flush=True)
            nb = log['evals'][0]['n_crash']
            if a.stop_rule and ((e['n_crash'] - nb >= 4 and e['n_crash'] >= 2 * max(nb, 1)) or
                                (it >= 100 and e['avg_speed'] < 0.95 * log['evals'][0]['avg_speed'])):
                print(f'STOP RULE at it {it}: crashes {e["n_crash"]} vs BC {nb}, speed {e["avg_speed"]:.2f} vs BC {log["evals"][0]["avg_speed"]:.2f}', flush=True)
                save(agent, os.path.join(out, 'ckpt', f'it{it:04d}'), log, a.bc); break
            save(agent, os.path.join(out, 'ckpt', f'it{it:04d}'), log, a.bc)  # every eval: pick later with racing.evaluate
            if e['score'] > best:
                best = e['score']; save(agent, out, log, a.bc); print('  saved best', flush=True)
            else:
                json.dump(log, open(os.path.join(out, 'log.json'), 'w'), indent=1)
    venv.close(); ev.close()
    print(f'done ({time.time() - t0:.0f}s), best score {best:.3f}')


if __name__ == '__main__':
    main()
