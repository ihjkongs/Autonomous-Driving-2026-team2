"""mzK COPY of hj_dagger98a.py (original untouched) for the final_k9map branch: K9 DAgger on the map named by env MZK_MAP.
Changes vs hj_dagger98a (everything else is the same code):
  * harness modules hj_tsim99da / hj_sim99da (the 99d copies that know combo K9 = 8/4/4) instead of hj_tsim98a / hj_sim98a,
  * work dir W = env MZK_W (required; per job folder), progress.log tag [mzK],
  * seeds: CFG seed_base (default 301200000 = this branch's training band) and per-round quick dev CFG devq_seeds (default
    301801,301802) instead of 981xxx; judge seeds 3099xx are never used here,
  * disk guard CFG min_free_gb (default 20; 98a used 60), TS metadata gains mzk_map / mzk_note.
  * lead-car episodes (L-E, 2026-12-15 23:50 KST; inactive unless CFG p_opp > 0): with probability p_opp (own RandomState(seed + 7777), so the
    episodes without a lead car draw exactly what they drew before) an episode gets a lead car from mzK_opp.sample_opp(CFG opp_spec), runs
    in mzK_opp.drive_opp (2 agents, close-range stop CFG opp_stop, default 'priv') and the teacher follows (mzK_opp.FollowT, CFG follow
    overrides of mzK_opp.FOLLOW). episodes.json rows gain opp / contact / n_stop; the round log key becomes FAM+opp:OUTCOME for them.
  * real-car plant family (W016, 2026-12-16; inactive unless CFG plant_dr is set): see _sample_real; episodes with a drawn 'loss' run
    through mzK_calib.LossWrap (hard-steer speed loss). cond rows gain 'loss' only in that mode.
  * wall variants (W020, 2026-12-16; inactive unless CFG maps is set): CFG maps {map name: weight} -> each episode runs on one of them (own
    RandomState(seed + 8888)); centreline, teacher line and quick dev stay those of MZK_MAP. episodes.json rows gain 'map'.
The map itself comes from hj_eval_qual86.MAP (sitecustomize redirect); route guard and straight-line window from mzK_patch.
--- original docstring follows ---
98a COPY of hj_dagger97b.py (original untouched) for a limit combo (CFG combo K0..K4, BRIEF_98_COMMON). Changes:
  * harness = hj_tsim98a.P98 (Lim(acc, dec), TM random LON scaled) + hj_sim98a.drive98 (cap <= 8); cap = combo cap;
  * PF-family LON = combo acc / dec (tc / delay DR as 97b); lon_wide = env-default ranges scaled by a/2, d/3;
  * speed labels / export decode on [1, cap] (main PhysicalLidarPolicy max_speed = cap), TS output clamp [1.1, cap], metadata max_speed = cap;
  * per-round quick dev with hj_sim98a (seeds 981801-02); work dir .local/hj/disposable/261206/98a; seeds 981xxxxxx.
97b: distil the raceline teacher (hj_teacher97b.Teacher97) into a LiDAR-only student by DAgger (simulation only). NEW file;
94a/95a files are imported read-only (hj_dagger94a: pooled_mean / Export94 / save / load; hj_dagger88: model 8 architecture).
Student: TemporalLidarPolicy (model 8 architecture, 4 frames) initialised from 95a X9 (or model 8 / a 97b checkpoint).
Export (deployment contract, as 94a/95a): clamp(raw, max 10) -> main PhysicalLidarPolicy -> steer clamp +-0.48, speed clamp [1.1, 6].
Episodes (student drives with per-step teacher mixing beta; every step labelled by the teacher, OFF form, no compensation):
  plant DR around the 8-plant set (97 common): PF family k U[1.22,1.38] Ku U[.06,.12] s U[1.02,1.12] tau U[.03,.07] steer delay 0/1 (30 %)
  b U[-.045,-.005] (trim +-0.02 around -.025), LON tc U[.14,.24] delay U[.05,.10]; TM-like tail (tm_share) with env-default random LON;
  scan delay 0/1/2 frames; no-return beam injection rmax 9.5 always; limit sampled from CFG limits.
  start: share p_rand of episodes start at a random raceline arc with lateral U(-.1,.1) m, yaw U(-.06,.06), speed U(.4,.95) x plan speed.
Data: only 97b rounds (old 94a/95a labels belong to another, slower line). Batch weights 1 + 2|u|, recent round x recent_w.
Seeds: episodes 971000000 + 1000*round + i (97b band 971xxx...); dev 9719xx only. 979xxx never used.
Usage (cwd src/f1tenth): python hj_dagger97b.py rounds FIRST LAST '{CFG json}'  |  python hj_dagger97b.py export NAME"""
import json, os, sys, time, copy, hashlib, math, traceback
from pathlib import Path
for _k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'NUMBA_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[_k] = '1'
import numpy as np, torch
import hj_sim94a as H
import hj_sim97b as H7
import hj_dagger88 as D88
import hj_dagger94a as D94
import hj_tsim99da as T98
import hj_sim99da as S98
SRC = Path(__file__).resolve().parent; REPO = SRC.parents[1]
W = Path(os.environ['MZK_W']); W95 = REPO / '.local/hj/disposable/261205/95a'
MZK_MAP = os.environ.get('MZK_MAP') or 'Qualifying_20261201'
M8 = D88.M8
CFG = dict(combo='K3', upd=5000, lr=1e-4, bs=256, teacher_file='teacher.json', tm_share=.15, limits=[5., 6., 6., 6.], laps=3, n_ep=60, recent_w=2.,
           p_rand=.5, beta=0., init='X9', init_path=None, rounds_used=None, p_sd=.3)


