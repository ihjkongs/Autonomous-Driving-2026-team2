"""W021 branch d (laptop, DRAFT - not run before the user's approval): the W021 tools with another command ramp limit (node max_acceleration / max_deceleration), e.g. W21_RAMP=8,8.
mzK_w021.py is not modified. Changed here, in memory: the node limiter in training and evaluation = W21_RAMP; the wheel itself never accelerates harder than the motor current limit allows
(3.3-3.6 m/s2, 30 A, review/field_20261216/ACCEL_LIMIT.md) and brakes at most 8 m/s2, so a higher ramp limit does not give the simulated car a stronger motor.
usage: W21_RAMP=8,8 mzK_ramp.py <any mzK_w021 command and arguments> | check"""
import os, sys
import mzK_w021 as X
AC, DC = map(float, os.environ['W21_RAMP'].split(',')); AMAX, DMAX = 3.3, 8.
C = X.C; C.ACC, C.DEC = AC, DC; X.LON.update(acceleration=AMAX); pf0 = C.pol_field


def pol_field(spec, limit):
    p = pf0(spec, limit); p['lon'] = dict(p['lon'], acceleration=min(AC, AMAX), deceleration=min(DC, DMAX)); return p


C.pol_field = pol_field


def patch_dagger():
    import mzK_dagger as A
    r0, c0 = A.rounds, A.sample_cond

    def sample(rng):
        o = c0(rng)
        if o.get('lon'): o['lon'] = dict(o['lon'], acceleration=o['lon']['acceleration'] if o['lon']['acceleration'] <= 3.6 else float(rng.uniform(2.6, 3.6)), deceleration=min(o['lon']['deceleration'], DMAX))
        return o

    def rounds(a, b): A.S98.COMBOS['K9'] = (8., AC, DC); A.log('W021d node ramp limits %g / %g' % (AC, DC)); r0(a, b)
    A.rounds, A.sample_cond = rounds, sample; return A


def check():
    import json, numpy as np
    A = patch_dagger(); A.CFG.update(json.load(open(os.environ['RUN'] + '/out/w021/cfg_c.json'))); A.S98.COMBOS['K9'] = (8., AC, DC); g = np.random.RandomState(1); L = [A.sample_cond(g)['lon'] for _ in range(400)]; L = [x for x in L if x]
    print('training: command ramp', sorted({(x['command_acceleration'], x['command_deceleration']) for x in L}), '| wheel acceleration %.2f-%.2f deceleration %.2f-%.2f' % (min(x['acceleration'] for x in L), max(x['acceleration'] for x in L), min(x['deceleration'] for x in L), max(x['deceleration'] for x in L)))
    p = C.pol_field(os.environ['RUN'] + '/out/w021/R19s.ts', 8.); print('evaluation:', {k: p[k] for k in ('acc', 'dec', 'limit')}, p['lon'], '| measured response', X.LON)


if __name__ == '__main__':
    if sys.argv[1] == 'check': check()
    else:
        if sys.argv[1] == 'dagger': patch_dagger()
        a = sys.argv[1:]; X.patch()
        if a[0] == 'run': X.W.run(a[1], int(a[2]), int(a[3]), [int(x) for x in a[4].split(',')], a[5])
        else: getattr(X, a[0])(*a[1:])
