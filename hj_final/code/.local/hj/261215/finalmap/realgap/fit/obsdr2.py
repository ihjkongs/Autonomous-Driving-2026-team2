"""obsdr2 (12/17 01:15, 사용자 '다듬는 학습' F73·F74): obsdr.py 사본 — 가까운 가짜 점 묶음을 끔(정지 규칙을 헛걸리게 했던 부분). 벽 판 굴곡·이음새 틈·무반환 0.6 %만.
실차 관측 DR 훅 (12/16 REALGAP 7절). Env97s._pol_obs 를 감싸 매 프레임(최신 1080빔)에 넣고, 바뀐 프레임으로 4프레임 이력을 직접 쌓는다(실차처럼 이력에도 남음).
원본 파일 수정 없음 — apply(V) 를 부른 프로세스(와 fork 자식)에서만 작동. 환경변수 RF_OBS_SCALE(기본 1.0)로 세기 조절.
  벽 판 굴곡: 세계 좌표 1 m 칸마다 위치 U(±4 cm) + 기울기 ±2° (칸 안 ±1.7 cm), 격자는 에피소드마다 15–75° 돌림(벽과 평행 방지), 벽을 따라 칸이 바뀌는 빔 1개에 칸마다 30 % 확률로 이음새 틈(+0.3–1.5 m 투과), 8 m 안 빔만.
  가까운 가짜 점: 프레임마다 묶음(1–3프레임 유지) 확률 0.25, 폭 평균 = 제동(a < -2) 77빔 / 그 밖 33빔 (정면 ±30° 의 7 % / 3 %), 거리 U(1.5, 5) m, 진짜보다 가까울 때만.
  무반환: 진짜 < 10 m 빔의 0.6 % → 30 m."""
import math, os
from collections import deque
import numpy as np
ANG = np.linspace(-2.35, 2.35, 1080); F30 = np.flatnonzero(np.abs(ANG) <= math.radians(30))
SC = float(os.environ.get('RF_OBS_SCALE', '1.0')); GHOST = False   # obsdr2: 가까운 가짜 점 묶음 끔

class ObsDR:
    def __init__(self, seed):
        r = self.r = np.random.default_rng(int(seed) * 31 + 4242)
        self.off = r.uniform(-.04, .04, (128, 128)) * SC; self.tilt = np.tan(np.radians(r.uniform(-2, 2, (128, 128)))) * SC
        self.seam = r.random((128, 128)) < .3 * SC; th = r.uniform(math.radians(15), math.radians(75)); self.cg, self.sg = math.cos(th), math.sin(th); self.sh = r.uniform(0, 1, 2)
        self.h = None; self.left = 0; self.lo = 0; self.hi = 0; self.d = 0.; self.vp = None; self.a = 0.
    def frame(self, x, pose, v):
        x = np.asarray(x, np.float32).copy(); r = self.r
        if self.vp is not None: self.a = .7 * self.a + .3 * (v - self.vp) / .025
        self.vp = v
        px, py, yw = pose; m = x < 8.; idx = np.flatnonzero(m)
        if len(idx):
            a = yw + ANG[idx]; hx = px + x[idx] * np.cos(a); hy = py + x[idx] * np.sin(a)
            u = self.cg * hx + self.sg * hy + self.sh[0]; w = -self.sg * hx + self.cg * hy + self.sh[1]
            gx = np.floor(u).astype(int) % 128; gy = np.floor(w).astype(int) % 128; fx = u - np.floor(u); fy = w - np.floor(w)
            dr = self.off[gx, gy] + self.tilt[gx, gy] * ((fx - .5) + (fy - .5)) * .5
            x0 = x[idx].copy(); x[idx] = np.maximum(.05, x0 + np.clip(dr, -.12, .12))
            cid = gx * 128 + gy; adj = (idx[1:] == idx[:-1] + 1) & (cid[1:] != cid[:-1]) & (np.abs(x0[1:] - x0[:-1]) < .3) & self.seam[gx[:-1], gy[:-1]]
            s_ = idx[1:][adj]
            if len(s_): x[s_] = x[s_] + r.uniform(.3, 1.5, len(s_)).astype(np.float32)
        if GHOST and self.left <= 0 and r.random() < .25 * SC:
            self.left = int(r.integers(1, 4)); w = int(max(4, r.normal(77 if self.a < -2 else 33, 10)))
            c = int(r.integers(F30[0], F30[-1] + 1)); self.lo = max(F30[0], c - w // 2); self.hi = min(F30[-1] + 1, c + w // 2); self.d = float(r.uniform(1.5, 5.))
        if self.left > 0:
            ii = np.arange(self.lo, self.hi); rf = (self.d / np.maximum(np.cos(ANG[ii]), .5) + r.normal(0, .05, len(ii))).astype(np.float32)
            k = rf < x[ii]; x[ii[k]] = rf[k]; self.left -= 1
        dm = (x < 10.) & (r.random(1080) < .006 * SC); x[dm] = 30.
        return x

def apply(V):
    E = V.Env97s
    if getattr(E, '_rf_obs', False): return
    orig_reset, orig_pol = E.reset, E._pol_obs
    def reset(self, seed, *a, **k):
        self._rfo = ObsDR(seed); return orig_reset(self, seed, *a, **k)
    def _pol_obs(self, obs):
        out = orig_pol(self, obs); o = getattr(self, '_rfo', None)
        if o is None: return out
        st = self.core.sim.agents[0].state; off = float(self.core.sim.agents[0].lidar_pos_offset)
        pose = (float(st[0]) + off * math.cos(st[4]), float(st[1]) + off * math.sin(st[4]), float(st[4]))
        v = float(np.hypot(self.raw['linear_vels_x'][0], self.raw['linear_vels_y'][0])) if getattr(self, 'raw', None) is not None else 0.
        f = o.frame(out[-1080:], pose, v)
        nf = len(out) // 1080
        if o.h is None: o.h = deque([f] * nf, maxlen=nf)
        else: o.h.append(f)
        return np.concatenate(list(o.h)).astype(out.dtype)
    E.reset = reset; E._pol_obs = _pol_obs; E._rf_obs = True
