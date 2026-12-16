"""W026: lift the vehicle model's own speed limit (laptop Claude, 2026-12-17 03:3x KST).  Lab WSL only for anything that drives.

configs/task/dynamic.yaml has v_max 8.0 and the gym engine stops accelerating at that ground speed (f1tenth_gym dynamic_models.accl_constraints).  mzK_w024 took out the three
"cap above 8" guards and extended the teacher's corner-speed table, but not this limit: in the W024 result files 59-86 % of the runs peak at 8.00-8.01 m/s ground speed and none is
faster, with either motor, although the node speed limit was 10 (found by the laptop from W024_files/res_*.json.gz, 03:2x).  So W024 and W024L are "ground speed <= 8.0" results.

Here config_for of hj_collect_cnn_recovery_data is wrapped in memory.  hj_sim99da.drive98, mzK_opp.drive_opp and hj_env99da.Env97s.reset import it at call time, so all three
get v_max = W26_VMAX (12 m/s; 8 = the package value, i.e. the simulator as W024 ran it).  Everything else is mzK_w024, unchanged, with the same CLI.  No package file is changed
and a new process starts from the yaml again (worker processes are forked after the change and keep it).

CLI (cwd src/f1tenth): the commands of mzK_w024.py.  check prints the W024 line and a W026 line (config v_max, and the acceleration the engine allows at 8.5 m/s).
"""
import os, sys

import mzK_w024 as B

VM = float(os.environ.get('W26_VMAX', '12'))


def lift():
    import hj_collect_cnn_recovery_data as H
    f = H.config_for
    if getattr(f, '_w026', None) is not None: return 0

    def config_for(seed, max_steps):
        c = f(seed, max_steps); c.v_max = VM; return c
    config_for._w026 = f; H.config_for = config_for; return 1


def check():
    import hj_collect_cnn_recovery_data as H
    from f1tenth_gym.envs.dynamic_models import accl_constraints
    B.check(); c = H.config_for(0, 10); c0 = H.config_for._w026(0, 10)
    print('W026_CHECK v_max %g (package %g) | allowed acceleration at 8.5 m/s for a request of 3: %.2f (package %.2f) | cap %g' % (
        c.v_max, c0.v_max, accl_constraints(8.5, 3., c.v_switch, c.a_max, c.v_min, c.v_max), accl_constraints(8.5, 3., c0.v_switch, c0.a_max, c0.v_min, c0.v_max), B.VCAP))


if __name__ == '__main__':
    a = sys.argv[1:]
    if os.environ.get('MZK_MAP') != B.X.MAP: sys.exit('[STOP] MZK_MAP must be FinalIsland_20261216_out or FinalIsland_20261216_sc')
    if not a or a[0] not in ('check', 'teachers', 'jobs', 'run', 'pick', 'dagger', 'two', 'run2'): sys.exit(__doc__)
    B.setup(); lift()
    if a[0] == 'check': check()
    elif a[0] == 'run': B.W.run(a[1], int(a[2]), int(a[3]), [int(x) for x in a[4].split(',')], a[5])
    elif a[0] == 'run2': B.X.run2(*a[1:])
    else: getattr(B, a[0])(*a[1:])
