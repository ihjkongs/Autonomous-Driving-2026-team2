"""F1 (12/15) DAgger: LiDAR student <- privileged raceline teacher (f1_teacher.TeacherF1, outer path B line) on FinalIsland, R8 vehicle.
Method = hj_dagger98c (K way): per-step beta mixing (teacher drives with prob beta), label = teacher command every step, scans stored as
hj_sim94a.pool_new (avgpool4 of the 10 m-clamped newest frame, float16), training/loss/weights/export = hj_dagger98c (Data/train/Export98 copied
here; hj_dagger88 / hj_dagger94a / hj_sim94a imported read-only). Differences (F1):
 * env = f1_env (FinalIsland base, R8 only, node limiter 4/7, node cap per episode from CFG caps), LiDAR yaw / artefacts / far no-return on the
   STUDENT view only (labels use the privileged state), maps = FinalIsland + wall-error variants FinalIsland_W1-6 (same centreline),
   starts S1 / S2 standing (small jitter) or random s flying start (teacher plan speed x U(.4,.9)).
 * labels: teacher plan with vmax 8 (cap-agnostic; the node cap clips the command, as on the car). Decode / export max speed 8.
 * off-route polygon = terminal (f1_env).
 * collection pool uses 'spawn' (no fork after torch/CUDA in the learner process).
Seeds: episode seed = CFG seed_base + 100*(round-1) + i (1515200-1515599).
CLI (cwd src/f1tenth): python f1_dagger.py rounds FIRST LAST CFG.json"""
import json, os, sys, time, copy, hashlib, math, traceback
from pathlib import Path
os.environ['F1_BASEMAP'] = 'FinalIsland'
for _k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'NUMBA_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[_k] = '1'
import numpy as np
F1 = Path(__file__).resolve().parent
CFG = dict(sub='D1', upd=5000, lr=1e-4, bs=256, n_ep=80, laps=3, workers=2, recent_w=2., p_s1=.3, p_s2=.3, beta={'1': .5, '2': .3, 'default': 0.},
           init_path=None, init_ts=None, seed_base=1515200, caps=[5., 6., 7., 8.], nom_w=.3, yaw=dict(p=.7, max_deg=2.),
           art=dict(on=True, floor_f=[.107, .167, .167], d_mode='accel', drop_lam=[9.3, 14.9]), art_off_p=.5,
           maps=[['FinalIsland', .6]] + [[f'FinalIsland_W{i}', .4 / 6] for i in range(1, 7)], teacher_file=None, vmax=8., gpu_frac=.12)
MAXS = .48; VMIN = 1.


def WD(): d = F1 / 'dagger' / CFG['sub']; d.mkdir(parents=True, exist_ok=True); return d
def log(msg):
    with open(F1 / 'progress.log', 'a') as f: f.write(time.strftime('%Y-%m-%d %H:%M:%S') + f" [F1/dagger {CFG['sub']}] " + msg + '\n')


