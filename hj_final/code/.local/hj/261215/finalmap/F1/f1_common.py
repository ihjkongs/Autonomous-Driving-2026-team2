"""F1 (12/15) shared helpers: start poses S1/S2, R8 plant per job, section times from an env log, episode runner for any controller.
Import AFTER setting env F1_BASEMAP=FinalIsland (f1_env reads it at import)."""
import json, os, math
from pathlib import Path
import numpy as np
os.environ.setdefault('F1_BASEMAP', 'FinalIsland')
import f1_env as V
HJ = Path('/home/rtoslab/workspace/2026-2-rccar/Autonomous-Driving-2026-team2/.local/hj')
SEC = json.loads((HJ / ('261215/finalmap/Aroute/a_sections.json' if V.AROUTE else '261215/finalmap/sections.json')).read_text())   # 12/16 FSWA: 지름길 A면 A 구간표
STARTS = {k: float(v['s_m']) for k, v in SEC['start_points'].items()}          # S1 0.0, S2 26.49
BND = SEC['boundaries_s_m']
# section edges along the centreline (s, name of the section that STARTS there), in lap order from s = 0
EDGES = [(0., '1a_직선1앞'), ((BND['A_start'], '2_A지름길') if V.AROUTE else (BND['B_start'], '2_B바깥길')), (BND['straight2_start'], '3_직선2'), (BND['hairpin1_start'], '4_헤어핀1'),
         (BND['hairpin2_start'], '5_헤어핀2'), (BND['hairpin3_start'], '6_헤어핀3'), (BND['straight1_start'], '7_직선1뒤')]


def plant(kind, seed):
    """'nom' -> R8 nominal; 'dr' -> R8.sample(default_rng(seed)). returns (plant dict w/o lon, lon dict)."""
    rng = np.random.default_rng(int(seed))
    if kind == 'weakcar':                                        # 12/16 GATE 추가 5: 약한 차 = R8 nominal에 acap 8.0 · 조향 끝 0.51 · 감속 5.0
        p = V.R8.nominal(acap=8.0, dmax=0.51, r8_deceleration=5.0); return p, dict(p.pop('lon'))
    p = V.R8.nominal() if kind in ('nom', 'knom') or kind.startswith('weak') else V.R8.sample(rng)
    lon = dict(p.pop('lon'))
    if kind == 'knom': dk = 5.0                                   # F1k (12/15 23:15 정정): plant decel nominal 5, DR U(4, 6) (23:05판 4 / U(2.5,5)는 교사 탐색에만 씀)
    elif kind == 'kdr': dk = float(rng.uniform(4.0, 6.0))
    elif kind == 'k4nom': dk = 4.0
    elif kind == 'k4dr': dk = float(rng.uniform(2.5, 5.0))
    elif kind.startswith('weak'): dk = float(kind[4:])              # 'weak2.5' / 'weak3.5': R8 nominal with plant decel 2.5 / 3.5 (info)
    else: dk = None
    if dk is not None: lon['r8_deceleration'] = dk; lon['deceleration'] = dk
    return p, lon


def steer_band_rms(log, lo=2.5, hi=5.0, vmin=3.):
    """12/15 23:05 P4: issued steering in fast parts (v > vmin), band-pass lo-hi Hz (40 Hz, butter 2 sosfiltfilt per segment >= 2 s), rms rad."""
    from scipy import signal
    L = np.asarray(log, float)
    if len(L) < 100: return None
    st = L[:, 6]; v = L[:, 5]; idx = np.where(v > vmin)[0]
    if len(idx) < 80: return None
    sos = signal.butter(2, [lo, hi], btype='band', fs=40., output='sos'); parts = []
    for seg in np.split(idx, np.where(np.diff(idx) > 1)[0] + 1):
        if len(seg) >= 80: parts.append(signal.sosfiltfilt(sos, st[seg]))
    return round(float(np.sqrt(np.mean(np.concatenate(parts) ** 2))), 4) if parts else None


def sec_times(log, s0):
    """log rows (t, x, y, ...) from Env97s.log; s0 = start s. Unwrapped progress via centreline projection; returns list per completed
    section crossing: (lap_index, section_name, duration_s). Sections are measured between consecutive edge crossings."""
    L = np.asarray(log, float)
    if len(L) < 10: return []
    xy = L[:, 1:3]; CL = V.CL; d2 = ((CL[None, :, :] - xy[:, None, :]) ** 2).sum(-1); s = V.ARC[:-1][d2.argmin(1)]
    ds = np.diff(s); ds = (ds + V.TL / 2) % V.TL - V.TL / 2; prog = np.r_[0., np.cumsum(ds)] + s[0]
    t = L[:, 0]; out = []; lastt = None; lastn = None
    edges = sorted(EDGES)
    # absolute edge positions along unwrapped progress
    k0 = math.floor(prog[0] / V.TL) - 1; marks = []
    for k in range(k0, k0 + int(prog[-1] / V.TL) + 3):
        for e, nm in edges: marks.append((k * V.TL + e, nm, k))
    marks.sort()
    for pos, nm, k in marks:
        if pos <= prog[0] or pos > prog[-1]: continue
        i = int(np.searchsorted(prog, pos)); tc = float(t[i])
        if lastt is not None: out.append((lastk, lastn, round(tc - lastt, 3)))
        lastt, lastn, lastk = tc, nm, k
    return out


