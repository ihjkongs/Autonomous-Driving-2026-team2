"""Why v10b it2343 crashes more than v10 BC on QUAL1201W1207c with the real localizer (car_sim_map.py setup:
sim walls = 12/01 + 12/07 changes, the car's localizer keeps the 12/01 map, v10 line, sim steer table v10).
Same 48 episodes as car_sim_map.py (seed 70000 + i, starts evenly spaced). Records every step, then:
  - per crash: where (s along the line), speed, localization error at the crash and its max in the last 1 s
  - where the localization error is large (s bins), and each policy's speed there
  .venv/Scripts/python.exe runs/bc_QUAL1201_v10/w1207_crash.py            -> w1207_crash.txt, w1207_crash.npz
"""
import os, sys, json
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMBA_NUM_THREADS'):
    os.environ[k] = '1'
import numpy as np
from multiprocessing import get_context

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
R = os.path.join(ROOT, 'runs', 'bc_QUAL1201_v10')
LINE = os.path.join(ROOT, 'installation/maps/QUAL1201/QUAL1201_raceline_v10.csv')
P2343 = os.path.join(R, 'residual_priv_b/ckpt/it2343/policy.npz')
# name -> (policy, res_q_off: residual off while the localization quality is below it, + 1 s; None = always on)
ALL = {'BC': (os.path.join(R, 'policy.npz'), None), 'it2343': (P2343, None), 'q0.3': (P2343, 0.3), 'q0.5': (P2343, 0.5),
       # map selection: + a localizer on the 12/01 SLAM hits (None = <NAME>_hits.npz), output follows the higher quality
       'q0.5sel': (P2343, 0.5, [None]), 'BCsel': (os.path.join(R, 'policy.npz'), None, [None]),
       'q0.5selF': (P2343, 0.5, [None], dict(sel_tau=0.25, sel_margin=0.05, sel_hold=0.1)),
       'q0.5selM': (P2343, 0.5, [None], dict(sel_tau=0.5, sel_margin=0.08, sel_hold=0.1))}
POLS = {k: ALL[k] for k in os.environ.get('POLS', 'BC,it2343').split(',')}
SIM_MAP, N, FOV = os.environ.get('SIM_MAP', 'QUAL1201W1207c'), 48, 4.7
TAG = os.environ.get('TAG', '')
# columns of the per-step record
COLS = ['t', 'x', 'y', 'yaw', 'v', 's_true', 'ex', 'ey', 'eyaw', 'q', 'steer', 'err', 'res_on']


def run(job):
    seed, i0, name = job
    import racing.env as E
    from racing.car_driver import CarDriver
    E.MIRROR[SIM_MAP] = E.MIRROR['QUAL1201']; E.MIRROR_DS[SIM_MAP] = E.MIRROR_DS['QUAL1201']
    rng = np.random.default_rng(seed)
    env = E.RaceEnv(map_name=SIM_MAP, seed=seed, max_steps=1400, raceline=LINE, rand={**E.DEFAULT_RAND, 'loc_level': 0.0},
                    steer_table='v10')
    env.reset(start_index=i0); L = env.line
    j = (i0 + int(round(rng.uniform(-0.5, 0.5) / L.ds))) % L.n
    hits = os.environ.get('HITS')  # localizer walls: unset = 12/01 map image (as car_sim_map.py); 'default' = QUAL1201_hits.npz (race.yaml hits ''); or a SLAM prefix
    hits = False if not hits else (None if hits == 'default' else os.path.join(ROOT, hits))
    drv = CarDriver(os.path.join(ROOT, 'installation', 'maps', 'QUAL1201'), POLS[name][0], hits=hits, res_q_off=POLS[name][1], alt_hits=POLS[name][2] if len(POLS[name]) > 2 else None, **(POLS[name][3] if len(POLS[name]) > 3 else {}),
                    start_pose=(L.x[j], L.y[j], L.psi[j] + rng.uniform(-0.3, 0.3)),
                    raceline_path=LINE, v_limit=8.0, lidar_x=0.155, tinc=0.0)
    drv.set_enabled(True)
    amin, ainc = -FOV / 2, FOV / (len(env.scan) - 1); dt = env.args.timestep; rec = []; done = False
    for k in range(1400):
        t = k * dt
        drv.on_core(t, env.speed * drv.erpm_per_mps)
        steer, cmd = drv.on_scan(t, env.scan, amin, ainc); drv.on_steer(t, steer)
        d = drv.last
        rec.append([t, env.x, env.y, env.yaw, env.speed, L.s[env.i_true], d['x'], d['y'], d['yaw'], d['quality'], steer,
                    np.hypot(d['x'] - env.x, d['y'] - env.y), d['res_on'], d['map_sel']])
        _, _, done, trunc, info = env.step(env.to_action(steer, cmd * drv.cmd_erpm_gain / drv.erpm_per_mps))
        if done or trunc:
            break
    return name, seed, float(L.s[i0]), np.array(rec, np.float32), bool(done), [float(x) for x in info['laps']], drv.n_switch


