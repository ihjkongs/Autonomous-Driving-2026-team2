"""스위치 2 (STRATEGY_1216opp 4절 수정, 12/16 11:40): 상태 없는 TS — 입력 4프레임만 씀.
  0) 입력은 10 m 자름 뒤 값만 씀(감지·두 정책 모두).
  1) 자기 속도 추정·감지 창 R = f1_switch2.SwitchBrake.window 그대로: clip(3 + 0.5·v̂, 3, RMAX) m (RMAX 기본 6).
  2) 넘겨받기: detector 규칙 B(±35°, 거리 ≤ R)가 4프레임 중 ≥ 2.
  3) 넘겨받은 동안 유지(넘겨주기 = 4프레임 모두 넓은 창(R + 1.5 m, ±BWIDE°) 안에 후보 없음): 상태가 없으므로
     처음 안 '넓은 창 ≥ 1'은 실차 bag 오탐 1.3 %(연속 55번)라 버림 → 12/16 11:45: 넓은 창 후보가 4프레임 중 ≥ khold(3)이면 계속 씀
     (bag 0.154 %·연속 6번, bag/sw3npz). 즉 상대 전용 = (좁은 창 ≥ 2) 또는 (넓은 창 ≥ 3).
     → 조향·속도 모두 상대 전용 정책 출력. 아니면 블라인드(FX844M) 출력 그대로.
python f1_switch3.py BLIND.ts OPP.ts OUT.ts [RMAX] [BWIDE]"""
import sys, json, math, hashlib
from pathlib import Path
from typing import List, Tuple
import torch
from torch import nn
from f1_wrapB import CarCapB


class Switch3(nn.Module):
    def __init__(self, blind, opp, rmax: float = 6., bwide: float = 60., extra: float = 1.5, kmin: int = 2, khold: int = 3):
        super().__init__(); self.blind = blind; self.opp = opp
        self.detn = CarCapB(nn.Identity(), rwin=rmax, bwin=35.); self.detw = CarCapB(nn.Identity(), rwin=rmax + extra, bwin=bwide)
        th = torch.linspace(-2.35, 2.35, 1080); self.register_buffer('front', torch.nonzero(th.abs() <= math.radians(45.)).flatten())
        self.rmax = float(rmax); self.extra = float(extra); self.kmin = int(kmin); self.khold = float(khold)

    def window(self, x: torch.Tensor) -> float:
        a = x[0].index_select(0, self.front); b = x[3].index_select(0, self.front)
        ok = (a > .3) & (a < 8.) & (b > .3) & (b < 8.)
        if int(ok.sum().item()) < 30: return 4.
        v = float(torch.median((a[ok] - b[ok]) / .075).item())
        if v < 0. or v > 9.: return 4.
        return min(self.rmax, max(3., 3. + .5 * v))

    @torch.jit.export
    def counts(self, scans: torch.Tensor) -> torch.Tensor:
        """(N,4320) -> (N,2) [좁은 창 감지 프레임 수, 넓은 창 감지 프레임 수]."""
        x = torch.clamp(scans, max=10.).reshape(-1, 4, 1080); out: List[torch.Tensor] = []
        for i in range(x.shape[0]):
            R = self.window(x[i]); cn = 0; cw = 0
            for k in range(4):
                if self.detn.detect_r(x[i, k], R) < 1e3: cn += 1
                if self.detw.detect_r(x[i, k], R + self.extra) < 1e3: cw += 1
            out.append(torch.tensor([float(cn), float(cw)], device=scans.device))   # 12/16 13:20: 입력 device
        return torch.stack(out, 0)

    @torch.jit.export
    def nframes(self, scans: torch.Tensor) -> torch.Tensor:
        """f1_common.HybCtrl 호환: 상대 전용으로 넘긴 판이면 4, 아니면 좁은 창 감지 수(< 2)."""
        c = self.counts(scans); sw = (c[:, 0] >= self.kmin) | (c[:, 1] >= self.khold)
        return torch.where(sw, torch.full_like(c[:, 0], 4.), c[:, 0]).to(torch.int64)

    def forward(self, scans: torch.Tensor) -> torch.Tensor:
        s = torch.clamp(scans, max=10.)
        a = self.blind(s); b = self.opp(s); c = self.counts(s); sw = (c[:, 0] >= self.kmin) | (c[:, 1] >= self.khold)
        return torch.where(sw.unsqueeze(1), b, a)


def build(blind_ts, opp_ts, out, rmax=6., bwide=60.):
    bl = torch.jit.load(blind_ts, map_location='cpu').eval(); op = torch.jit.load(opp_ts, map_location='cpu').eval()
    m = torch.jit.script(Switch3(bl, op, rmax, bwide).eval())
    ex = {'metadata.json': ''}; torch.jit.load(blind_ts, map_location='cpu', _extra_files=ex); meta = json.loads(ex['metadata.json'] or '{}')
    meta['hj_switch3'] = dict(blind=str(blind_ts), blind_sha256=hashlib.sha256(Path(blind_ts).read_bytes()).hexdigest(), opp=str(opp_ts),
                              opp_sha256=hashlib.sha256(Path(opp_ts).read_bytes()).hexdigest(), rmax=rmax, bwide=bwide, extra=1.5, kmin=2,
                              rule='input clamp 10 m; R = clip(3 + 0.5 v_hat, 3, rmax); opp policy if ruleB(+-35deg, <= R) in >= 2 of 4 frames or ruleB(+-bwide, <= R + 1.5) in >= 3 of 4')
    torch.jit.save(m, out, _extra_files={'metadata.json': json.dumps(meta)}); return m


if __name__ == '__main__':
    a = sys.argv; build(a[1], a[2], a[3], float(a[4]) if len(a) > 4 else 6., float(a[5]) if len(a) > 5 else 60.); print('ok', a[3])
