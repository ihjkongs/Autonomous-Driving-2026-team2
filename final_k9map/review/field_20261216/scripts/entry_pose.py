"""First bend, how each pass goes in: position and heading measured by laying every scan on the reference drive's scans (wall_shift.py), so a map error cannot enter (read only, no simulation).
Per pass and place (s, m): lat = offset from the centre line (cm, - = towards the outer wall), yaw = heading against the centre line (deg, + = already turned in), wheel speed, model target, steer; last column = smallest clearance of the pass (s 7.5-12).
usage: entry_pose.py REF=BAG:TRACK.npz NAME=BAG:TRACK.npz [...]   (the reference is compared with its own other passes)"""
import sys, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import wall_shift as W, final_bag_check as FB
Z, F = W.Z, W.F; SB = [3, 4, 5, 6, 7, 8, 8.5]
def place(a):
    refs, rb, pb = a; B = W.pts(rb, TH); o = []
    for pa, ra in refs:
        Q, N = W.dense(W.pts(ra, TH)); c, s = np.cos(pa[2]), np.sin(pa[2]); d = pb[:2] - pa[:2]; x, e = W.icp(Q, N, W.cKDTree(Q), B[::2], np.array([c * d[0] + s * d[1], -s * d[0] + c * d[1], pb[2] - pa[2]]))
        if e < .015: o.append(np.r_[W.T(pa)[0] @ x[:2] + pa[:2], pa[2] + x[2]])
    if not o: return None
    o = np.median(o, 0); i = W.CT.query(o[:2])[1]; th = Z.TH[i]; return Z.S[i] + np.cos(th) * (o[0] - Z.cl[i, 0]) + np.sin(th) * (o[1] - Z.cl[i, 1]), -(o[0] - Z.cl[i, 0]) * np.sin(th) + (o[1] - Z.cl[i, 1]) * np.cos(th), np.degrees((o[2] - th + np.pi) % (2 * np.pi) - np.pi)
if __name__ == '__main__':
    ARGS = list(sys.argv[1:]); L = [W.load(a) for a in ARGS]; TH = L[0][3]; A0, S0 = L[0][1], L[0][2]; g0 = np.flatnonzero((A0[:, 1] > 1) & (A0[:, 1] < 11) & (A0[:, 6] < .03))
    for (n, A, SC, _), arg in zip(L, ARGS):
        d = F.load(os.path.expanduser('~/projects/') + arg.split('=')[1].split(':')[0]); T0 = d['scan_t'][0]; R = F.GB.rows(F.GB.connect(d['db']), '/agent/prediction'); pt = np.array([x[0] for x in R]) * 1e-9 - T0; pv = np.array([FB.parse_drive(bytes(x)) for _, x in R]).reshape(-1, 2)[:, 1]
        k = np.flatnonzero((A[:, 1] > 2) & (A[:, 1] < 9.5)); J = []
        for i in k: r = g0[np.argsort(abs(A0[g0, 1] - A[i, 1]) + (9 if n == L[0][0] else 0) * (abs(A0[g0, 0] - A[i, 0]) < 4))[:5]]; J.append(([(A0[q, 3:6], S0[q]) for q in r], SC[i], A[i, 3:6]))
        with W.Pool(12) as p: O = p.map(place, J)
        print('%s\n   %6s %s | clr' % (n, 't', ' '.join('|s%-4g lat yaw  whl  tgt steer' % s for s in SB))); t = A[k, 0]; M = []
        for g in np.split(np.arange(len(k)), np.flatnonzero(np.diff(t) > 3) + 1):
            h = [j for j in g if O[j] is not None]
            if len(h) < 6: continue
            q = np.array([O[j] for j in h]); tt = t[h]; row = []
            for s in SB:
                e = np.argsort(abs(q[:, 0] - s))[:3]; row.append(np.r_[np.median(q[e, 1]) * 100, np.median(q[e, 2]), np.median(A[k[h]][e, 10]), np.interp(np.median(tt[e]), pt, pv), np.median(A[k[h]][e, 12])] if abs(q[e[0], 0] - s) < .5 else np.full(5, np.nan))
            z = np.load(arg.split(':')[1])['A']; w = (z[:, 0] > tt[0]) & (z[:, 0] < tt[-1] + 2.5); c = 100 * z[w, 7].min(); M.append(np.array(row)); print('   %6.1f ' % tt[0] + ' '.join('|%+5.0f %+5.1f %4.2f %4.2f %+.2f' % tuple(v) for v in row) + ' | %4.1f' % c)
        if M: print('   median ' + ' '.join('|%+5.0f %+5.1f %4.2f %4.2f %+.2f' % tuple(v) for v in np.nanmedian(M, 0)))