def log(msg):
    with open(W / 'progress.log', 'a') as f: f.write(time.strftime('%Y-%m-%d %H:%M') + f" [mzK{('/' + CFG['sub']) if CFG.get('sub') else ''}] " + msg + '\n')


def WD():
    """track directory (CFG sub, e.g. 'trackR'): data/, students/, ts/, dev/, rounds.json live here; progress.log stays in W."""
    d = W / CFG['sub'] if CFG.get('sub') else W; d.mkdir(parents=True, exist_ok=True); return d


def workers():
    if CFG.get('workers'): return max(1, min(8, int(CFG['workers'])))          # 98a: per-branch worker count
    try: return max(1, min(8, int((W / 'workers.txt').read_text().strip())))
    except Exception: return 4


def CAP(): return S98.COMBOS[CFG['combo']][0]
def VMX(): return CAP()                 # speed decode / label range [1, cap]
def LONC(): return S98.lon_combo(CFG['combo'])


def sample_cond(rng):
    cap, ac, dc = S98.COMBOS[CFG['combo']]
    if CFG.get('plant_dr'): return _sample_real(rng, cap, ac, dc)
    if rng.rand() < 1. - CFG['tm_share']:
        pl = dict(k=float(rng.uniform(1.22, 1.38)), Ku=float(rng.uniform(.06, .12)), s=float(rng.uniform(1.02, 1.12)), steer_tau=float(rng.uniform(.03, .07)),
                  steer_delay=int(rng.rand() < .3), b=float(rng.uniform(-.045, -.005)))
        lon = dict(LONC(), time_constant=float(rng.uniform(.14, .24)), delay=float(rng.uniform(.05, .10))); fam = 'PF'
        if CFG.get('pf_lon_narrow'): lon = dict(LONC(), time_constant=float(rng.uniform(.17, .19)), delay=float(rng.uniform(.07, .08)))
        if rng.rand() < CFG.get('lon_wide_p', 0.):     # wide longitudinal response (the env-default randomisation ranges of TM / main)
            lon = dict(LONC(), acceleration=float(rng.uniform(1.5, 2.5)) * ac / 2., deceleration=float(rng.uniform(2.0, 3.5)) * dc / 3.,
                       time_constant=float(rng.uniform(.15, .4)), delay=float(rng.uniform(.05, .2)))
    else:
        pl = dict(k=float(rng.uniform(1.06, 1.22)), Ku=float(rng.uniform(.015, .05)), b=float(rng.uniform(-.04, 0.)), steer_delay=1,
                  steer_tau=float(rng.uniform(0., .08)), s=float(rng.uniform(1.03, 1.09))); lon = None; fam = 'TM'
    if rng.rand() < CFG['p_sd']: pl['delay'] = int(rng.choice([1, 2]))     # REAL default delay=1 frame; 2 = +25 ms
    L = float(CFG['limits'][rng.randint(len(CFG['limits']))]) if CFG.get('limits') else cap
    return dict(plant=pl, lon=lon, limit=L, fam=fam)