def outer_margins(log):
    """approx. outer-side margin per section (info, 12/15 22:50): car centre lateral offset d vs centreline width on the OUTER side of the local
    centreline curvature (|kappa| > .3 only): margin = w_outer - |d toward outer| - 0.145 (half body width; body length / yaw ignored). min per section name."""
    L = np.asarray(log, float)
    if len(L) < 10: return {}
    xy = L[:, 1:3]; CL = V.CL; d2 = ((CL[None, :, :] - xy[:, None, :]) ** 2).sum(-1); i = d2.argmin(1)
    t = V.CLOSED[i + 1] - V.CLOSED[i]; t = t / np.linalg.norm(t, axis=1, keepdims=True); dv = xy - CL[i]; d = t[:, 0] * dv[:, 1] - t[:, 1] * dv[:, 0]
    k = V.KAPPA[i]; m = np.abs(k) > .3; out = {}
    marg = np.where(k > 0, V.WR[i] + d, V.WL[i] - d) - .145; s = V.ARC[:-1][i]
    edges = sorted(EDGES)
    for j in np.where(m)[0]:
        nm = [n for e, n in edges if e <= s[j]][-1]; out[nm] = min(out.get(nm, 9.), float(marg[j]))
    return {k_: round(v, 3) for k_, v in sorted(out.items())}


def run_episode(ctrl, seed, kind, cap, start, laps, dr=None, exact=True, max_steps=None, pseed=None, opp=None, combo='K9d7', map_name=None):
    """ctrl: callable(E, obs) -> (steer, speed) (teacher or TS). start: 'S1'/'S2' or dict. Returns result dict (+ sections, offroute)."""
    pl, lon = plant(kind, seed if pseed is None else pseed)
    st = dict(s=STARTS[start], d=0., dyaw=0., v0=0.) if isinstance(start, str) else start
    V.set_combo(combo); E = V.Env97s()
    obs = E.reset(seed, pl, float(cap), lon=lon, laps=laps, exact_clr=exact, start=st, train_term=False, max_steps=max_steps, dr=dr or {}, map_name=map_name or (V.MAP if V.AROUTE else 'FinalIsland'), opp=opp)   # 12/16 FSWA: 지름길 A면 A 지도
    if hasattr(ctrl, 'bind'): ctrl.bind(E)
    try:
        while not E.done:
            a, b = ctrl(E, obs); obs, r, term, trunc, info = E.step(a, b)
        res = E.result(); res['offroute'] = E.outcome == 'offroute'; res['sections'] = sec_times(E.log, st['s'])
        if hasattr(ctrl, 'stats'): res.update(ctrl.stats())
        if opp: res.update(opp_kind=opp['kind'], opp_contact=E.opp_contact, opp_passed=bool(getattr(E, 'opp_passed', False)), opp_rel=getattr(E, 'opp_rel', None))
        res['acap'] = lon.get('acap'); res['plant'] = kind; res['outer_margin'] = outer_margins(E.log); res['combo'] = combo; res['st_band_rms'] = steer_band_rms(E.log)
        L = np.asarray(E.log, float); res['vmax_issued'] = round(float(L[:, 9].max()), 3) if len(L) else None
        return res
    finally: E.close()


class TeacherCtrl:
    def __init__(self, tp, cap):
        self.tp = dict(tp); self.tp['vmax'] = min(float(self.tp.get('vmax_f', 1.10)) * float(cap), 8.0); self.tp.pop('vmax_f', None)
    def bind(self, E):
        import f1_teacher as FT
        self.t = FT.TeacherF1(E.core.track, dict(E.kw), self.tp); self.t.agent = E.core.sim.agents[0]
    def __call__(self, E, obs): return self.t.act(E.raw)


class HybCtrl:
    """hybrid TS (f1_hybrid): also counts response-mode steps and mode switches via the TS's own nframes()."""
    def __init__(self, path):
        import torch; torch.set_num_threads(1); self.torch = torch; self.m = torch.jit.load(str(path), map_location='cpu').eval(); self.n = 0; self.r = 0; self.sw = 0; self.last = None
    def __call__(self, E, obs):
        x = self.torch.from_numpy(obs[None])
        with self.torch.inference_mode(): a = self.m(x).numpy().reshape(-1); k = int(self.m.nframes(x)[0])
        mode = k >= self.m.kmin; self.n += 1; self.r += mode; self.sw += (self.last is not None and mode != self.last); self.last = mode
        return float(a[0]), float(a[1])
    def stats(self): return dict(steps_ctrl=self.n, resp_frac=round(self.r / max(1, self.n), 4), switches=self.sw)


class TSCtrl:
    def __init__(self, path, wrap=None):
        import torch; torch.set_num_threads(1); self.torch = torch
        self.m = torch.jit.load(str(path), map_location='cpu').eval()
    def __call__(self, E, obs):
        with self.torch.inference_mode(): a = self.m(self.torch.from_numpy(obs[None])).numpy().reshape(-1)
        return float(a[0]), float(a[1])
