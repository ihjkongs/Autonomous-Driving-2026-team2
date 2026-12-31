"""F75 자료 B(12/17 02:10): 운전 TS로 시뮬 에피소드를 달리며 매 걸음 (깨끗한 최신 프레임, 관측 DR 프레임 4줄기, 교사 출력 y = T(깨끗한 4프레임 묶음)) 기록.
DR 줄기 = obsdr(가짜 점 포함) 시드 2개 + obsdr2(굴곡·이음새·무반환) 시드 2개, 줄기마다 자기 프레임 이력(실차처럼). 차·상자는 깨끗한·DR 스캔 둘 다에 그려진 그대로.
python collect_sim.py TEACHER_TS DRIVER_TS OUT.npz WORKER N_EP [blind]   (F1/env.sh, F1_BASEMAP=FinalIslandAo_e1; 실차 맞춤 plant는 rf_env_868.sh 훅으로 따로 돌림)"""
import os, sys, math, json, time
os.environ['F1_BASEMAP'] = os.environ.get('F1_BASEMAP', 'FinalIslandAo_e1')
sys.path.insert(0, '/home/rtoslab/workspace/2026-2-rccar/Autonomous-Driving-2026-team2/.local/hj/261215/finalmap/F1')
sys.path.insert(0, '/home/rtoslab/workspace/2026-2-rccar/Autonomous-Driving-2026-team2/.local/hj/261215/finalmap/realgap/fit')
import numpy as np, torch
torch.set_num_threads(1)
import f1_common as C, f1_hyb_eval as H, obsdr, obsdr2
V = C.V; V.set_combo('K9d7')
tp, dp, out, wk, nep = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]); blind = len(sys.argv) > 6 and sys.argv[6] == 'blind'
T = torch.jit.load(tp).eval(); Dv = T if dp == tp else torch.jit.load(dp).eval()
SC = H.scenes(V); rng = np.random.default_rng(9100 + wk)
class Rec:
    def __init__(self, seed):
        self.dr = [obsdr.ObsDR(seed * 10 + 1), obsdr.ObsDR(seed * 10 + 2), obsdr2.ObsDR(seed * 10 + 3), obsdr2.ObsDR(seed * 10 + 4)]
        self.clean = []; self.dirty = [[] for _ in self.dr]; self.y = []; self.ya = []
    def __call__(self, E, obs):
        x = torch.from_numpy(np.asarray(obs, np.float32)[None])
        with torch.no_grad(): y = T(x).numpy().reshape(-1); a = y if Dv is T else Dv(x).numpy().reshape(-1)
        st = E.core.sim.agents[0].state; off = float(E.core.sim.agents[0].lidar_pos_offset)
        pose = (float(st[0]) + off * math.cos(st[4]), float(st[1]) + off * math.sin(st[4]), float(st[4]))
        v = float(np.hypot(E.raw['linear_vels_x'][0], E.raw['linear_vels_y'][0])) if getattr(E, 'raw', None) is not None else 0.
        f = np.asarray(obs[-1080:], np.float32); self.clean.append(f.astype(np.float16)); self.y.append(y)
        for k, d in enumerate(self.dr): self.dirty[k].append(d.frame(f, pose, v).astype(np.float16))
        return float(a[0]), float(a[1])
EP = []; t0 = time.time()
for e in range(nep):
    seed = 1700000 + wk * 1000 + e; u = rng.random(); mp = 'FinalIslandAo_e1' if u < .7 else ('FinalIslandAo_e0' if u < .85 else 'FinalIslandAo_e2')
    kind = 'nom' if rng.random() < .4 else 'dr'
    if blind or rng.random() < .4:
        st = dict(s=float(rng.uniform(0, 42.5)), d=float(rng.uniform(-.1, .1)), dyaw=float(rng.uniform(-.05, .05)), v0=float(rng.choice([0., rng.uniform(1.5, 5.)])))
        opp = None; nm = 'solo'; laps = 3; ms = 1500
    else:
        sc = SC[int(rng.integers(len(SC)))]; st = sc['start']; opp = sc['opp']; nm = sc['name']; laps = 3; ms = 1500
    rec = Rec(seed)
    try: r = C.run_episode(rec, seed, kind, 8., st, laps, exact=False, max_steps=ms, opp=opp, map_name=mp); oc = r['outcome']
    except Exception as ex: oc = 'error:' + repr(ex)[:80]
    n = len(rec.y)
    if n >= 8: EP.append(dict(clean=np.stack(rec.clean), dirty=np.stack([np.stack(d) for d in rec.dirty]), y=np.stack(rec.y).astype(np.float32), meta=json.dumps(dict(seed=seed, map=mp, kind=kind, scene=nm, outcome=oc, n=n))))
    print(wk, e, mp, kind, nm, oc, n, round(time.time() - t0, 1), flush=True)
off = np.cumsum([0] + [len(x['y']) for x in EP])
np.savez(out, clean=np.concatenate([x['clean'] for x in EP]), dirty=np.concatenate([x['dirty'] for x in EP], axis=1), y=np.concatenate([x['y'] for x in EP]), ep_off=off, meta=np.array([x['meta'] for x in EP]))
print('saved', out, 'steps', off[-1], flush=True)