def _sample_real(rng, cap, ac, dc):
    """W016 (2026-12-16): CFG plant_dr set -> the non-TM share is the real-car family 'R' (field fits review/field_20261216) instead of
    PF: plant_dr = {k, b, Ku, s, steer_tau: [lo, hi], p_delay, loss: [lo, hi], p_loss}. loss = hard-steer speed loss factor applied by
    mzK_calib.LossWrap in _episode (None when not drawn). The TM tail, LON, scan delay and limit draws are as sample_cond.
    Without plant_dr this function is never called (sample_cond draws exactly as before)."""
    q = CFG['plant_dr']; U = lambda key: float(rng.uniform(*q[key])); loss = None
    if rng.rand() < 1. - CFG['tm_share']:
        pl = dict(k=U('k'), Ku=U('Ku'), s=U('s'), steer_tau=U('steer_tau'), steer_delay=int(rng.rand() < float(q.get('p_delay', .3))), b=U('b'))
        lon = dict(LONC(), time_constant=float(rng.uniform(.14, .24)), delay=float(rng.uniform(.05, .10))); fam = 'R'
        if rng.rand() < CFG.get('lon_wide_p', 0.):
            lon = dict(LONC(), acceleration=float(rng.uniform(1.5, 2.5)) * ac / 2., deceleration=float(rng.uniform(2.0, 3.5)) * dc / 3.,
                       time_constant=float(rng.uniform(.15, .4)), delay=float(rng.uniform(.05, .2)))
        if q.get('loss') and rng.rand() < float(q.get('p_loss', 1.)): loss = U('loss')
    else:
        pl = dict(k=float(rng.uniform(1.06, 1.22)), Ku=float(rng.uniform(.015, .05)), b=float(rng.uniform(-.04, 0.)), steer_delay=1,
                  steer_tau=float(rng.uniform(0., .08)), s=float(rng.uniform(1.03, 1.09))); lon = None; fam = 'TM'
    if rng.rand() < CFG['p_sd']: pl['delay'] = int(rng.choice([1, 2]))
    L = float(CFG['limits'][rng.randint(len(CFG['limits']))]) if CFG.get('limits') else cap
    return dict(plant=pl, lon=lon, limit=L, fam=fam, loss=loss)


