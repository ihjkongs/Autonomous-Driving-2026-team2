"""Why the real localizer (12/01 map) loses the car at s ~ 5.8 m on QUAL1201W1207c. Re-runs w1207_crash.py episodes
(same seeds / starts, v10 BC) and logs the localizer's internals per scan, plus, for each scan, how well the scan fits
the 12/01 map at the TRUE pose (inlier fraction) vs at the estimate.
  .venv/Scripts/python.exe runs/bc_QUAL1201_v10/loc_s58.py [episodes...]   -> loc_s58.txt, loc_s58.npz, loc_s58.png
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
POL = os.path.join(R, 'policy.npz')
SIM_MAP, N, FOV = 'QUAL1201W1207c', 48, 4.7
MODES = {'track': 0, 'wide': 1, 'global': 2, 'near': 3, 'reloc': 4}


def run(job):
    seed, i0 = job
    import racing.env as E
    from racing.car_driver import CarDriver
    E.MIRROR[SIM_MAP] = E.MIRROR['QUAL1201']; E.MIRROR_DS[SIM_MAP] = E.MIRROR_DS['QUAL1201']
    rng = np.random.default_rng(seed)
    env = E.RaceEnv(map_name=SIM_MAP, seed=seed, max_steps=1400, raceline=LINE, rand={**E.DEFAULT_RAND, 'loc_level': 0.0},
                    steer_table='v10')
    env.reset(start_index=i0); L = env.line
    j = (i0 + int(round(rng.uniform(-0.5, 0.5) / L.ds))) % L.n
    drv = CarDriver(os.path.join(ROOT, 'installation', 'maps', 'QUAL1201'), POL, hits=False,
                    start_pose=(L.x[j], L.y[j], L.psi[j] + rng.uniform(-0.3, 0.3)), raceline_path=LINE, v_limit=8.0,
                    lidar_x=0.155, tinc=0.0)
    drv.set_enabled(True)
    amin, ainc = -FOV / 2, FOV / (len(env.scan) - 1); dt = env.args.timestep
    rec, scans = [], []
    for k in range(1400):
        t = k * dt
        drv.on_core(t, env.speed * drv.erpm_per_mps)
        scan = env.scan.copy()
        steer, cmd = drv.on_scan(t, scan, amin, ainc); drv.on_steer(t, steer)
        d = drv.last; lo = drv.loc.last; M = drv.loc.M
        pts = drv.loc._pts
        # the car pose at the end of the scan = the sim pose now (tinc 0): fit of this scan at the true pose
        inl_true = M.inlier_frac(pts, np.array([env.x, env.y, env.yaw])) if pts is not None else np.nan
        rec.append([t, env.x, env.y, env.yaw, env.speed, L.s[env.i_true], d['x'], d['y'], d['yaw'], d['quality'],
                    np.hypot(d['x'] - env.x, d['y'] - env.y), MODES.get(lo.get('mode', ''), 9), float(lo.get('accepted', True)),
                    lo.get('inlier', np.nan), lo.get('inlier_pred', np.nan), inl_true, lo.get('rms', np.nan),
                    lo.get('dxy', np.nan), drv.loc.n_rej, drv.loc.n_reloc])
        scans.append(scan.astype(np.float16))
        _, _, done, trunc, info = env.step(env.to_action(steer, cmd * drv.cmd_erpm_gain / drv.erpm_per_mps))
        if done or trunc:
            break
    return np.array(rec, np.float32), np.array(scans), bool(done)


COLS = ['t', 'x', 'y', 'yaw', 'v', 's', 'ex', 'ey', 'eyaw', 'q', 'err', 'mode', 'acc', 'inl', 'inl_pred', 'inl_true', 'rms', 'dxy', 'n_rej', 'n_reloc']

if __name__ == '__main__':
    from racing.obs import Raceline
    L = Raceline(LINE)
    starts = [int(np.argmin(np.abs(L.s - s))) for s in np.linspace(0, L.length, N, endpoint=False)]
    eps = [int(x) for x in sys.argv[1:]] or list(range(N))
    with get_context('spawn').Pool(min(22, len(eps))) as p:
        res = p.map(run, [(70000 + i, starts[i]) for i in eps])
    np.savez_compressed(os.path.join(R, 'loc_s58.npz'), cols=np.array(COLS), eps=np.array(eps),
                        **{f'rec_{i}': r for i, (r, _, _) in zip(eps, res)}, **{f'scan_{i}': s for i, (_, s, _) in zip(eps, res)})
    C = {c: k for k, c in enumerate(COLS)}
    lines = []
    # every pass through s 0-12 m (all laps): fit at the true pose, the estimate's fit, error, quality
    allr = np.concatenate([r for r, _, _ in res])
    bins = np.arange(0, 12.5, 0.5)
    b = np.digitize(allr[:, C['s']], bins) - 1
    lines.append('s bin   n   inl_true  inl_est  err>0.3  err>1.0   q    (all passes, all episodes)')
    for k in range(len(bins) - 1):
        m = b == k
        if m.sum():
            lines.append(f'{bins[k]:4.1f}  {m.sum():4d}   {np.nanmean(allr[m, C["inl_true"]]):.2f}     {np.nanmean(allr[m, C["inl"]]):.2f}'
                         f'    {np.mean(allr[m, C["err"]] > 0.3) * 100:4.0f}%   {np.mean(allr[m, C["err"]] > 1.0) * 100:4.0f}%   {np.mean(allr[m, C["q"]]):.2f}')
    # per lost event: the 1 s before / 1 s after the error passes 0.3 m first time in s 3-8
    lines.append('\nfirst loss events (err > 0.3 m at s 3-8 m): per scan around the onset')
    shown = 0
    for i, (r, _, crash) in zip(eps, res):
        m = np.where((r[:, C['err']] > 0.3) & (r[:, C['s']] > 3) & (r[:, C['s']] < 8))[0]
        if not len(m) or shown >= 3:
            continue
        k = m[0]; shown += 1
        lines.append(f'-- episode {i} ({"crash" if crash else "ok"}), onset t {r[k, 0]:.2f} s, s {r[k, 5]:.2f} m')
        lines.append('   t      s     v    err   dx_est_true(along,lat)  q    mode acc  inl  inl_pred inl_true  rms   dxy  n_rej')
        for j in range(max(0, k - 24), min(len(r), k + 40), 2):
            ca, sa = np.cos(r[j, 3]), np.sin(r[j, 3])
            dx, dy = r[j, 6] - r[j, 1], r[j, 7] - r[j, 2]
            lines.append(f'  {r[j, 0]:5.2f} {r[j, 5]:5.2f} {r[j, 4]:4.1f} {r[j, 10]:5.2f}   {dx * ca + dy * sa:+5.2f} {-dx * sa + dy * ca:+5.2f}'
                         f'            {r[j, 9]:.2f}  {int(r[j, 11])}    {int(r[j, 12])}  {r[j, 13]:.2f}  {r[j, 14]:.2f}     {r[j, 15]:.2f}   {r[j, 16]:.3f} {r[j, 17]:.2f} {int(r[j, 18])}')
    txt = '\n'.join(lines); print(txt)
    open(os.path.join(R, 'loc_s58.txt'), 'w').write(txt + '\n')
