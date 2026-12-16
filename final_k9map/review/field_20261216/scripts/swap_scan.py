"""Which part of the scan makes the model slow down? (read only, open loop on recorded scans, no driving simulation)  Frames of two drives are paired by the distance left to the first bend (straight_run.py anchors). The model gets drive B's scans
with one angle sector replaced by drive A's at the same distance, and the speed target is compared.   usage: swap_scan.py MODEL.ts X0 X1 A=BAG:TRACK:ANCHOR[,ANCHOR..] B=BAG:TRACK:ANCHOR[,..]"""
import sys, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import real_vs_sim_scan as X
Z, GB, F = X.Z, X.GB, X.Z.F; GW = 1.12; N = 12; M = X.StandalonePolicy(sys.argv[1]); x0, x1 = map(float, sys.argv[2:4]); XQ = np.arange(x1, x0 - .01, -.5)
def obs(d, g): return np.nan_to_num(GB.to_obs(d['amin'], d['inc'], np.where(g < .02, np.nan, g)).astype(np.float64), nan=30., posinf=30.).astype(np.float32)
def load(a):
    n, r = a.split('='); b, f, an = r.split(':'); d = F.load(os.path.expanduser('~/projects/') + b); t = d['scan_t'] - d['scan_t'][0]; w = np.interp(d['scan_t'], d['odom_t'], d['odom_v']); D = np.r_[0, np.cumsum((w[1:] + w[:-1]) / 2 * np.diff(t))] * GW; P = []
    for tb in map(float, an.split(',')):
        x = np.interp(tb, t, D) - D; i = [np.flatnonzero((t < tb) & (t > tb - 7))[np.argmin(abs(x[(t < tb) & (t > tb - 7)] - q))] for q in XQ]; P.append([np.array([obs(d, d['scan'][j].astype(float)) for j in range(k - N + 1, k + 1)]) for k in i])
    return n, d, P
def run(seq): M.reset(); return np.array([M.predict(o, 1. + .025 * j) for j, o in enumerate(seq)][-1], float)
(na, da, A), (nb, db, B) = load(sys.argv[4]), load(sys.argv[5]); nb_ = A[0][0].shape[1]; n, th = nb_, np.linspace(-135, 135, nb_); print('beams', n, '| frames', N)
print('m to bend            ' + ' '.join('%5.1f' % q for q in XQ)); v = lambda P: np.median([[run(s)[1] for s in p] for p in P], 0)
pr = lambda l, y: print('%-20s ' % l + ' '.join('%5.2f' % z for z in y)); pr(na + ' target', v(A)); pr(nb + ' target', v(B))
SEC = [(-135, -60), (-60, -30), (-30, -12), (-12, 12), (12, 30), (30, 60), (60, 135), (-30, 30), (-135, 0), (0, 135)]
def mix(p, q, lo, hi): m = (th >= lo) & (th <= hi); r = p.copy(); r[:, m] = q[:, m]; return r
for lo, hi in SEC: pr('%s + %s %d..%d' % (nb, na, lo, hi), np.median([[run(mix(b[i], a[i], lo, hi))[1] for i in range(len(XQ))] for b in B for a in A], 0))
print('median range difference (%s - %s), m, by 15 deg' % (nb, na)); e = np.arange(-135, 136, 15); print('             ' + ' '.join('%6d' % q for q in e[:-1]))
md = lambda P, i: np.median([p[i][-1] for p in P], 0)
for i, q in enumerate(XQ):
    if i % 2 == 0: r = md(B, i) - md(A, i); print('   %5.1f m  ' % q + ' '.join('%+6.2f' % np.median(r[(th >= lo) & (th < lo + 15)]) for lo in e[:-1]))
