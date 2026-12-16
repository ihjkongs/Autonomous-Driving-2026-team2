"""Whole-drive scan-to-map track of a field bag (read only): lap times at s=0 crossings, per-lap minimum body clearance with place, speed and
steer, close-stop places, and a per-s table (clearance, wheel speed, command, steer) over all clean laps.
Pose is tracked frame to frame (local refinement of localize.py's score), global search at the start and when the fit gets bad.
usage: lap_profile.py BAG [STRIDE] ; saves nothing unless OUT=path.npz is set"""
import os, sys, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import localize as Z
F = Z.F; X0, X1, HW = F.BOX
def refine(b, p, sp):
    sp = np.array(sp); v = None
    for _ in range(6):
        g = np.stack(np.meshgrid(*[np.linspace(-1, 1, 5)] * 3), -1).reshape(-1, 3) * sp + b; v = Z.score(g, p); b = g[np.argmin(v)]; sp = sp * .5
    return b, float(v.min())
def track(d, K):
    th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); t = d['scan_t'] - d['scan_t'][0]; vw = np.interp(d['scan_t'], d['odom_t'], d['odom_v'])
    on = np.flatnonzero(vw > .3); out = []; pb = None; pv = np.zeros(3); n = 0
    for i in range(on[0], on[-1] + 1, K):
        r = d['scan'][i].astype(float); ok = (r > .06) & (r < 10) & np.isfinite(r); p = np.c_[r * np.cos(th), r * np.sin(th)][ok][::7]; e = 1.
        if pb is not None:
            b, e = refine(pb + pv, p, [.12, .12, math.radians(8)])
            if e > .045: b2, e2 = refine(pb, p, [.4, .4, math.radians(20)]); b, e = (b2, e2) if e2 < e else (b, e)
        if e > .06: _, _, b, e = Z.loc(r, th); n += 1; pv = np.zeros(3)
        else: pv = np.clip(b - pb, -.5, .5)
        pb = b; k = np.argmin(np.hypot(*(Z.cl - b[:2]).T)); lat = -(b[0] - Z.cl[k, 0]) * math.sin(Z.TH[k]) + (b[1] - Z.cl[k, 1]) * math.cos(Z.TH[k])
        x = r * np.cos(th); y = r * np.sin(th); g = (r > .05) & np.isfinite(r)
        c = np.where(g, np.hypot(np.maximum(np.maximum(X0 - x, x - X1), 0), np.maximum(abs(y) - HW, 0)), np.inf); j = np.argmin(c)
        q = d['scan_t'][i]; out.append((t[i], Z.S[k], lat, b[0], b[1], b[2], e, c[j], 1 if y[j] > 0 else -1, x[j], vw[i], np.interp(q, d['drive_t'], d['drive'][:, 1]), np.interp(q, d['drive_t'], d['drive'][:, 0])))
    print('  frames %d, global searches %d, fit p50/p99 %.3f/%.3f m' % (len(out), n, *np.percentile([o[6] for o in out], [50, 99]))); return np.array(out)
if __name__ == '__main__':
    d = F.load(os.path.join(os.path.expanduser('~/projects'), sys.argv[1])); print(sys.argv[1]); A = track(d, int(sys.argv[2]) if len(sys.argv) > 2 else 2)
    if os.environ.get('OUT'): np.savez(os.environ['OUT'], A=A)
    n0 = len(A); A = A[A[:, 6] < .045]; print('  dropped %d frames with a bad map fit (> 4.5 cm)' % (n0 - len(A)))
    t, s = A[:, 0], A[:, 1]; u = np.unwrap(s * 2 * np.pi / Z.L) * Z.L / 2 / np.pi; print('  start s %.1f, driven %.2f laps' % (s[0], (u[-1] - u[0]) / Z.L))
    ks = [k for k in range(int(np.ceil(u.min() / Z.L)), int(u.max() // Z.L) + 1)]; X = [t[np.argmax(u >= k * Z.L)] for k in ks]; print('  lap times (s=0 to s=0):', np.round(np.diff(X), 2).tolist(), 'crossings', np.round(X, 1).tolist())
    lap = np.floor(u / Z.L); f = lambda a: 's %4.1f t %6.2f clr %4.1f cm side %s wheel %.2f cmd %.2f steer %+.2f lat %+.2f' % (a[1], a[0], 100 * a[7], 'L' if a[8] > 0 else 'R', a[10], a[11], a[12], a[2])
    for k in np.unique(lap):
        B = A[lap == k]; B = B[B[:, 10] > .5]
        if len(B): print('  lap %d min: %s | peak wheel %.2f' % (k - lap.min(), f(B[np.argmin(B[:, 7])]), B[:, 10].max()))
    for q, m in d['assist']:
        if 'block' in str(m): print('  close-stop at', f(A[np.argmin(abs(t - (q - d['scan_t'][0])))]))
    print('  s bin: min clr cm (p50 of per-lap minima) side | wheel p50 min-max | cmd p50 | steer p50')
    for a in np.arange(0, Z.L, 2.):
        m = (s >= a) & (s < a + 2) & (A[:, 10] > .5); B = A[m]
        if len(B): pl = [B[lap[m] == k][:, 7].min() for k in np.unique(lap[m])]; z = B[np.argmin(B[:, 7])]; print('   %4.0f  %5.1f (%5.1f) %s | %.2f  %.2f-%.2f | %.2f | %+.2f' % (a, 100 * z[7], 100 * np.median(pl), 'L' if z[8] > 0 else 'R', np.median(B[:, 10]), B[:, 10].min(), B[:, 10].max(), np.median(B[:, 11]), np.median(B[:, 12])))
