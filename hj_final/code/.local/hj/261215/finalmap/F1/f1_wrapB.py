"""F1 앞거리 제동 상한 래퍼 — 감지 = detector 규칙 B (finalmap/detector/README.md: hj_lidar_following_guard_a9._candidate 식,
끊김이 양쪽 모두, 앞 R ≤ 3 m·±35°). 학습 없음, TS 안 후처리만, 상태 없음(최신 프레임 1장).
  d_car = 규칙 B 후보 중 창 안(rm ≤ RWIN, |방위| ≤ BWIN)의 가장 가까운 거리(없으면 제한 없음)
  f(d) = VLOW (d < D0), VLOW + (VTOP − VLOW)(d − D0)/(D1 − D0) (D0 ≤ d < D1), 제한 없음 (d ≥ D1)
  속도 = clamp(min(v, f(d_car)), 1.1, VMAX). 조향 그대로.
python f1_wrapB.py IN.ts OUT.ts [D0=.6] [D1=2.5] [VTOP=8] [RWIN=3] [BWIN=35]
python f1_wrapB.py selftest      (규칙 B numpy 원본 사본과 TS 감지 거리 비교)"""
import sys, json, math, hashlib
from pathlib import Path
import numpy as np, torch
from torch import nn
from typing import List
P0 = dict(break_abs_m=.25, break_rel=.03, range_max_m=12., bearing_max_deg=80., width_min_m=.2, width_max_m=.7, beams_min=5, depth_var_max_m=.65, jump_min_m=.3)
TH = np.linspace(-2.35, 2.35, 1080); COS = np.cos(TH); SIN = np.sin(TH)


def cands_np(sc, p=P0):     # = detector/detcheck_variants.cands with both=True (copy)
    n = len(sc); d = np.abs(np.diff(sc)); thr = p['break_abs_m'] + p['break_rel'] * np.minimum(sc[:-1], sc[1:])
    br = np.flatnonzero(d > thr); i0 = np.r_[0, br + 1]; i1 = np.r_[br, n - 1]; out = []
    for a, b in zip(i0, i1):
        if b - a + 1 < p['beams_min']: continue
        seg = sc[a:b + 1]; rm = float(seg.min())
        if rm > p['range_max_m'] or rm >= 29.9: continue
        j = a + int(np.argmin(seg))
        if abs(TH[j]) > np.deg2rad(p['bearing_max_deg']): continue
        rM = float(seg.max())
        if rM - rm > p['depth_var_max_m']: continue
        w = float(np.hypot(seg[-1] * COS[b] - seg[0] * COS[a], seg[-1] * SIN[b] - seg[0] * SIN[a]))
        if not p['width_min_m'] <= w <= p['width_max_m']: continue
        jl = sc[a - 1] - rM if a > 0 else -9.; jr = sc[b + 1] - rM if b < n - 1 else -9.
        if min(jl, jr) <= p['jump_min_m']: continue
        out.append((rm, float(TH[j]), w))
    return out


