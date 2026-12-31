"""R8 plant (12/12, Phase A): simulator vehicle model re-identified from real-car data (fit 12/8 K9 8/4/7 bag 1939; checked on 1943, 1936,
1913 and 12/11 1545). Sim only. Full write-up: PLANT_R8.md (same folder).

Nothing on disk is edited. install() patches, in the running process only:
  * f1tenth_gym.envs.longitudinal.LongitudinalResponse and base_classes.LongitudinalResponse -> R8Lon (asymmetric first-order speed response)
  * RaceCar.update_pose -> steering end stop (dmax) + soft lateral-acceleration cap (acap) on the angle the gym receives
Both act ONLY for an agent whose longitudinal parameter dict carries r8=True (the 'lon' dict built here). Every other plant (PF, TM, ...)
and every opponent car stays bit-identical.

Chain per 25 ms step (steering part = the usual harness / env plant dict, so hj_eval_qual88.drive act='real' and hj_env* run it unchanged):
  steer u -> k*u+b -> lag steer_tau -> x limited to +-dmax -> delta_k = atan(tan(x)/(1+Ku v^2))
          -> tan(delta_k) <- c*tanh(tan(delta_k)/c), c = acap*0.35/v^2      (v = true speed, m/s)
          -> gym delta = atan(tan(delta_k)*(1+.008 v^2)) -> 2-step gym buffer -> single-track model (unchanged)
  speed: policy-side node limiter Lim(a, d) as before -> target s*cs -> R8Lon: delay, first order with time_constant when speeding up /
          time_constant_down when slowing down, clip(-deceleration, +acceleration)   (no extra command slew in the plant)

Usage:
  import plant_real as R8; R8.install()                      # once per process (before env creation; again in spawned workers)
  hj_gate98j: R8.register(G[, {name: plant dict}])          # adds plants 'R8' (nominal) and 'R8lo' (open-loop best acap); lon_for patched
  training env (hj_env*): job['plant'] = R8.sample(rng) or R8.nominal()   (env's lon.update(acceleration=...) is harmless: R8Lon reads r8_*)
"""
import math
import numpy as np

# ---------------- nominal (fit) ----------------
# P = every R8 parameter. Steering part goes to the harness / env plant dict (k, b, Ku, steer_delay, steer_tau, s); acap, dmax and the
# r8_* longitudinal values ride in the 'lon' dict (the gym patches read them from agent.response_parameters).
# steer_delay: the open-loop fit delay of 1 step equals the harness's 1-frame scan delay -> sim steer_delay 0.
P0 = dict(k=1.342, b=-0.036, Ku=0.0585, steer_delay=0, steer_tau=0.031, s=1.10, acap=10.0, dmax=0.543,
          r8_time_constant=0.36, r8_time_constant_down=0.18, r8_delay=0.0, r8_acceleration=8.0, r8_deceleration=6.5)
# DR ranges (uniform) around the nominal
DR = dict(k=(1.26, 1.42), b=(-0.05, -0.02), Ku=(0.03, 0.09), steer_tau=(0.015, 0.045), s=(1.07, 1.13), acap=(8.0, 11.0), dmax=(0.51, 0.60),
          r8_time_constant=(0.28, 0.42), r8_time_constant_down=(0.14, 0.24), r8_deceleration=(5.0, 7.7))
ACAP_OPENLOOP = 8.46          # best open-loop fit (12/8 1939); P0 uses 10.0 = closed-loop calibrated (see PLANT_R8.md)
DR_DELAY_P = 0.3             # r8_delay = 0.025 s (one extra step) with this probability, else 0
LWB = 0.35
STEER_KEYS = ('k', 'b', 'Ku', 'steer_delay', 'steer_tau', 's')


def build(P):
    """parameter dict -> plant dict for hj_eval_qual88.drive kwargs / hj_env* job['plant'] (+ 'lon', 'delay' 1 = scan delay)."""
    p = {k: P[k] for k in STEER_KEYS}; p['steer_delay'] = int(p['steer_delay']); p['delay'] = 1
    L = {k: float(P[k]) for k in P if k.startswith('r8_')}
    p['lon'] = dict(acceleration=L['r8_acceleration'], deceleration=L['r8_deceleration'], time_constant=L['r8_time_constant'], delay=L['r8_delay'],
                    command_acceleration=50., command_deceleration=50., r8=True, acap=float(P['acap'] or 0.), dmax=float(P.get('dmax') or 0.),
                    r8_Ku=float(P['Ku']), **L)
    return p