def _episode(job):
    rnd, idx, seed, ts, beta, outdir, tp, laps = job
    import hj_eval_qual88 as E88
    torch.set_num_threads(1)
    rng = np.random.RandomState(seed); cond = sample_cond(rng)
    cap, ac, dc = S98.COMBOS[CFG['combo']]
    pol = dict(model=ts, label=True, tp=tp, beta=beta, limit=cond['limit'], comp=None, drop=dict(rmax=9.5), seed=seed, acc=ac, dec=dc)
    if cond['lon']: pol['lon'] = cond['lon']
    elif S98.tm_scale(CFG['combo']): pol['tm_lon_scale'] = S98.tm_scale(CFG['combo'])
    if rng.rand() < CFG['p_rand']:
        z = np.load(tp['path']); v = np.asarray(z['v']); Ltot = float(np.sum(z['ds'])); s0 = float(rng.uniform(0, Ltot))
        i = int(s0 / Ltot * len(v)) % len(v)
        pol['start'] = dict(s=s0, lat=float(rng.uniform(-.1, .1)), yaw=float(rng.uniform(-.06, .06)),
                            v0=float(min(v[i], 1.07 * cond['limit'], cap) * rng.uniform(.4, .95)))
        pol['start_path'] = tp['path']
    else:
        lat = float(rng.uniform(-.12, .12)); yaw = float(rng.uniform(-.08, .08))
    mp = None
    if CFG.get('maps'):
        mn = sorted(CFG['maps']); mw = np.array([float(CFG['maps'][m]) for m in mn]); mp = mn[int(np.random.RandomState(seed + 8888).choice(len(mn), p=mw / mw.sum()))]; pol['map'] = mp
    opp = None
    if float(CFG.get('p_opp', 0.)) > 0.:
        import mzK_opp as OPP
        orng = np.random.RandomState(seed + 7777)
        if orng.rand() < float(CFG['p_opp']): opp = OPP.sample_opp(orng, CFG.get('opp_spec'))
    if opp is not None: pol['follow'] = dict(CFG.get('follow') or {}); P = OPP.P98F(pol)
    else: P = T98.P98(pol)
    Pd = P
    if cond.get('loss'):           # W016: hard-steer speed loss of the real-car family (plant effect; labels and P.rec are P's own)
        import mzK_calib
        Pd = mzK_calib.LossWrap(P, cond['loss'])
    kw = dict(H.S.REAL); kw.update(cond['plant']); kw['cap'] = cap
    try:
        if pol.get('start'): sp = H7.start_fn(pol['start_path'], pol['start'])
        else:
            def sp(p): p[0] += -lat * np.sin(p[2]); p[1] += lat * np.cos(p[2]); p[2] += yaw; return p
        if opp is not None: r, _ = OPP.drive_opp(seed, Pd, opp=opp, stop=CFG.get('opp_stop', 'priv'), laps=laps, start_pose=sp, max_steps=int(laps * 58 / 2.5 / .025 + 400), **kw)
        else: r, _ = S98.drive98(seed, Pd, **(dict(name=mp) if mp else {}), laps=laps, start_pose=sp, max_steps=int(laps * 58 / 2.5 / .025 + 400), **kw)
    except Exception: r = dict(outcome='error', progress_m=None, tb=traceback.format_exc()[-800:], min_clearance_m=None)
    R = P.rec; n = len(R['u'])
    if n < 5: return dict(round=rnd, idx=idx, seed=seed, cond=cond, opp=opp, outcome='error', tb=r.get('tb'), rows=0)
    f = Path(outdir) / f'ep{idx:04d}.npz'
    np.savez_compressed(f, scan=np.asarray(R['scan']), u=np.asarray(R['u'], np.float32), v=np.asarray(R['v'], np.float32),
                        applied=np.asarray(R['applied']), pose=np.asarray(R['pose'], np.float32), vel=np.asarray(R['vel'], np.float32),
                        out=np.asarray(R['out'], np.float32))
    out = dict(round=rnd, idx=idx, seed=seed, cond=cond, start=pol.get('start'), outcome=r['outcome'], progress_m=r.get('progress_m'),
               minclr=r.get('min_clearance_m'), lap_times=r.get('lap_times_s'), rows=n, file=str(f), tb=r.get('tb'))
    if mp: out['map'] = mp
    if opp is not None: out.update(opp=opp, contact=r.get('contact'), n_stop=r.get('n_stop'), mingap=r.get('mingap'), follow_lim_frac=r.get('follow_lim_frac'))
    return out


def collect(rnd, ts, beta, tp):
    from multiprocessing import get_context
    out = WD() / f'data/r{rnd}'; out.mkdir(parents=True, exist_ok=False)
    seed0 = int(CFG.get('seed_base', 301200000)) + 1000 * rnd
    jobs = [(rnd, i, seed0 + i, ts, float(beta), str(out), tp, int(CFG['laps'])) for i in range(int(CFG['n_ep']))]
    rows = []
    with get_context('fork').Pool(workers(), maxtasksperchild=2) as pool:
        for r in pool.imap_unordered(_episode, jobs): rows.append(r)
    rows.sort(key=lambda r: r['idx']); (out / 'episodes.json').write_text(json.dumps(rows, indent=1, default=str))
    return rows