class CarCapB(nn.Module):
    def __init__(self, inner, d0: float = .6, d1: float = 2.5, vtop: float = 8., rwin: float = 3., bwin: float = 35., vmax: float = 8.):
        super().__init__(); self.inner = inner
        th = torch.linspace(-2.35, 2.35, 1080, dtype=torch.float64).float()
        self.register_buffer('th', th); self.register_buffer('cs', torch.cos(th)); self.register_buffer('sn', torch.sin(th))
        self.d0 = float(d0); self.d1 = float(d1); self.vtop = float(vtop); self.rwin = float(rwin); self.bwin = math.radians(bwin); self.vmax = float(vmax)

    def detect(self, sc: torch.Tensor) -> float:
        return self.detect_r(sc, self.rwin)

    def detect_r(self, sc: torch.Tensor, rwin: float) -> float:      # 창 거리를 인자로(속성 안 바꿈 = 상태 없음). 12/16 13:20: 새 텐서는 모두 입력 device(Jetson cuda)
        n = sc.shape[0]; d = (sc[1:] - sc[:-1]).abs(); thr = .25 + .03 * torch.minimum(sc[:-1], sc[1:])
        br = (d > thr).to(torch.int64); sid = torch.cat([torch.zeros(1, dtype=torch.int64, device=sc.device), torch.cumsum(br, 0)])
        S = int(sid[-1].item()) + 1; idx = torch.arange(n, device=sc.device)
        big = torch.full([S], 1e9, device=sc.device, dtype=sc.dtype); a = torch.full([S], n, dtype=torch.int64, device=sc.device).scatter_reduce(0, sid, idx, 'amin')
        b = torch.full([S], -1, dtype=torch.int64, device=sc.device).scatter_reduce(0, sid, idx, 'amax')
        rm = big.scatter_reduce(0, sid, sc, 'amin'); rM = torch.full([S], -1e9, device=sc.device, dtype=sc.dtype).scatter_reduce(0, sid, sc, 'amax')
        ismin = sc == rm[sid]; j = torch.full([S], n, dtype=torch.int64, device=sc.device).scatter_reduce(0, sid, torch.where(ismin, idx, torch.full_like(idx, n)), 'amin')
        ln = b - a + 1; sa = sc[a]; sb = sc[b]
        w = torch.hypot(sb * self.cs[b] - sa * self.cs[a], sb * self.sn[b] - sa * self.sn[a])
        jl = torch.where(a > 0, sc[(a - 1).clamp(min=0)] - rM, torch.full_like(rM, -9.)); jr = torch.where(b < n - 1, sc[(b + 1).clamp(max=n - 1)] - rM, torch.full_like(rM, -9.))
        tj = self.th[j.clamp(max=n - 1)]
        ok = (ln >= 5) & (rm <= 12.) & (rm < 29.9) & (tj.abs() <= math.radians(80.)) & (rM - rm <= .65) & (w >= .2) & (w <= .7) & (torch.minimum(jl, jr) > .3)
        ok = ok & (rm <= rwin) & (tj.abs() <= self.bwin)
        if bool(ok.any()): return float(rm[ok].min().item())
        return 1e3

    def forward(self, scans: torch.Tensor) -> torch.Tensor:
        out = self.inner(scans); x = scans.reshape(-1, 4, 1080)[:, 3, :]; N = x.shape[0]; caps: List[float] = []
        for i in range(N):
            dc = self.detect(x[i]); f = 1e3
            if dc < self.d0: f = 1.1
            elif dc < self.d1: f = 1.1 + (self.vtop - 1.1) * (dc - self.d0) / (self.d1 - self.d0)
            caps.append(f)
        cap = torch.tensor(caps, dtype=out.dtype, device=out.device)
        sp = torch.minimum(out[:, 1], cap).clamp(1.1, self.vmax)
        return torch.stack([out[:, 0], sp], dim=-1)


def wrap(inp, outp, d0=.6, d1=2.5, vtop=8., rwin=3., bwin=35.):
    ex = {'metadata.json': ''}; inner = torch.jit.load(str(inp), map_location='cpu', _extra_files=ex); meta = json.loads(ex['metadata.json'] or '{}')
    m = CarCapB(inner, d0, d1, vtop, rwin, bwin, float(meta.get('max_speed', 8.))).eval(); s = torch.jit.script(m)
    meta['hjF1_carcapB'] = dict(d0=d0, d1=d1, vtop=vtop, rwin=rwin, bwin_deg=bwin, rule='detector rule B (both-side breaks), newest frame', inner_sha256=hashlib.sha256(Path(inp).read_bytes()).hexdigest())
    s.save(str(outp), _extra_files={'metadata.json': json.dumps(meta)})
    return dict(sha256=hashlib.sha256(Path(outp).read_bytes()).hexdigest())


def selftest():
    import os; os.environ['F1_BASEMAP'] = 'FinalIsland'
    m = CarCapB(nn.Identity()); s = torch.jit.script(CarCapB(torch.jit.script(nn.Identity()))); rng = np.random.default_rng(0); bad = 0; n = 0; hits = 0
    for k in range(400):     # synthetic: smooth walls + a box-like bump + far no-return
        sc = 1.5 + 3 * np.abs(np.sin(TH * rng.uniform(.5, 2) + rng.uniform(0, 3)))
        if rng.random() < .7:
            c = int(rng.integers(300, 780)); w = int(rng.integers(6, 60)); sc[c:c + w] = np.minimum(sc[c:c + w], rng.uniform(.4, 3.5))
        sc[rng.random(1080) < .05] = 30.; sc = sc.astype(np.float32)
        ref = [c for c in cands_np(sc.astype(np.float64)) if c[0] <= 3. and abs(c[1]) <= math.radians(35.)]; r = min([c[0] for c in ref], default=1e3)
        t = s.detect(torch.from_numpy(sc)); n += 1; hits += r < 1e3
        if abs(r - t) > 1e-3: bad += 1
    print('selftest', n, 'scans, detections', hits, 'mismatch', bad)


if __name__ == '__main__':
    if sys.argv[1] == 'selftest': selftest()
    else: print(wrap(sys.argv[1], sys.argv[2], *(float(x) for x in sys.argv[3:])))
