"""실차 LiDAR 가감속 인공물 흉내(GATE.md 10절). 학습 환경 사본(hj_env_k9p)과 평가 하네스(narrow_sim) 둘 다 이것 하나를 쓴다.
Art(cfg, rng).frame(scan1080, v, a_lon) -> 바뀐 새 스캔(사본). 최신 1080빔 한 프레임만 받는다(4프레임 이력은 호출하는 쪽이 쌓음).
  바닥 선(제동 a < −1): Markov(1–4프레임 유지), 거리 d, 호 [c − w, c + w] ∩ |φ| ≤ 25°, r = d / cos φ + N(0, 3 cm), 진짜보다 가까울 때만, 4빔 묶음 덮임 p_cov.
  먼 빔 무반사(가속 a > +1): |φ| ≤ 30° · r > 5 m 빔 중 Poisson(λ)개를 2–6빔 덩어리로 30 m.
cfg 키: floor_f (3개: [−3,−1), [−5,−3), < −5 의 목표 비율), d_mode ('accel' | [lo, hi]), drop_lam (2개: (1,3], > 3), on (bool)"""
import math
import numpy as np

ANG = np.linspace(-2.35, 2.35, 1080)
DEG = math.pi / 180
FRONT25 = np.flatnonzero(np.abs(ANG) <= 25 * DEG)
FRONT30 = np.abs(ANG) <= 30 * DEG
COS = np.cos(ANG)

TRAIN = dict(on=True, floor_f=[.214, .334, .334], d_mode='accel', drop_lam=[13.95, 22.35])
MED = dict(on=True, floor_f=[.107, .167, .167], d_mode=[3.0, 4.65], drop_lam=[9.3, 14.9])
STRONG = dict(on=True, floor_f=[.214, .334, .334], d_mode=[2.8, 4.0], drop_lam=[18.6, 29.8])
OFF = dict(on=False)


class Art:
    def __init__(self, cfg, rng):
        self.c = dict(cfg or OFF); self.rng = rng
        self.left = 0; self.d = 0.; self.lo = 0; self.hi = 0; self.pc = 1.
        self.n_floor = 0; self.n_drop = 0; self.frames = 0

    def _f(self, a):
        f = self.c['floor_f']
        return f[0] if a > -3 else (f[1] if a > -5 else f[2])

    def frame(self, scan, v, a):
        self.frames += 1
        x = np.asarray(scan, np.float32).copy()
        if not self.c.get('on'): return x
        rng = self.rng
        # ---- 바닥 선 (제동) ----
        if self.left <= 0 and a < -1.:
            f = self._f(a); q = f / (2.5 * (1. - f))
            if rng.random() < q:
                self.left = int(rng.integers(1, 5))
                dm = self.c['d_mode']
                if dm == 'accel':
                    hi = 5.0 - .25 * (abs(a) - 1.); lo = max(2.8, hi - 1.2); hi = max(hi, lo + .05)
                else:
                    lo, hi = dm
                self.d = float(rng.uniform(lo, hi))
                cdeg = float(rng.normal(0., 5.)); w = float(rng.uniform(5., 20.))
                a0 = max(-25., cdeg - w); a1 = min(25., cdeg + w)
                self.lo = int(np.searchsorted(ANG, a0 * DEG)); self.hi = int(np.searchsorted(ANG, a1 * DEG))
                self.pc = float(rng.uniform(.5, .95))
        elif self.left > 0:
            self.d = max(2.5, self.d - v * .025 * float(rng.uniform(1., 2.5)))
        if self.left > 0:
            idx = np.arange(self.lo, max(self.lo + 1, self.hi))
            keep = np.repeat(rng.random((len(idx) + 3) // 4) < self.pc, 4)[:len(idx)]
            idx = idx[keep]
            if len(idx):
                rf = (self.d / COS[idx] + rng.normal(0., .03, len(idx))).astype(np.float32)
                m = rf < x[idx]; x[idx[m]] = rf[m]; self.n_floor += int(m.sum())
            self.left -= 1
        # ---- 먼 빔 무반사 (가속) ----
        if a > 1.:
            lam = self.c['drop_lam'][0] if a <= 3. else self.c['drop_lam'][1]
            n = int(rng.poisson(lam))
            el = np.flatnonzero(FRONT30 & (x > 5.))
            if n > 0 and len(el):
                n = min(n, len(el)); chosen = set()
                for _ in range(40):
                    if len(chosen) >= n: break
                    j = int(rng.integers(0, len(el))); L = int(rng.integers(2, 7))
                    for t in range(L):
                        jj = j + t
                        if jj < len(el) and len(chosen) < n: chosen.add(int(el[jj]))
                ch = np.fromiter(chosen, int); x[ch] = 30.; self.n_drop += len(ch)
        return x


class ALon:
    """a_lon = EMA(α 0.3) of the speed difference / 0.025 s."""
    def __init__(self): self.v = None; self.a = 0.
    def update(self, v):
        if self.v is not None: self.a += .3 * ((v - self.v) / .025 - self.a)
        self.v = v; return self.a
