#!/usr/bin/env python3
"""Start-speed profile (vprof) for residual SAC on the final out route (laptop, no simulation; written 2026-12-16 for orders/W013).

hj_sac99da samples random starts at centreline arc s with speed vprof(s) x U(0.7, 1.0) (cfg 'vprof': npz with 's', 'v'; K9 used the
base model's recorded speeds). Here v is the teacher97 speed plan of the W004 teacher line (vl = min(vlat_from_kappa(ks, 1.3, -0.025, Ku),
vmax), forward-backward limited with facc 1.5 x 2, fdec 1.0667 x 3, floor 1.2 m/s; same numbers as the W011 background table), moved to
the env centreline (FinalIsland_20261215_out_centerline.csv, s = cumulative arc at each vertex) by nearest teacher-line point.

    python make_vprof.py TEACHER_LINE.npz CENTERLINE.csv OUTDIR      -> OUTDIR/vprof_Ku<11|12>v<60..80>.npz and a summary line each
"""
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

K = Path(__file__).resolve().parents[1] / 'overlay/files/src/f1tenth'


def plan(P, Ku, vmax):
    sys.path.insert(0, str(K))
    try:
        from hj_teacher97b import vlat_from_kappa, fb
    except ImportError:
        sys.path.insert(0, '/home/jiwon/projects/k9_received_20261213/knowhow/k9_knowhow_pkg/files/src/f1tenth')
        from hj_teacher97b import vlat_from_kappa, fb
    Q = np.vstack([P, P[:1]]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
    L = float(d[-1]); sp = CubicSpline(d, Q, bc_type='periodic'); S = np.arange(0, L, .05); XY = sp(S); d1 = sp(S, 1); d2 = sp(S, 2)
    kap = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.linalg.norm(d1, axis=1) ** 3
    ks = np.convolve(np.r_[kap[-4:], kap, kap[:4]], np.ones(9) / 9, 'valid')
    ks = np.where(np.abs(ks) > np.abs(kap), ks, np.sign(kap) * np.maximum(np.abs(ks), np.abs(kap)))
    ds = np.full(len(S), L / len(S))
    vl = np.minimum(vlat_from_kappa(ks, 1.3, -0.025, Ku), vmax)
    v = np.maximum(fb(ds, vl, 2. * 1.5, 3. * 1.0666667), 1.2)
    return XY, v, float(np.sum(ds / v))


def main(tl, clf, outdir):
    P = np.asarray(np.load(tl)['P'], float); C = np.loadtxt(clf, delimiter=',')[:, :2]
    s = np.r_[0., np.cumsum(np.linalg.norm(np.diff(np.vstack([C, C[:1]]), axis=0), axis=1))][:-1]
    out = Path(outdir); out.mkdir(parents=True, exist_ok=True)
    for Ku in (0.11, 0.12):
        for vmax in (6.0, 6.5, 7.0, 7.5, 8.0):
            XY, v, lap = plan(P, Ku, vmax)
            i = np.argmin(((C[:, None, :] - XY[None, :, :]) ** 2).sum(-1), axis=1); vc = v[i]
            name = 'vprof_Ku%02dv%02d.npz' % (round(Ku * 100), round(vmax * 10))
            np.savez(out / name, s=s, v=vc)
            print(name, 'n', len(s), 's_end', round(float(s[-1]), 2), 'v', round(float(vc.min()), 2), round(float(vc.max()), 2), 'plan_lap', round(lap, 2))


if __name__ == '__main__':
    main(*sys.argv[1:4])
