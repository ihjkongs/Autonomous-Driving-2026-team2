"""(사본 23:05 a_followstop2: 벽 이음새 병합 추가 — 실차 F65 72·113 s 정지 = 벌어진 벽 틈 조각을 차로 봄(REALGAP_2250 8절). 후보 조각의 양 끝점에서 바깥쪽 seam_w빔 안에 끝점과 ≤ seam_d m인 점이 있으면 벽으로 봄. 원본 a_followstop.py는 그대로.)
팔로잉(규칙형) · 지름길 A = 안쪽 블라인드 TS(F19 등) + 앞차 거리로 속도 상한 + 가까우면 정지 (12/16 18:05, 사용자 "추월하지 말고 따라가라, 비켜 갈 수 없으면 멈추면 됨").
학습 없음, 상태 없음. 조향 = 안쪽 TS 그대로(옆으로 비켜 가지 않음 → 추월 경로를 만들지 않음).
앞차 감지 = detector 규칙 B(F1/f1_wrapB.CarCapB.detect_r, 읽기 전용 import: 양쪽 끊김, 폭 0.2–0.7 m)를 10 m clamp 뒤 4프레임 각각에 돌려 >= kmin 프레임이면 감지,
d = 감지된 가장 최신 프레임의 거리(가장 가까운 점).
18:55: 가까운 창 추가 — {near_r} m 안은 ±{near_b}°까지 셈(헤어핀 안 정지차). 18:35: 통로 조건 추가 — 가장 가까운 점의 옆 위치 |r·sin θ| ≤ c0 + c1·r 인 차만 셈(지름길 갈림길에서 다른 길의 차에 서지 않게; 시뮬 brake_S1에서 다른 길 정지차에 멈춤).
상한 cap(d) = sqrt(2·a·(d − d_stop)) (a = 제동 가정 감속, d_stop = 멈출 거리), 속도 = min(안쪽, cap); 결과가 v_cut 미만이면 0(정지 — 1 m/s 아래로 기는 구간 없음).
감지 없으면 안쪽 그대로(1.1–8). 메타데이터 min_speed = 0(정지 명령을 노드가 받도록; 실차 노드는 메타데이터 범위 밖이면 거부).
python a_followstop.py IN.ts OUT.ts [rwin a d_stop]"""
import sys, json, hashlib, math
from pathlib import Path
from typing import List
import torch
from torch import nn
sys.path.insert(0, '/home/rtoslab/workspace/2026-2-rccar/Autonomous-Driving-2026-team2/.local/hj/261215/finalmap/F1')
from f1_wrapB import CarCapB