def nominal(**over):
    P = dict(P0); P.update(over); return build(P)


def sample(rng, scale=1.0, base=None):
    """DR draw (uniform in DR, ranges shrunk around the nominal by `scale`). Returns a plant dict like nominal()."""
    P = dict(base or P0)
    for k, (lo, hi) in DR.items():
        if P.get(k) is None: continue
        P[k] = float(P[k] + scale * (rng.uniform(lo, hi) - P[k]))
    P['r8_delay'] = 0.025 if rng.random() < DR_DELAY_P * scale else 0.0
    return build(P)


# ---------------- runtime patches ----------------
class R8Lon:
    """Same interface as f1tenth_gym LongitudinalResponse. For configs without r8=True it is exactly the original class."""
    def __new__(cls, config, timestep):
        if not config.get('r8'):
            return _ORIG_LON(config, timestep)
        return super().__new__(cls)

    def __init__(self, config, timestep):
        self.dt = float(timestep)
        self.tau_up = float(config['r8_time_constant']); self.tau_dn = float(config['r8_time_constant_down'])
        self.acc = float(config['r8_acceleration']); self.dec = float(config['r8_deceleration']); self.delay = float(config['r8_delay'])
        self.delay_steps = int(math.ceil(self.delay / self.dt - 1e-12))
        self.reset()

    def reset(self):
        from collections import deque
        self.first = True; self.queue = deque([0.0] * self.delay_steps)

    def update(self, target, velocity):
        if not math.isfinite(target) or target < 0 or not math.isfinite(velocity):
            raise ValueError('Response model requires a finite forward speed target')
        self.first = False
        self.queue.append(float(target)); d = self.queue.popleft()
        e = d - velocity; a = e / (self.tau_up if e > 0 else self.tau_dn)
        return max(-self.dec, min(self.acc, a))


_ORIG_LON = None; _ORIG_UPDATE = None


def grip_steer(raw, v, acap, dmax=0., Ku=0.):
    """gym steering angle from the harness (= atan(tan(x)(1+.008v^2)/(1+Ku v^2)), x = lagged k*u+b) -> R8 angle:
    x limited to +-dmax (servo/linkage end stop), then the soft lateral-acceleration cap."""
    if not acap and not dmax: return raw
    g = 1. + .008 * v * v; tdk = math.tan(raw) / g
    if dmax:
        lim = math.tan(dmax) / (1. + Ku * v * v); tdk = max(-lim, min(lim, tdk))
    if acap and v >= 0.5:
        c = acap * LWB / (v * v); tdk = c * math.tanh(tdk / c)
    return math.atan(tdk * g)


def install():
    """idempotent; patch the gym classes in this process."""
    global _ORIG_LON, _ORIG_UPDATE
    import f1tenth_gym.envs.longitudinal as LM
    import f1tenth_gym.envs.base_classes as BC
    if getattr(BC.RaceCar, '_r8', False): return
    _ORIG_LON = LM.LongitudinalResponse
    LM.LongitudinalResponse = R8Lon; BC.LongitudinalResponse = R8Lon
    _ORIG_UPDATE = BC.RaceCar.update_pose

    def update_pose(self, raw_steer, vel):
        rp = self.response_parameters
        if rp and rp.get('r8'):
            raw_steer = grip_steer(float(raw_steer), float(self.state[3]), float(rp.get('acap') or 0.), float(rp.get('dmax') or 0.), float(rp.get('r8_Ku', 0.)))
        return _ORIG_UPDATE(self, raw_steer, vel)
    BC.RaceCar.update_pose = update_pose; BC.RaceCar._r8 = True


def register(G, variants=None):
    """hj_gate98j module G: add plants 'R8' (+ named variants {name: plant dict}) and make lon_for return the plant's own LON for them."""
    install()
    G._R8LON = getattr(G, '_R8LON', {})
    base = {'R8': nominal(), 'R8lo': nominal(acap=ACAP_OPENLOOP)}
    for name, p in base.items():
        G.PLANTS[name] = {k: v for k, v in p.items() if k not in ('lon', 'delay')}; G._R8LON[name] = p['lon']
    for name, p in (variants or {}).items():
        G.PLANTS[name] = {k: v for k, v in p.items() if k not in ('lon', 'delay')}; G._R8LON[name] = p['lon']
    if not getattr(G, '_r8_lon_for', False):
        old = G.lon_for
        def lon_for(pn, k, _old=old):
            return dict(G._R8LON[pn]) if pn in G._R8LON else _old(pn, k)
        G.lon_for = lon_for; G._r8_lon_for = True
    return G