class Data:
    def __init__(self, rounds, recent, seed=0):
        S = []; U = []; V = []; St = []; WX = []; pos = 0
        srcs = [(WD() / f'data/r{r_}', r_ in recent) for r_ in rounds] + [(Path(x), False) for x in CFG.get('extra_dirs', [])]
        for d, rec in srcs:
            for e in json.loads((d / 'episodes.json').read_text()):
                if e.get('rows', 0) < 5 or 'file' not in e: continue
                z = np.load(e['file']); n = len(z['u'])
                S.append(z['scan']); U.append(z['u'].astype(np.float32)); V.append(z['v'].astype(np.float32)); St.append(np.full(n, pos, np.int64)); pos += n
                wx = np.full(n, CFG['recent_w'] if rec else 1.)
                if CFG.get('tm_w', 1.) != 1. and e.get('cond', {}).get('fam') == 'TM': wx = wx * CFG['tm_w']
                if CFG.get('hp1_w', 1.) != 1.:      # hairpin-1 zone (centerline arc 14-22 m) extra weight
                    sa = H.S.sof(z['pose'][:, :2].astype(np.float64)); wx = wx * np.where((sa >= 14.) & (sa <= 22.), CFG['hp1_w'], 1.)
                WX.append(wx)
        self.scans = np.concatenate(S); u = np.concatenate(U).astype(np.float64); v = np.concatenate(V).astype(np.float64); self.starts = np.concatenate(St)
        self.u = u
        self.y = np.stack([np.clip(u / H.MAXS, -1, 1), np.clip(2 * (v - H.VMIN) / (VMX() - H.VMIN) - 1, -1, 1)], 1).astype(np.float32)
        w = (1 + 2 * np.abs(self.y[:, 0])) * np.concatenate(WX); self.cdf = np.cumsum(w); self.rng = np.random.RandomState(seed)

    def hist(self, i):
        h = np.maximum(i[:, None] - np.arange(3, -1, -1), self.starts[i, None]); return self.scans[h].astype(np.float32)

    def batch(self, n):
        i = np.searchsorted(self.cdf, self.rng.rand(n) * self.cdf[-1]); return self.hist(i), self.y[i]

    def pair_batch(self, n):
        """consecutive pairs (t-1, t) inside one episode, for the temporal-consistency loss"""
        i = self.rng.randint(1, len(self.u), 4 * n); i = i[i - 1 >= self.starts[i]][:n]; return self.hist(i - 1), self.hist(i)


def train(actor, data, updates, lr, device, logf, seed=0):
    actor.train().to(device); torch.manual_seed(seed)
    opt = torch.optim.AdamW(actor.parameters(), lr=lr, weight_decay=1e-5)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, updates, eta_min=lr * .15); L = []; t0 = time.time()
    for st in range(1, updates + 1):
        x, y = data.batch(CFG['bs']); xt = torch.from_numpy(x).to(device); yt = torch.from_numpy(y).to(device)
        xt = (xt + .0025 * torch.randn_like(xt)).clamp(0., H.CLIP)
        e = (D94.pooled_mean(actor, xt) - yt).square(); loss = (6 * e[:, 0] + e[:, 1]).mean() / 2
        if CFG.get('w_tc', 0.) > 0:     # temporal consistency of the (stateless) policy: consecutive frames -> similar steering
            xa, xb = data.pair_batch(CFG.get('tc_bs', 128)); xa = torch.from_numpy(xa).to(device); xb = torch.from_numpy(xb).to(device)
            ya = D94.pooled_mean(actor, xa); yb = D94.pooled_mean(actor, xb)
            loss = loss + CFG['w_tc'] * ((ya[:, 0] - yb[:, 0]).square().mean() + .2 * (ya[:, 1] - yb[:, 1]).square().mean())
        opt.zero_grad(set_to_none=True); loss.backward(); torch.nn.utils.clip_grad_norm_(actor.parameters(), 1.); opt.step(); sch.step(); L.append(float(loss))
        if st % 1000 == 0 or st == updates:
            logf.write(json.dumps(dict(update=st, loss=float(np.mean(L[-500:])), s=round(time.time() - t0, 1))) + '\n'); logf.flush()
    actor.eval().cpu(); return float(np.mean(L[-500:]))


class Export98(torch.nn.Module):
    """main contract: raw chronological scans (N,4320) m -> [steer rad, speed m/s]; 10 m input clamp; speed in [1.1, cap]."""
    def __init__(self, actor, vmax):
        super().__init__(); self.policy = D88.PhysicalLidarPolicy(actor, max_speed=float(vmax)); self.vmax = float(vmax)
    def forward(self, scans):
        out = self.policy(torch.clamp(scans, max=10.))
        return torch.stack([out[..., 0].clamp(-.48, .48), out[..., 1].clamp(1.1, self.vmax)], dim=-1)