# ----------------------------------------------------------------------------------------------- collection (spawned workers)
def _episode(job):
    cfg, rnd, idx, seed, ts, beta, outdir, tp = job
    import torch; torch.set_num_threads(1)
    import f1_common as C; import f1_teacher as FT; import hj_sim94a as H
    V = C.V; V.set_combo('K9d7'); V.YAW = dict(cfg['yaw']); V.ART = dict(cfg['art']); V.ART_OFF_P = float(cfg['art_off_p'])
    V.LONK = cfg.get('lonk')                                              # F1k: plant decel override (K9-like 4, DR 2.5-5)
    rng = np.random.default_rng(seed)
    nm, pl, lon = V.sample_plant(rng, float(cfg['nom_w']), 1., .25)
    cb = str(rng.choice(cfg.get('combos', ['K9d7']))); V.set_combo(cb)   # F1k: node accel {4,3} mix (decel 7)
    cap = float(rng.choice(cfg['caps'])); assert cap <= 8.
    M = cfg['maps']; w = np.array([float(x[1]) for x in M]); mapn = M[int(rng.choice(len(M), p=w / w.sum()))][0]
    r = rng.random(); tpl = dict(tp, vmax=float(cfg['vmax']))
    if r < cfg['p_s1'] + cfg['p_s2']:
        s0 = C.STARTS['S1' if r < cfg['p_s1'] else 'S2']; start = dict(s=s0, d=float(rng.uniform(-.05, .05)), dyaw=float(rng.uniform(-.04, .04)), v0=0.); kind = 'S1' if r < cfg['p_s1'] else 'S2'
    else:
        s0 = float(rng.uniform(0, V.TL)); w_ = min(float(np.interp(s0, V.ARC[:-1], V.WR, period=V.TL)), float(np.interp(s0, V.ARC[:-1], V.WL, period=V.TL)))
        dm = float(np.clip(w_ - .25, 0., .12)); z = np.load(tp['path']); Pz = z['P']; vz = z['v']
        j = int(np.argmin(np.hypot(Pz[:, 0] - V.CL[int(np.searchsorted(V.ARC, s0) % len(V.CL)), 0], Pz[:, 1] - V.CL[int(np.searchsorted(V.ARC, s0) % len(V.CL)), 1])))
        v0 = float(min(vz[j], 1.1 * cap, 8.) * rng.uniform(.4, .9)); start = dict(s=s0, d=float(rng.uniform(-dm, dm)), dyaw=float(rng.uniform(-.06, .06)), v0=v0); kind = 'rand'
    m = torch.jit.load(ts, map_location='cpu').eval(); mix = np.random.default_rng(seed + 7)
    E = V.Env97s(); rec = dict(scan=[], u=[], v=[], applied=[], pose=[], vel=[], out=[]); res = None
    try:
        obs = E.reset(seed, pl, cap, lon=lon, laps=int(cfg['laps']), start=start, train_term=False, exact_clr=False, map_name=mapn,
                      max_steps=int(cfg['laps'] * 60 / 2. / .025 + 400), dr=dict(yaw_max=float(cfg['yaw']['max_deg'])))
        T = FT.TeacherF1(E.core.track, dict(E.kw), tpl); T.agent = E.core.sim.agents[0]
        while not E.done:
            tu, tv = T.act(E.raw); ap = bool(mix.random() < beta)
            if ap: st, sp = tu, tv
            else:
                with torch.inference_mode(): a = m(torch.from_numpy(obs[None])).numpy().reshape(-1)
                st, sp = float(a[0]), float(a[1])
            rec['scan'].append(H.pool_new(obs[-1080:])); rec['u'].append(tu); rec['v'].append(tv); rec['applied'].append(ap)
            rec['pose'].append((float(E.raw['poses_x'][0]), float(E.raw['poses_y'][0]), float(E.raw['poses_theta'][0])))
            rec['vel'].append(float(np.hypot(E.raw['linear_vels_x'][0], E.raw['linear_vels_y'][0]))); rec['out'].append((st, sp))
            obs, *_ = E.step(st, sp)
        res = E.result()
    except Exception: res = dict(outcome='error', tb=traceback.format_exc()[-1500:])
    finally: E.close()
    n = len(rec['u']); cond = dict(plant=nm, combo=cb, dec=round(float(lon.get('r8_deceleration', 0.)), 2), cap=cap, map=mapn, start=kind, acap=round(float(lon.get('acap', 0.)), 2), yaw=round(E.yaw_deg, 2), art=bool(E.art.c.get('on')) if hasattr(E, 'art') else None)
    if n < 5: return dict(round=rnd, idx=idx, seed=seed, cond=cond, outcome=res.get('outcome'), tb=res.get('tb'), rows=0)
    f = Path(outdir) / f'ep{idx:04d}.npz'
    np.savez_compressed(f, scan=np.asarray(rec['scan']), u=np.asarray(rec['u'], np.float32), v=np.asarray(rec['v'], np.float32), applied=np.asarray(rec['applied']),
                        pose=np.asarray(rec['pose'], np.float32), vel=np.asarray(rec['vel'], np.float32), out=np.asarray(rec['out'], np.float32))
    return dict(round=rnd, idx=idx, seed=seed, cond=cond, start=start, outcome=res.get('outcome'), progress_m=res.get('progress_m'), laps=res.get('laps_done'),
                lap_times=res.get('lap_times_s'), rows=n, file=str(f), tb=res.get('tb'), applied=float(np.mean(rec['applied'])))


def collect(rnd, ts, beta, tp):
    from multiprocessing import get_context
    out = WD() / f'data/r{rnd}'; out.mkdir(parents=True, exist_ok=False)
    seed0 = int(CFG['seed_base']) + 100 * (rnd - 1); assert seed0 + CFG['n_ep'] <= 1515600
    jobs = [(dict(CFG), rnd, i, seed0 + i, ts, float(beta), str(out), tp) for i in range(int(CFG['n_ep']))]
    rows = []
    with get_context('spawn').Pool(int(CFG['workers']), maxtasksperchild=10) as pool:
        for r in pool.imap_unordered(_episode, jobs): rows.append(r)
    rows.sort(key=lambda r: r['idx']); (out / 'episodes.json').write_text(json.dumps(rows, indent=1, default=str))
    return rows


