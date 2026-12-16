"""Steady map poses for a replay (read only): the scan-to-map fit is loose ALONG the long straight (s 44 to 6), where the walls look the
same everywhere, so the pose jumps forward and back there. The progress along the centre line is re-estimated from both the fits (trusted
in the bends, hardly on the straight) and the integrated wheel speed; the pose is then moved along the track to that progress. The
sideways position and the heading stay those of the fit. Frames with a bad fit are interpolated. For pictures and gaps, not for speeds.
usage: smooth_track.py TRACK.npz T0 T1 OUT.npz"""
import sys, os, numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sl
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import localize as Z
A = np.load(sys.argv[1])['A']; T0, T1 = float(sys.argv[2]), float(sys.argv[3]); A = A[(A[:, 0] >= T0) & (A[:, 0] <= T1)].copy(); t = A[:, 0]; n = len(A); v = np.maximum(A[:, 10], 0)
k = np.array([np.argmin(np.hypot(*(Z.cl - p).T)) for p in A[:, 3:5]]); s = Z.S[k] + (A[:, 3] - Z.cl[k, 0]) * np.cos(Z.TH[k]) + (A[:, 4] - Z.cl[k, 1]) * np.sin(Z.TH[k])
good = A[:, 6] < .045; straight = (s > 43.5) | (s < 5.8); dt = np.diff(t); step = .5 * (v[1:] + v[:-1]) * dt; g = .97; u = np.empty(n); u[0] = s[0]; miss = 0      # forward pass first, so that no lap is lost: wheel speed, corrected by the fits
for i in range(1, n):
    u[i] = u[i - 1] + g * step[i - 1]; r = (s[i] - u[i] + Z.L / 2) % Z.L - Z.L / 2
    if good[i] and (abs(r) < 3. or miss > 30): u[i] += r * (.05 if straight[i] and miss <= 30 else .6); miss = 0
    elif good[i]: miss += 1
w0 = np.where(good, np.where(straight, 1 / 1.5, 1 / .08), 1e-3); w = w0.copy()
for it in range(12):
    z = s + np.round((u - s) / Z.L) * Z.L; r = z - u; w = w0 / np.sqrt(1 + (r / np.where(straight, 1.5, .25)) ** 2) if it else np.where(abs(r) < 8, w0, 1e-3)
    ws = 1 / (.02 + .06 * step / 1.); D = sp.diags([-ws, ws], [0, 1], shape=(n - 1, n)); H = sp.vstack([sp.diags(w), D]).tocsc(); u = sl.spsolve((H.T @ H).tocsc(), H.T @ np.r_[w * z, ws * g * step]); d = np.diff(u); g = np.clip(np.median(d[step > .05] / step[step > .05]), .85, 1.15)
z = s + np.round((u - s) / Z.L) * Z.L; e = u - z; bad = ~good | (abs(e) > 2.5); B = A.copy(); th = np.interp(k, np.arange(len(Z.TH)), np.unwrap(Z.TH))
B[:, 3] += e * np.cos(th); B[:, 4] += e * np.sin(th); hd = np.unwrap(A[:, 5]); ok = ~bad
for c, y in ((3, B[:, 3]), (4, B[:, 4]), (5, hd)): B[bad, c] = np.interp(t[bad], t[ok], (np.unwrap(A[ok, 5]) if c == 5 else y[ok]))
B[:, 1] = u % Z.L; B[bad, 6] = .05; B[:, 2] = [(-(p[0] - Z.cl[q, 0]) * np.sin(Z.TH[q]) + (p[1] - Z.cl[q, 1]) * np.cos(Z.TH[q])) for p, q in ((p, np.argmin(np.hypot(*(Z.cl - p).T))) for p in B[:, 3:5])]
np.savez(sys.argv[4], A=B, u=u); print('frames %d, bad fits interpolated %d, progress/wheel distance %.3f, moved along: straight p50/p95 %.2f/%.2f m, elsewhere %.2f/%.2f m, laps %.2f' % (n, bad.sum(), g, *np.percentile(abs(e[straight & ok]), [50, 95]), *np.percentile(abs(e[~straight & ok]), [50, 95]), (u[-1] - u[0]) / Z.L))
c = np.arange(np.ceil(u[0] / Z.L), np.floor(u[-1] / Z.L) + 1); x = np.interp(c * Z.L, u, t); print('s=0 crossings', np.round(x, 2).tolist(), 'laps', np.round(np.diff(x), 2).tolist())
