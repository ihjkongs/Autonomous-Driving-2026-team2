"""W028 (final_k9map, 2026-12-17; simulation only, nothing here is used by the node): "the mix" - the residual SAC that gave K0019m in W024, on the DAgger student S3 of W024.
User 2026-12-17 03:5x KST: "일단 다 해봐 s3 랑 k0019이거 섞은것도 해본다고 했던거같은데".  Lab WSL only for anything that trains or drives.

W024 planned the residual SAC "on the best student", but no student passed there, so it was trained on R21 (-> K0019m, alone 10.29 s; with another car 41 of 60 runs touch it).
mzK_w024 is unchanged.  Changed here, in memory:
  * every SAC episode draws the car's motor (30 A: 3.0-3.6 m/s2).  W024 drew the raised motor (5.5-7.0) in half of the episodes; the user decided on 02:47 not to raise the current limit.
  * cfg: the SAC config of mzK_w024.sac_cfg, then the keys of OVER_JSON (checkpoint interval, residual range).  The residual range is read by the workers and by the export from
    this config (hj_sac99da: r_st steering +-rad, r_vp speed-up m/s, r_vn slow-down m/s), so no package code is changed.
    Why a smaller speed-up is tried: in W024 all 41 two-car failures of K0019m are contacts with the other car, at a median 2.0 m/s (0.99-5.63; the 12 contacts of R21: 0.21-0.55 m/s).
    The SAC environment has no other car, and the residual adds speed (up to +2 m/s), also where the base had slowed down for the car in front (an assumption, not measured).  S3 is already fast (10.16 s), so it needs little speed-up.

CLI (cwd src/f1tenth):
  check | cfg OUT.json TEMPLATE.json BASE.ts TEACHER.json VPROF.npz HOURS [OVER_JSON] | train CFG.json OUTDIR | export CK.pt OUT.ts [NOTE]
  teachers vprof jobs run pick two run2: as mzK_w024.py
"""
import json, os, sys

import numpy as np

import mzK_w024 as B

OVER_OK = ('ck_s', 'log_s', 'r_st', 'r_vp', 'r_vn')


def car_only():
    """mzK_w024._sampler calls lon_draw(rng) (p_car 0.5): give it the car's motor in every draw.  Worker processes are forked after this and keep it."""
    f = B.lon_draw
    if getattr(f, '_w028', None) is not None: return 0

    def lon_draw(rng, p_car=1.):
        return f(rng, 1.)
    lon_draw._w028 = f; B.lon_draw = lon_draw; return 1


def check():
    B.check(); V = B.env(); sp = B._sampler(V); g = np.random.default_rng(1); L = [sp(g) for _ in range(400)]; a = [x[2]['acceleration'] for x in L]
    print('W028_CHECK SAC episodes: motor acceleration %.2f-%.2f m/s2 in 400 draws (car only: all below 3.61 = %s) | plants %s | cap %g ramp %g/%g' % (
        min(a), max(a), max(a) < 3.61, ','.join(sorted(set(x[0] for x in L))), B.VCAP, B.RA, B.RD))


def cfg(out, tpl, base_ts, teacher, vp, hours, over='{}'):
    B.sac_cfg(out, tpl, base_ts, teacher, vp, hours); o = json.loads(over); bad = sorted(set(o) - set(OVER_OK))
    if bad: raise SystemExit('[STOP] keys not allowed here: %s' % bad)
    c = json.load(open(out)); c.update(o); json.dump(c, open(out, 'w'), indent=1)
    print('W028_CFG base_vmax %g cap %g hours %g checkpoint every %g s workers %d | residual steer +-%g speed +%g/-%g | reward %s' % (
        c['base_vmax'], c['cap'], c['hours'], c['ck_s'], c['workers'], c['r_st'], c['r_vp'], c['r_vn'], json.dumps(c.get('rw'), sort_keys=True)))


def train(cfgf, out):
    if B.lon_draw(np.random.default_rng(0))['acceleration'] > 3.61 or getattr(B.lon_draw, '_w028', None) is None: raise SystemExit('[STOP] the motor draw is not car only')
    B.sac_train(cfgf, out)


def export(ck, out, note=''):
    B.sac_export(ck, out, 'W028 S3 + residual SAC, car motor only. ' + note)


if __name__ == '__main__':
    a = sys.argv[1:]
    if os.environ.get('MZK_MAP') != B.X.MAP: sys.exit('[STOP] MZK_MAP must be FinalIsland_20261216_out')
    if not a or a[0] not in ('check', 'cfg', 'train', 'export', 'teachers', 'vprof', 'jobs', 'run', 'pick', 'two', 'run2'): sys.exit(__doc__)
    B.setup(); car_only()
    if a[0] in ('check', 'cfg', 'train', 'export'): globals()[a[0]](*a[1:])
    elif a[0] == 'run': B.W.run(a[1], int(a[2]), int(a[3]), [int(x) for x in a[4].split(',')], a[5])
    elif a[0] == 'run2': B.X.run2(*a[1:])
    else: getattr(B, a[0])(*a[1:])
