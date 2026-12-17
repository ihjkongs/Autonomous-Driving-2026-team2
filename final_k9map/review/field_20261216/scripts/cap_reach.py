"""One recorded lap re-timed with other limiter settings (read only, open loop: the model's target speed and steering are taken by driven distance as recorded; the line is not changed).
The wheel response (gain, lag, delay, acceleration ceiling, loss with steering) is first fitted to the recorded command -> wheel speed of the new-model drives of 12/17."""
import sys, os, numpy as np
from scipy.optimize import differential_evolution
R = '/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map'; sys.path[:0] = [R + '/tools']; import field_contact_check as F
def load(bag, a, b, dt=.01):
    d = F.load(os.path.expanduser('~/projects/') + bag); c = F.GB.connect(d['db']); z = d['scan_t'][0]
    P = F.GB.rows(c, '/agent/prediction'); pt = np.array([x[0] for x in P]) * 1e-9 - z; p = np.array([F.FB.parse_drive(bytes(x)) for _, x in P]).reshape(-1, 2)
    g = np.arange(a, b, dt); return g, np.interp(g, d['odom_t'] - z, d['odom_v']), np.interp(g, d['drive_t'] - z, d['drive'][:, 1]), np.interp(g, pt, p[:, 1]), abs(np.interp(g, d['drive_t'] - z, d['drive'][:, 0]))
L6 = load('drive_final_R24a_cson_limit6_a4_d7_cpu_20261217_100318', 14.41, 25.74); L5 = load('drive_final_R24a_cson_limit5_a4_d7_cpu_20261217_100044', 49.35, 85.08)
dt = .01
def step(v, k, s, q): return v + np.clip((q[0] * k - q[4] * s * v - v) / q[1], -q[3], q[2]) * dt
def track(S, q):
    g, w, cm, _, st = S; n = int(round(q[5] / dt)); v = w[0]; o = np.empty(len(g))
    for i in range(len(g)): o[i] = v; j = max(i - n, 0); v = step(v, cm[j], st[j], q)
    return o
cost = lambda q: np.sqrt(np.mean((track(L6, q) - L6[1]) ** 2)) + np.sqrt(np.mean((track(L5, q)[::1] - L5[1]) ** 2))
q = np.array([.988,.26,2.6,9.6,.29,0.])
print('wheel fit: gain %.3f lag %.2f s accel max %.1f brake max %.1f steer loss %.2f delay %.2f s | rms L6 %.2f, L5 %.2f m/s' % (*q, np.sqrt(np.mean((track(L6, q) - L6[1]) ** 2)), np.sqrt(np.mean((track(L5, q) - L5[1]) ** 2))))
def lap(S, cap, a, dec, sc=None, win=None):
    g, w, cm, tg, st = S; D = np.r_[0, np.cumsum(w[:-1] * dt)]; v, k, x, t = w[0], cm[0], 0., 0.; n = int(round(q[5] / dt)); H = [(cm[0], st[0])] * (n + 1); mc = mw = 0.
    W = D[np.searchsorted(g, win)] if win else None
    while x < D[-1] and t < 60:
        s = np.interp(x, D, st); T = min(np.interp(x, D, tg), cap)
        if sc and s > sc[0]: T = min(T, sc[1])
        k = min(max(T, k - dec * dt), k + a * dt); H.append((k, s)); v = max(step(v, *H[-n - 1], q), .3); x += v * dt; t += dt
        if W is not None and W[0] <= x <= W[1]: mc, mw = max(mc, k), max(mw, v)
    return t, mc, mw

g, w, cm, tg, st = L6; D = np.r_[0, np.cumsum(w[:-1] * dt)]; xe = D[np.searchsorted(g, 22.80)]; W = D[np.searchsorted(g, (23.30, 23.90))]
def lap2(cap, a):
    v, k, x, t = w[0], cm[0], 0., 0.; m = ent = mw = mk = 0.
    while x < D[-1]:
        s = np.interp(x, D, st); T = min(np.interp(x, D, tg), cap); k = min(max(T, k - 7 * dt), k + a * dt); v = max(step(v, k, s, q), .3); 
        if x < xe <= x + v * dt: ent = v
        x += v * dt; t += dt; m = max(m, v); mk = max(mk, k)
        if W[0] <= x <= W[1]: mw = max(mw, v)
    return t, m, mk, ent, mw
print('recorded (limit 6): wheel max %.2f, bend entry (s 6.5) %.2f, model target max %.2f' % (w.max(), np.interp(22.80, g, w), tg.max()))
b = lap2(6, 4)
for cap, a in ((6, 4), (6.5, 4), (7, 4), (8, 4), (8.9, 4), (8.9, 2.5), (8.9, 2)):
    r = lap2(cap, a); print('limit %.1f accel %.1f | lap %.2f (%+.2f) | wheel max %.2f, command max %.2f | bend entry %.2f, wheel max in the bend %.2f' % (cap, a, r[0], r[0] - b[0], *r[1:]))
def lap3(cap, a, sc):
    v, k, x, t = w[0], cm[0], 0., 0.; ent = mw = 0.; F_ = 0
    while x < D[-1]:
        s = np.interp(x, D, st); T = min(np.interp(x, D, tg), cap); T = min(T, sc[1]) if s > sc[0] else T
        k = min(max(T, k - 7 * dt), k + a * dt); v = max(step(v, k, s, q), .3)
        if x < xe <= x + v * dt: ent = v
        x += v * dt; t += dt
        if W[0] <= x <= W[1]: mw = max(mw, v)
    return t, ent, mw
print('steering-linked maximum (|steer| above U -> speed at most V)')
for cap, sc in ((6, (.25, 5.)), (7, (.25, 5.)), (8, (.25, 5.)), (8.9, (.25, 5.)), (8.9, (.25, 4.8)), (8.9, (.15, 5.))):
    r = lap3(cap, 4, sc); print('limit %.1f steer>%.2f max %.1f | lap %.2f (%+.2f) | bend entry %.2f, wheel max in the bend %.2f' % (cap, *sc, r[0], r[0] - b[0], *r[1:]))
