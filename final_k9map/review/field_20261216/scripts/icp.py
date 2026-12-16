import pickle, sys, numpy as np
from scipy.spatial import cKDTree
name = sys.argv[1]; K = int(sys.argv[2]) if len(sys.argv) > 2 else 2
d = pickle.load(open(name + '.pkl', 'rb'))
S = d['scan']; th = d['amin'] + d['inc'] * np.arange(S.shape[1])
def pts(r):
    m = (r > 0.12) & (r < 12) & np.isfinite(r)
    p = np.c_[r[m] * np.cos(th[m]), r[m] * np.sin(th[m])]
    return p
def icp(A, B, x0):
    # find T (pose of scan B frame in scan A frame): A ~ R B + t
    tree = cKDTree(A); a, tx, ty = x0
    for it in range(25):
        c, s = np.cos(a), np.sin(a)
        Bt = B @ np.array([[c, s], [-s, c]]) + [tx, ty]
        dist, idx = tree.query(Bt, distance_upper_bound=0.3)
        m = np.isfinite(dist)
        if m.sum() < 30: return None
        P, Q = B[m], A[idx[m]]
        pm, qm = P.mean(0), Q.mean(0)
        H = (P - pm).T @ (Q - qm)
        U, _, Vt = np.linalg.svd(H); R = Vt.T @ U.T
        if np.linalg.det(R) < 0: Vt[1] *= -1; R = Vt.T @ U.T
        an = np.arctan2(R[1, 0], R[0, 0]); t = qm - R @ pm
        done = abs(an - a) < 1e-5 and abs(t[0] - tx) < 1e-5
        a, tx, ty = an, t[0], t[1]
        if done: break
    return a, tx, ty, float(np.median(dist[m])), m.mean()
n = len(S); out = np.full((n, 5), np.nan); x = (0.0, 0.0, 0.0)
P = [pts(S[i])[::2] for i in range(n)]
for i in range(n - K):
    r = icp(P[i], P[i + K], x)
    if r is None: x = (0.0, 0.0, 0.0); continue
    out[i] = r; x = r[:3]
dt = d['scan_t'][K:] - d['scan_t'][:-K]
res = dict(t=d['scan_t'][:-K] + dt / 2, dyaw=out[:-K, 0], dx=out[:-K, 1], dy=out[:-K, 2], dt=dt, med=out[:-K, 3], frac=out[:-K, 4])
pickle.dump(res, open(name + '_icp.pkl', 'wb'))
w = res['dyaw'] / res['dt']; v = np.hypot(res['dx'], res['dy']) / res['dt']
print(name, 'ok', np.isfinite(w).mean(), 'max|w|', np.nanmax(abs(w)), 'v p95', np.nanpercentile(v, 95), 'med fit', np.nanmedian(res['med']))