def export_ts(actor, path, note=''):
    m = Export98(copy.deepcopy(actor).cpu().eval(), VMX()).eval()
    extra = {'metadata.json': ''}; torch.jit.load(str(M8), map_location='cpu', _extra_files=extra); meta = json.loads(extra['metadata.json'])
    cap, ac, dc = S98.COMBOS[CFG['combo']]
    meta.update(max_speed=float(cap), input_clamp_m=10.0, output_speed_floor_mps=1.1, base_sha256=hashlib.sha256(Path(M8).read_bytes()).hexdigest(),
                hj98a_combo=dict(name=CFG['combo'], speed_cap_mps=cap, max_acceleration=ac, max_deceleration=dc),
                hj98a_note=f"98a DAgger distillation of a privileged raceline teacher into the model 8 architecture for limit combo {CFG['combo']} "
                           f"(node speed_limit {cap:g}, max_acceleration {ac:g}, max_deceleration {dc:g} REQUIRED; LiDAR only; deploy WITHOUT response "
                           'compensation; simulation only, NOT validated on the real car; preliminary model before real-car measurement). ' + note)
    meta.update(mzk_map=MZK_MAP, mzk_note='final_k9map mzK_dagger (copy of hj_dagger98a) on map ' + MZK_MAP + '; simulation only')
    with torch.no_grad(): tr = torch.jit.trace(m, torch.zeros(1, 4320))
    Path(path).parent.mkdir(parents=True, exist_ok=True); torch.jit.save(tr, str(path), _extra_files={'metadata.json': json.dumps(meta)})
    g = torch.Generator().manual_seed(0); x = torch.rand(64, 4320, generator=g) * 30.; Lm = torch.jit.load(str(path))
    with torch.no_grad(): a = m(x); b = Lm(x)
    return dict(sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(), max_abs_diff=float((a - b).abs().max()), speed_min=float(b[:, 1].min()),
                speed_max=float(b[:, 1].max()))


def load(path):
    if str(path) == 'model8': return D88.model8_actor()
    a = D88.TemporalLidarPolicy(4)
    a.load_state_dict(torch.load(str(path), map_location='cpu', weights_only=False)['state_dict']); return a.eval()