# ----------------------------------------------------------------------------------------------- training (= hj_dagger98c)
class Data:
    def __init__(self, rounds, recent, seed=0):
        S = []; U = []; Vv = []; St = []; WX = []; pos = 0
        for r_ in rounds:
            d = WD() / f'data/r{r_}'; rec = r_ in recent
            for e in json.loads((d / 'episodes.json').read_text()):
                if e.get('rows', 0) < 5 or 'file' not in e: continue
                z = np.load(e['file']); n = len(z['u'])
                S.append(z['scan']); U.append(z['u'].astype(np.float32)); Vv.append(z['v'].astype(np.float32)); St.append(np.full(n, pos, np.int64)); pos += n
                WX.append(np.full(n, CFG['recent_w'] if rec else 1.))
        self.scans = np.concatenate(S); u = np.concatenate(U).astype(np.float64); v = np.concatenate(Vv).astype(np.float64); self.starts = np.concatenate(St)
        self.u = u; vmax = float(CFG['vmax'])
        self.y = np.stack([np.clip(u / MAXS, -1, 1), np.clip(2 * (v - VMIN) / (vmax - VMIN) - 1, -1, 1)], 1).astype(np.float32)
        w = (1 + 2 * np.abs(self.y[:, 0])) * np.concatenate(WX); self.cdf = np.cumsum(w); self.rng = np.random.RandomState(seed)
    def hist(self, i):
        h = np.maximum(i[:, None] - np.arange(3, -1, -1), self.starts[i, None]); return self.scans[h].astype(np.float32)
    def batch(self, n):
        i = np.searchsorted(self.cdf, self.rng.rand(n) * self.cdf[-1]); return self.hist(i), self.y[i]


def train(actor, data, updates, lr, device, logf, seed=0):
    import torch, hj_dagger94a as D94, hj_sim94a as H
    actor.train().to(device); torch.manual_seed(seed)
    opt = torch.optim.AdamW(actor.parameters(), lr=lr, weight_decay=1e-5)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, updates, eta_min=lr * .15); L = []; t0 = time.time()
    for st in range(1, updates + 1):
        x, y = data.batch(CFG['bs']); xt = torch.from_numpy(x).to(device); yt = torch.from_numpy(y).to(device)
        xt = (xt + .0025 * torch.randn_like(xt)).clamp(0., H.CLIP)
        e = (D94.pooled_mean(actor, xt) - yt).square(); loss = (6 * e[:, 0] + e[:, 1]).mean() / 2
        opt.zero_grad(set_to_none=True); loss.backward(); torch.nn.utils.clip_grad_norm_(actor.parameters(), 1.); opt.step(); sch.step(); L.append(float(loss))
        if st % 1000 == 0 or st == updates:
            logf.write(json.dumps(dict(update=st, loss=float(np.mean(L[-500:])), s=round(time.time() - t0, 1))) + '\n'); logf.flush()
    actor.eval().cpu(); return float(np.mean(L[-500:]))


def export_ts(actor, path, note=''):
    import torch; from torch import nn; import hj_dagger88 as D88
    vmax = float(CFG['vmax'])
    class Export98(nn.Module):       # == hj_dagger98c.Export98
        def __init__(self, actor, vmax=6.):
            super().__init__(); self.policy = D88.PhysicalLidarPolicy(actor, .48, 1., float(vmax)); self.vmax = float(vmax)
        def forward(self, scans):
            out = self.policy(torch.clamp(scans, max=10.))
            return torch.stack([out[..., 0].clamp(-.48, .48), out[..., 1].clamp(1.1, self.vmax)], dim=-1)
    m = Export98(copy.deepcopy(actor).cpu().eval(), vmax).eval()
    extra = {'metadata.json': ''}; torch.jit.load(str(D88.M8), map_location='cpu', _extra_files=extra); meta = json.loads(extra['metadata.json'])
    meta.update(input_clamp_m=10.0, output_speed_floor_mps=1.1, base_sha256=hashlib.sha256(Path(D88.M8).read_bytes()).hexdigest(), max_speed=vmax,
                hjF1_note='F1 (12/15) DAgger student of a privileged raceline teacher on the final map FinalIsland (outer path B), R8 vehicle model, '
                          'node 8/4/7 with cap 5-8. LiDAR only, simulation only, NOT validated on the real car. ' + note)
    with torch.no_grad(): tr = torch.jit.trace(m, torch.zeros(1, 4320))
    Path(path).parent.mkdir(parents=True, exist_ok=True); torch.jit.save(tr, str(path), _extra_files={'metadata.json': json.dumps(meta)})
    g = torch.Generator().manual_seed(0); x = torch.rand(64, 4320, generator=g) * 30.; Lm = torch.jit.load(str(path))
    with torch.no_grad(): a = m(x); b = Lm(x)
    return dict(sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(), max_abs_diff=float((a - b).abs().max()), speed_min=float(b[:, 1].min()), speed_max=float(b[:, 1].max()))