class FollowStop(nn.Module):
    def __init__(self, inner, rwin: float = 5., bwin: float = 35., kmin: int = 2, a: float = 3.5, d_stop: float = .5, v_cut: float = 1.0, vmax: float = 8., c0: float = .4, c1: float = .15, near_r: float = 2., near_b: float = 60., seam_d: float = .15, seam_w: int = 30):
        super().__init__(); self.inner = inner; self.det = CarCapB(nn.Identity(), .6, 2.5, 8., rwin, bwin, vmax)
        self.rwin = float(rwin); self.kmin = int(kmin); self.a = float(a); self.d_stop = float(d_stop); self.v_cut = float(v_cut); self.vmax = float(vmax); self.c0 = float(c0); self.c1 = float(c1); self.near_r = float(near_r); self.near_b = math.radians(near_b); self.seam_d = float(seam_d); self.seam_w = int(seam_w)

    def det_c(self, sc: torch.Tensor) -> float:      # f1_wrapB.CarCapB.detect_r 사본 + 통로 조건(원본 파일은 그대로)
        D = self.det; n = sc.shape[0]; d = (sc[1:] - sc[:-1]).abs(); thr = .25 + .03 * torch.minimum(sc[:-1], sc[1:])
        br = (d > thr).to(torch.int64); sid = torch.cat([torch.zeros(1, dtype=torch.int64, device=sc.device), torch.cumsum(br, 0)])
        S = int(sid[-1].item()) + 1; idx = torch.arange(n, device=sc.device)
        big = torch.full([S], 1e9, device=sc.device, dtype=sc.dtype); a = torch.full([S], n, dtype=torch.int64, device=sc.device).scatter_reduce(0, sid, idx, 'amin')
        b = torch.full([S], -1, dtype=torch.int64, device=sc.device).scatter_reduce(0, sid, idx, 'amax')
        rm = big.scatter_reduce(0, sid, sc, 'amin'); rM = torch.full([S], -1e9, device=sc.device, dtype=sc.dtype).scatter_reduce(0, sid, sc, 'amax')
        ismin = sc == rm[sid]; j = torch.full([S], n, dtype=torch.int64, device=sc.device).scatter_reduce(0, sid, torch.where(ismin, idx, torch.full_like(idx, n)), 'amin')
        ln = b - a + 1; sa = sc[a]; sb = sc[b]
        w = torch.hypot(sb * D.cs[b] - sa * D.cs[a], sb * D.sn[b] - sa * D.sn[a])
        jl = torch.where(a > 0, sc[(a - 1).clamp(min=0)] - rM, torch.full_like(rM, -9.)); jr = torch.where(b < n - 1, sc[(b + 1).clamp(max=n - 1)] - rM, torch.full_like(rM, -9.))
        tj = D.th[j.clamp(max=n - 1)]
        ok = (ln >= 5) & (rm <= 12.) & (rm < 29.9) & (tj.abs() <= math.radians(80.)) & (rM - rm <= .65) & (w >= .2) & (w <= .7) & (torch.minimum(jl, jr) > .3)
        far = (rm <= self.rwin) & (tj.abs() <= D.bwin) & ((rm * torch.sin(tj)).abs() <= self.c0 + self.c1 * rm)
        near = (rm <= self.near_r) & (tj.abs() <= self.near_b)       # 18:55: 헤어핀 안 정지차는 가까이서 ±35° 밖(시뮬 stopC_S1+12: 1.6 m에서 46°)
        ok = ok & (far | near)
        best = 1e3
        if bool(ok.any()):
            ids = torch.nonzero(ok).flatten()
            px = sc * D.cs; py = sc * D.sn
            for q in range(ids.shape[0]):
                k = int(ids[q].item()); ia = int(a[k].item()); ib = int(b[k].item())
                seam = False
                lo = max(0, ia - self.seam_w); hi = min(n, ib + 1 + self.seam_w)
                if ia - 1 > lo:
                    dx = px[lo:ia - 1] - px[ia]; dy = py[lo:ia - 1] - py[ia]
                    if bool((torch.hypot(dx, dy) <= self.seam_d).any()): seam = True
                if (not seam) and ib + 2 < hi:
                    dx = px[ib + 2:hi] - px[ib]; dy = py[ib + 2:hi] - py[ib]
                    if bool((torch.hypot(dx, dy) <= self.seam_d).any()): seam = True
                if not seam:
                    r = float(rm[k].item())
                    if r < best: best = r
        return best

    def dists(self, scans: torch.Tensor) -> List[List[float]]:
        x = torch.clamp(scans, max=10.).reshape(-1, 4, 1080); out: List[List[float]] = []
        for i in range(x.shape[0]):
            r: List[float] = []
            for k in range(4): r.append(self.det_c(x[i, k]))
            out.append(r)
        return out

    @torch.jit.export
    def caps(self, scans: torch.Tensor) -> torch.Tensor:
        D = self.dists(scans); c: List[float] = []
        for r in D:
            n = 0; d = 1e3
            for k in range(4):
                if r[k] < 1e3:
                    n += 1; d = r[k]
            f = 1e3
            if n >= self.kmin:
                f = 0.
                if d > self.d_stop: f = (2. * self.a * (d - self.d_stop)) ** .5
            c.append(f)
        return torch.tensor(c, dtype=scans.dtype, device=scans.device)

    def forward(self, scans: torch.Tensor) -> torch.Tensor:
        out = self.inner(scans); cap = self.caps(scans).to(out.dtype)
        sp = torch.minimum(out[:, 1], cap)
        sp = torch.where(sp < self.v_cut, torch.zeros_like(sp), sp).clamp(0., self.vmax)
        return torch.stack([out[:, 0], sp], dim=-1)


def wrap(inp, outp, rwin=5., a=3.5, d_stop=.5, c0=.4, c1=.15, near_r=2., near_b=60.):
    ex = {'metadata.json': ''}; inner = torch.jit.load(str(inp), map_location='cpu', _extra_files=ex); meta = json.loads(ex['metadata.json'] or '{}')
    m = FollowStop(inner, rwin=rwin, a=a, d_stop=d_stop, c0=c0, c1=c1, near_r=near_r, near_b=near_b, vmax=float(meta.get('max_speed', 8.))).eval(); s = torch.jit.script(m)
    meta['min_speed'] = 0.
    meta['hj_follow_stop'] = dict(name='팔로잉(규칙형) · 지름길 A — 앞차 거리로 감속, 가까우면 정지, 추월·비켜 가기 없음 — 실차 확인 전 사용 금지',
                                  rule=f'detector rule B, window {rwin} m ±35°, corridor |lat| <= {c0}+{c1}*r, or within {near_r} m ±{near_b}°, wall-seam merge (endpoint ≤ 0.15 m to a point within 30 beams outside → wall), >= 2 of 4 frames, on 10 m-clamped input', cap=f'sqrt(2*{a}*(d-{d_stop})), < 1.0 -> 0 (stop)',
                                  steering='inner unchanged', stateless=True, inner=str(inp), inner_sha256=hashlib.sha256(Path(inp).read_bytes()).hexdigest(),
                                  min_speed_note='metadata min_speed 0 so the node accepts stop commands; without detection output = inner (>= 1.1)')
    s.save(str(outp), _extra_files={'metadata.json': json.dumps(meta, ensure_ascii=False)})
    g = torch.Generator().manual_seed(0); x = 2. + torch.rand(32, 4320, generator=g) * 28.; L = torch.jit.load(str(outp))
    with torch.no_grad(): a0 = inner(x); b = L(x); c = L(torch.clamp(x, max=10.)); cp = L.caps(x)
    nd = cp > 999.
    return dict(sha256=hashlib.sha256(Path(outp).read_bytes()).hexdigest(), maxdiff_vs_inner_no_det=float((a0 - b)[nd].abs().max()) if bool(nd.any()) else None,
                clamp10_diff=float((b - c).abs().max()), n_det=int((~nd).sum()))


if __name__ == '__main__':
    A = [float(v) for v in sys.argv[3:]]
    print(wrap(sys.argv[1], sys.argv[2], *A))