if __name__ == '__main__':
    from racing.obs import Raceline
    L = Raceline(LINE)
    starts = [int(np.argmin(np.abs(L.s - s))) for s in np.linspace(0, L.length, N, endpoint=False)]
    jobs = [(70000 + i, starts[i], name) for name in POLS for i in range(N)]
    with get_context('spawn').Pool(22) as p:
        res = p.map(run, jobs)
    out = {}
    for name, seed, s0, rec, crash, laps, nsw in res:
        out.setdefault(name, []).append(dict(seed=seed, s0=s0, rec=rec, crash=crash, laps=laps, nsw=nsw))
    np.savez_compressed(os.path.join(R, f'w1207_crash{TAG}.npz'),
                        **{f'{n}_{i}': e['rec'] for n in out for i, e in enumerate(out[n])},
                        meta=json.dumps({n: [dict(seed=e['seed'], s0=e['s0'], crash=e['crash'], laps=e['laps']) for e in out[n]] for n in out}))
    c = {n: np.array([e['crash'] for e in out[n]]) for n in out}
    lines = [f'{SIM_MAP}, real localizer on the 12/01 map (HITS={os.environ.get("HITS", "image")}), {N} episodes, v10 line, steer table v10',
             'crash ' + ', '.join(f'{n} {c[n].sum()}/{N}' for n in c)]
    t0 = {n: np.array([e['rec'][-1, 0] == 0 for e in out[n]]) for n in out}  # started inside a wall: ended at t = 0
    for n in out:
        l2 = [e['laps'][1] for e in out[n] if len(e['laps']) > 1]
        lines.append(f"  {n:7s} crash {c[n].sum()} (at t=0 {t0[n].sum()}), lap2 n {len(l2)} mean {np.mean(l2):.2f} s, "
                     f"residual off {100 * np.mean(np.concatenate([e['rec'][:, 12] for e in out[n]]) == 0):.1f}% of steps, "
                     f"alt map {100 * np.mean(np.concatenate([e['rec'][:, 13] for e in out[n]]) > 0):.1f}% of steps, switches {sum(e['nsw'] for e in out[n])}"
                     + (f"; vs BC: only this {int((~c['BC'] & c[n]).sum())}, only BC {int((c['BC'] & ~c[n]).sum())}" if 'BC' in c and n != 'BC' else ''))
    lines.append('')
    W = 40  # 1 s
    for n in out:
        lines.append(f'== {n}: crashes (s along line at the crash, speed, loc error at crash / max in last 1 s, quality, time since start)')
        for i, e in enumerate(out[n]):
            if not e['crash']:
                continue
            r = e['rec']; last = r[-W:]
            lines.append(f"  ep {i:2d} s0 {e['s0']:5.1f}: crash s {r[-1, 5]:5.1f}  v {r[-1, 4]:.2f}  err {r[-1, 11]:.2f} / {last[:, 11].max():.2f} m"
                         f"  q {r[-1, 9]:.2f}  t {r[-1, 0]:.1f} s{'  (BC ok)' if 'BC' in c and n != 'BC' and not c['BC'][i] else ''}")
        cr = [e['rec'] for e in out[n] if e['crash']]
        locc = sum(r[-W:, 11].max() > 0.3 for r in cr)
        lines.append(f'  {len(cr)} crashes, {locc} with loc error > 0.3 m in the last 1 s; crash s histogram (5 m bins): '
                     + str(np.histogram([r[-1, 5] for r in cr], bins=np.arange(0, L.length + 5, 5))[0].tolist()))
    lines.append('')
    lines.append('by track position (5 m bins): share of steps with loc error > 0.3 m, mean speed, per policy')
    bins = np.arange(0, L.length + 5, 5)
    for n in out:
        allr = np.concatenate([e['rec'] for e in out[n]])
        b = np.digitize(allr[:, 5], bins) - 1
        bad = [np.mean(allr[b == k, 11] > 0.3) if np.any(b == k) else np.nan for k in range(len(bins) - 1)]
        sp = [np.mean(allr[b == k, 4]) if np.any(b == k) else np.nan for k in range(len(bins) - 1)]
        lines.append(f'  {n:7s} err>0.3: ' + ' '.join(f'{x * 100:4.0f}' for x in bad))
        lines.append(f'  {n:7s} speed  : ' + ' '.join(f'{x:4.1f}' for x in sp))
    lines.append('  bins s: ' + ' '.join(f'{x:4.0f}' for x in bins[:-1]))
    txt = '\n'.join(lines); print(txt)
    open(os.path.join(R, f'w1207_crash{TAG}.txt'), 'w').write(txt + '\n')