def dev_quick(ts, tag):
    """per-round quick check (CFG devq_seeds, default 301801/301802, 3 laps): PF, TM, PC at the combo via hj_sim99da (judged form)."""
    import subprocess
    jf = WD() / f'dev/jobs_{tag}.json'; of = WD() / f'dev/r_{tag}.json'; jf.parent.mkdir(parents=True, exist_ok=True)
    J = []
    for pn in ('PF', 'TM', 'PC'):
        d = S98.pol_combo(CFG['combo'], pn, str(ts)); L = d['limit']
        J.append(dict(label=f'{pn}|{tag}_L{L}', plant=H.GATE[pn], pol=d))
    jf.write_text(json.dumps(J))
    subprocess.run([sys.executable, 'hj_sim99da.py', str(of), str(workers()), '3', str(CFG.get('devq_seeds', '301801,301802')), str(jf)],
                   check=True, cwd=str(SRC), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    S = json.loads(of.read_text())['summary']
    return {r['label'].split('|')[0] + '/L' + r['label'].split('_L')[-1]: (r['done'], r['lap'], r['minclr']) for r in S}


def rounds(first, last):
    dev = torch.device('cuda'); torch.cuda.set_per_process_memory_fraction(float(CFG.get('gpu_frac', 2.8 / 12.)))
    tp = json.loads((Path(CFG['teacher_file']) if os.path.isabs(CFG['teacher_file']) else W / CFG['teacher_file']).read_text())['tp']
    tab = WD() / 'rounds.json'; table = json.loads(tab.read_text()) if tab.exists() else []
    for r in range(first, last + 1):
        if (WD() / 'STOP').exists(): log(f'stop flag before round {r}'); return
        t0 = time.time(); st = os.statvfs(str(REPO)); free = st.f_bavail * st.f_frsize / 1e9
        if free < float(CFG.get('min_free_gb', 20)): log(f'STOP: disk free {free:.0f} GB < {CFG.get("min_free_gb", 20)}'); return
        if r == first and CFG.get('init_path'): prev = Path(CFG['init_path']); prev_ts = Path(CFG['init_ts'])
        elif r == first and CFG['init'] == 'X9': prev = W95 / 'students/X9.pt'; prev_ts = W95 / 'ts/X9.ts'
        else: prev = WD() / f'students/S_r{r-1}.pt'; prev_ts = WD() / f'ts/S_r{r-1}.ts'
        beta = CFG['beta'] if not isinstance(CFG['beta'], dict) else float(CFG['beta'].get(str(r), CFG['beta'].get('default', 0.)))
        rows = collect(r, str(prev_ts), beta, tp)
        oc = {}
        for x in rows: k = x['cond']['fam'] + ('+opp' if x.get('opp') else '') + ':' + x['outcome']; oc[k] = oc.get(k, 0) + 1
        nrows = sum(x['rows'] for x in rows)
        log(f'[r{r}] collected {len(rows)} eps (driver {prev_ts.name}, beta {beta}) rows {nrows} outcomes {oc} ({time.time()-t0:.0f}s)')
        used = CFG['rounds_used'] or list(range(1, r + 1)); used = [u for u in used if u <= r]
        if r not in used: used.append(r)
        data = Data(used, recent={r, r - 1}, seed=100 * r)
        a = load(prev)
        with open(WD() / f'train_S_r{r}.jsonl', 'w') as lf: loss = train(a, data, CFG['upd'], CFG['lr'], dev, lf, seed=1000 * r)
        D94.save(a, WD() / f'students/S_r{r}.pt', dict(round=r, loss=loss, cfg=CFG, init=str(prev)))
        ex = export_ts(a, WD() / f'ts/S_r{r}.ts', note=f'98a {CFG["combo"]} round {r}')
        log(f'[r{r}] trained loss {loss:.4f} rows {len(data.u)} sha {ex["sha256"][:12]} ({time.time()-t0:.0f}s)')
        d = dev_quick(WD() / f'ts/S_r{r}.ts', f'S_r{r}')
        log(f'[r{r}] devq({CFG.get("devq_seeds", "301801,301802")}, 3 laps): ' + ' '.join(f'{k}:{v[0]} {v[1]}s {v[2]}cm' for k, v in d.items()))
        table.append(dict(round=r, eps=len(rows), rows=nrows, total_rows=int(len(data.u)), outcomes=oc, init=str(prev), loss=loss, export=ex, devq=d,
                          beta=beta, cfg=dict(CFG), wall=round(time.time() - t0)))
        tab.write_text(json.dumps(table, indent=1, default=str))


if __name__ == '__main__':
    if sys.argv[1] == 'rounds' and len(sys.argv) > 4: CFG.update(json.loads(sys.argv[4]))
    if sys.argv[1] == 'rounds':
        (WD() / 'dagger.pid').write_text(str(os.getpid()))
        log(f'rounds {sys.argv[2]}-{sys.argv[3]} CFG {json.dumps(CFG)}'); rounds(int(sys.argv[2]), int(sys.argv[3]))
    elif sys.argv[1] == 'retrain':      # python hj_dagger97b.py retrain NAME INIT.pt ROUNDS(comma) '{CFG}'
        torch.cuda.set_per_process_memory_fraction(2.8 / 12.); rr = [int(x) for x in sys.argv[4].split(',')]
        if len(sys.argv) > 5: CFG.update(json.loads(sys.argv[5]))
        data = Data(rr, recent=set(rr[-2:]), seed=CFG.get('seed', 7)); a = load(sys.argv[3])
        with open(WD() / f'train_{sys.argv[2]}.jsonl', 'w') as lf: loss = train(a, data, CFG['upd'], CFG['lr'], torch.device('cuda'), lf, seed=CFG.get('seed', 7))
        D94.save(a, WD() / f'students/{sys.argv[2]}.pt', dict(retrain=True, loss=loss, cfg=CFG, init=sys.argv[3], rounds=rr))
        ex = export_ts(a, WD() / f'ts/{sys.argv[2]}.ts', note=f'98a {CFG["combo"]} retrain {sys.argv[2]}'); log(f'retrain {sys.argv[2]} rows {len(data.u)} loss {loss:.4f} sha {ex["sha256"][:12]}')
