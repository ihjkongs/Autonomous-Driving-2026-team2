"""Which wall moved, and by how much?  Scan against scan, the map is only used to name the place (read only, no simulation).  A scan of the compared drive is laid on a scan of the reference drive taken near the same place (trimmed ICP: the best-fitting 60 % of
the points decide, so a piece of wall that moved shows up as the leftover).  Signed leftover: + = wall further from the track (wider), - = wall moved in, cm, median over scan pairs, by side and centre-line s.
usage: wall_shift.py REF=BAG:TRACK.npz NAME=BAG:TRACK.npz [...]    env ZONES (43:49,2:9 = where the scans are taken), NP (60 pairs per drive and zone)"""
import sys, os, io, contextlib, numpy as np
from multiprocessing import Pool
from scipy.spatial import cKDTree
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, H + '/../../../tools']; import localize as Z
F = Z.F; ZN = [tuple(map(float, z.split(':'))) for z in os.environ.get('ZONES', '43:49,2:9').split(',')]; NP = int(os.environ.get('NP', 60)); CT = cKDTree(Z.cl)
def load(a):
    n, r = a.split('='); b, f = r.split(':')[:2]; d = F.load(os.path.expanduser('~/projects/') + b); sys.argv = ['zone_pass', f]
    with contextlib.redirect_stdout(io.StringIO()): sys.modules.pop('zone_pass', None); import zone_pass as ZP
    A = ZP.A; t = d['scan_t'] - d['scan_t'][0]; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1]); A = A[(A[:, 10] > 1.) & (A[:, 6] < .07)]; return n, A, [d['scan'][np.argmin(abs(t - q[0]))].astype(float) for q in A], th
def pts(r, th, m=7.): ok = np.isfinite(r) & (r > .1) & (r < m); return np.c_[r * np.cos(th), r * np.sin(th)][ok]
def T(x): c, s = np.cos(x[2]), np.sin(x[2]); return np.array([[c, -s], [s, c]]), np.array(x[:2])
def dense(P):
    g = np.hypot(*np.diff(P, axis=0).T); k = g < .25; a, b = P[:-1][k], P[1:][k]; n = np.c_[(b - a)[:, 1], -(b - a)[:, 0]]; L = np.hypot(*n.T); q = L > .004; a, b, n = a[q], b[q], n[q] / L[q, None]; m = np.array([np.median(n[max(0, i - 4):i + 5] * np.sign((n[max(0, i - 4):i + 5] @ n[i]))[:, None], 0) for i in range(len(n))]); m /= np.maximum(np.hypot(*m.T), 1e-6)[:, None]; m *= np.sign((m * a).sum(1))[:, None]; return np.vstack([a * (1 - w) + b * w for w in (0, .33, .67)]), np.vstack([m] * 3)
def icp(Q, N, tr, P, x):
    for it in range(40):
        R, o = T(x); W = P @ R.T + o; e, j = tr.query(W); lim = max(np.quantile(e, .6), .015); k = e <= lim; n = N[j[k]]; r = ((Q[j[k]] - W[k]) * n).sum(1); w = W[k] - o; J = np.c_[n, n[:, 1] * w[:, 0] - n[:, 0] * w[:, 1]]; dx = np.linalg.lstsq(J.T @ J + 1e-4 * np.eye(3), J.T @ r, rcond=None)[0]; x = x + dx
        if abs(dx).max() < 1e-4: break
    return x, np.median(abs(r))
def work(a):
    ra, rb, pa, pb, th = a; A, B = pts(ra, th), pts(rb, th); Q, N = dense(A); tr = cKDTree(Q); c, s = np.cos(pa[2]), np.sin(pa[2]); d = pb[:2] - pa[:2]; x, e = icp(Q, N, tr, B[::2], np.array([c * d[0] + s * d[1], -s * d[0] + c * d[1], pb[2] - pa[2]]))
    if e > .012: return None
    R, o = T(x); W = B @ R.T + o; h, j = tr.query(W); g = ((W - Q[j]) * N[j]).sum(1); ok = (h < .45) & (abs(g) > .8 * h - .02); M = W[ok] @ T(pa)[0].T + pa[:2]; i = CT.query(M)[1]; sd = np.sign(-(M[:, 0] - Z.cl[i, 0]) * np.sin(Z.TH[i]) + (M[:, 1] - Z.cl[i, 1]) * np.cos(Z.TH[i])); sb = np.floor(Z.S[i]).astype(int); return {(q, u): np.median(g[ok][(sd == q) & (sb == u)]) for q in (1, -1) for u in np.unique(sb) if ((sd == q) & (sb == u)).sum() > 8}
if __name__ == '__main__':
    X = [load(a) for a in sys.argv[1:]]; n0, A0, S0, th = X[0]; rng = np.random.default_rng(0); order = [s for s in list(range(44, 51)) + list(range(0, 15))]; print('reference', n0, '| cm, + = wall further out (wider), - = moved in'); print('%-22s' % 's (m)' + ' '.join('%4d' % s for s in order))
    with Pool(12) as p:
        for n, A, SC, _ in X[1:]:
            J = []
            for lo, hi in ZN:
                ia, ib = (np.flatnonzero((q[:, 1] >= lo) & (q[:, 1] <= hi) & (q[:, 6] < m)) for q, m in ((A0, .04), (A, .07)))
                if not len(ia) or not len(ib): continue
                for k in rng.choice(ib, min(NP, len(ib)), replace=False): z = ia[np.argsort(abs(A0[ia, 1] - A[k, 1]))[:6]]; i = rng.choice(z); J.append((S0[i], SC[k], A0[i, 3:6], A[k, 3:6], th))
            R = [r for r in p.map(work, J) if r]
            for q, l in ((1, 'left (inner)'), (-1, 'right (outer)')):
                o = []
                for s in order: v = [r[(q, s)] for r in R if (q, s) in r]; o.append('%+4.0f' % (100 * np.median(v)) if len(v) >= 5 else '   .')
                print('%-9s %-12s' % (n, l) + ' '.join(o) + '  pairs %d/%d' % (len(R), len(J)))
