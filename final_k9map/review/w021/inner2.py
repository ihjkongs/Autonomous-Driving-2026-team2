"""Second left corner, inside against free, with the SAME pipeline that made the R21 teacher line (mzK_w021.line: min curvature -> spline optimiser -> smooth -> straighten). The only change: the corridor's right side is raised so that the car centre passes at least APEX left of the centreline for s 14-15.5.
Plan calculation only (no driving simulation, no training).   usage: inner2.py one APEX KU ACC DEC OUT.npz | table OUT.txt NAME=LINE.npz ..."""
import os, sys, numpy as np
os.environ['HJ98_COMBO'] = 'K3'
import mzK_w021 as X
def one(apex, ku, acc, dec, out):
    import hj_tline98a as T; B = T.B; c0 = B.corridor; a = None if apex == 'free' else float(apex)
    def cor(edt, C, N, kr, req, **k):
        lo, hi, bad = c0(edt, C, N, kr, req, **k)
        if a is not None:
            s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; z = np.clip(np.minimum((s - 12.6) / 1.4, (16.9 - s) / 1.4), 0, 1); z = .5 - .5 * np.cos(np.pi * z); g = z > 0; lo = lo.copy(); lo[g] = np.maximum(lo[g], np.minimum(lo[g] + z[g] * (a - lo[g]), hi[g] - .01))
        return lo, hi, bad
    B.corridor = cor; X.line(out, .13, ku, acc, dec, 7)
def table(outf, *L):
    import hj_tline98a as T; B = T.B; VEH = dict(plan=dict(k=1.18, Ku=.15, acc=4., dec=5., vmax=7.), car=dict(k=1.18, Ku=.12, acc=2.6, dec=5.5, vmax=7.), car2=dict(k=1.27, Ku=.13, acc=3.3, dec=5.5, vmax=7.), grip=dict(k=1.30, Ku=.05, acc=5., dec=8., vmax=8.)); cl = B.load_road(False)[3]; s, C, N, kr, L0 = B.reference(cl); o = []
    for x in L:
        n, f = x.split('=')
        if not os.path.exists(f): o.append('%s missing' % n); continue
        q = np.load(f)['n']; g = (s >= 6) & (s < 22); r = []
        for v, k in VEH.items(): t, inf, d = B.evaluate(C, N, q, B.Veh(b=-.011, sv=2.65, **k)); r.append('%s lap %.2f s6-22 %.2f%s' % (v, t, (d['ds'] / np.maximum(d['v'], .1))[g].sum(), '' if inf < .02 else ' INF %.2f' % inf)); w = d['v']
        o += ['%-14s %s' % (n, ' | '.join(r)), '      offset s 8-20: ' + ' '.join('%+.2f' % np.interp(i, s, q) for i in range(8, 21))]
    open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))
if __name__ == '__main__': globals()[sys.argv[1]](*sys.argv[2:])