def load(path):
    import torch, hj_dagger88 as D88
    a = D88.TemporalLidarPolicy(4); a.load_state_dict(torch.load(str(path), map_location='cpu', weights_only=False)['state_dict']); return a.eval()


def _dev(job):
    ts, start, cap, kind, seed = job
    import f1_common as C
    r = C.run_episode(C.TSCtrl(ts), seed, kind, cap, start, 3, exact=True)
    return dict(start=start, cap=cap, plant=kind, outcome=r['outcome'], lap=r['lap_times_s'], clr=round(r['min_clearance_m'], 3), at=r['min_clearance_at'], prog=r['progress_m'])


def dev_quick(ts):
    """S1/S2 x cap 8/6 x R8 nominal, 3 laps, seed 1515801 (dev band)."""
    from multiprocessing import get_context
    J = [(str(ts), s, c, CFG.get('dev_plant', 'nom'), 1515801) for s in ('S1', 'S2') for c in (8., 6.)]
    with get_context('spawn').Pool(int(CFG['workers'])) as pool: return list(pool.imap(_dev, J))


def rounds(first, last):
    import torch, hj_dagger94a as D94
    dev = torch.device('cuda'); torch.cuda.set_per_process_memory_fraction(float(CFG['gpu_frac']))
    tp = json.loads(Path(CFG['teacher_file']).read_text())['tp']
    tab = WD() / 'rounds.json'; table = json.loads(tab.read_text()) if tab.exists() else []
    for r in range(first, last + 1):
        if (WD() / 'STOP').exists(): log(f'stop flag before round {r}'); return
        t0 = time.time()
        if r == first and CFG.get('init_path'): prev = Path(CFG['init_path']); prev_ts = Path(CFG['init_ts'])
        else: prev = WD() / f'students/S_r{r-1}.pt'; prev_ts = WD() / f'ts/S_r{r-1}.ts'
        beta = float(CFG['beta'].get(str(r), CFG['beta'].get('default', 0.))) if isinstance(CFG['beta'], dict) else float(CFG['beta'])
        rows = collect(r, str(prev_ts), beta, tp)
        oc = {}
        for x in rows: k = x['cond']['start'] + ':' + str(x['outcome']); oc[k] = oc.get(k, 0) + 1
        nrows = sum(x['rows'] for x in rows); errs = [x.get('tb') for x in rows if x.get('outcome') == 'error']
        log(f'[r{r}] collected {len(rows)} eps (driver {prev_ts.name}, beta {beta}) rows {nrows} outcomes {oc} errors {len(errs)} ({time.time()-t0:.0f}s)' + (f' first error: {errs[0][-300:]}' if errs else ''))
        data = Data(list(range(1, r + 1)), recent={r, r - 1}, seed=100 * r)
        a = load(prev)
        with open(WD() / f'train_S_r{r}.jsonl', 'w') as lf: loss = train(a, data, CFG['upd'], CFG['lr'], dev, lf, seed=1000 * r)
        D94.save(a, WD() / f'students/S_r{r}.pt', dict(round=r, loss=loss, cfg=CFG, init=str(prev)))
        ex = export_ts(a, WD() / f'ts/S_r{r}.ts', note=f'{CFG["sub"]} round {r}')
        log(f'[r{r}] trained loss {loss:.4f} rows {len(data.u)} sha {ex["sha256"][:12]} trace diff {ex["max_abs_diff"]:.1e} ({time.time()-t0:.0f}s)')
        d = dev_quick(WD() / f'ts/S_r{r}.ts')
        log(f'[r{r}] devq(1515801 {CFG.get("dev_plant", "nom")} 3랩): ' + ' | '.join(f"{x['start']} c{x['cap']:g} {x['outcome']} {x['lap']} clr {x['clr']} prog {x['prog']}" for x in d))
        table.append(dict(round=r, eps=len(rows), rows=nrows, total_rows=int(len(data.u)), outcomes=oc, init=str(prev), loss=loss, export=ex, devq=d, beta=beta, wall=round(time.time() - t0)))
        tab.write_text(json.dumps(table, indent=1, default=str))


if __name__ == '__main__':
    if sys.argv[1] == 'rounds':
        CFG.update(json.loads(Path(sys.argv[4]).read_text()))
        (WD() / 'cfg_used.json').write_text(json.dumps(CFG, indent=1))
        log(f'rounds {sys.argv[2]}-{sys.argv[3]} CFG {sys.argv[4]}'); rounds(int(sys.argv[2]), int(sys.argv[3]))
    elif sys.argv[1] == 'devq':
        CFG['workers'] = int(sys.argv[3]) if len(sys.argv) > 3 else 2
        for x in dev_quick(sys.argv[2]): print(x)
