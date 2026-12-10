"""Error of an on-line localizer run (loc_filter.py, _filt.npy) against an offline reference (loc_reference.py, _ref.npy).

  python loc_eval.py <ref.npy> <filt.npy> [<filt.npy> ...]
Per run: error along the track / lateral / heading (car frame of the reference), time with error > 0.3 / 1 m,
how long those episodes last, and whether the quality value was low while the error was large.
"""
import os, sys
import numpy as np


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def evaluate(ref, filt, moving=0.5):
    t = ref[:, 0]
    k = np.clip(np.searchsorted(filt[:, 0], t - 1e-4), 0, len(filt) - 1)
    ok = np.abs(filt[k, 0] - t) < 1e-3
    r, f = ref[ok], filt[k[ok]]
    mv = f[:, 8] > moving
    r, f = r[mv], f[mv]
    dx, dy = f[:, 1] - r[:, 1], f[:, 2] - r[:, 2]
    c, s = np.cos(r[:, 3]), np.sin(r[:, 3])
    al, la, th = c * dx + s * dy, -s * dx + c * dy, wrap(f[:, 3] - r[:, 3])
    e = np.hypot(dx, dy); q = f[:, 4]; dt = np.median(np.diff(r[:, 0]))
    out = dict(seconds=len(e) * dt,
               along_p50=np.median(np.abs(al)), along_p95=np.percentile(np.abs(al), 95), lat_p50=np.median(np.abs(la)),
               lat_p95=np.percentile(np.abs(la), 95), yaw_p95=np.percentile(np.abs(th), 95), err_p99=np.percentile(e, 99), err_max=e.max(),
               frac_gt_0_3=np.mean(e > 0.3), frac_gt_1=np.mean(e > 1.0))
    # episodes with error > 0.3 m (gaps < 0.25 s merged)
    idx = np.where(e > 0.3)[0]
    eps = []
    if len(idx):
        for g in np.split(idx, np.where(np.diff(idx) > 10)[0] + 1):
            eps.append((r[g[0], 0] - ref[0, 0], len(g) * dt, e[g].max(), q[g].max(), q[g].mean()))
    out['episodes_gt_0_3'] = len(eps)
    out['per_min'] = len(eps) / (len(e) * dt / 60)
    big = e > 0.5
    out['quality_when_err_gt_0_5'] = (float(np.mean(q[big] > 0.6)) if big.any() else float('nan'))  # share that looked fine
    out['quality_when_err_lt_0_1'] = float(np.mean(q[e < 0.1] > 0.6))
    return out, eps, (al, la, th, e, q)


def main():
    ref = np.load(sys.argv[1])
    for fn in sys.argv[2:]:
        out, eps, _ = evaluate(ref, np.load(fn))
        print('==', os.path.basename(fn))
        print('  ' + ', '.join(f'{k} {v:.3f}' if isinstance(v, float) else f'{k} {v}' for k, v in out.items()))
        long = sorted(eps, key=lambda x: -x[2])[:8]
        print('  worst episodes (t, dur s, max err m, max q, mean q):', [tuple(round(float(x), 2) for x in ep) for ep in long])


if __name__ == '__main__':
    main()
