"""Check: node patch (tools/make_startstraight_patch.py OUT VARIANT, patches built into the scratch path below) == sim mzK_calib.CloseStopS on field bags, per variant; patch defaults == HEAD. Laptop 2026-12-16 11:3x: all True."""
import sys, glob, importlib.util, subprocess, tempfile, numpy as np
OV = '/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map/overlay/files/src/f1tenth'
sys.path.insert(0, OV); sys.path.insert(0, '/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map/tools')
import mzK_calib as C, guard_bag_replay as GB, final_bag_check as FB
CS = C.make_closestop_s()
def patched(var):
    tmp = tempfile.mkdtemp(); open(tmp + '/m.py', 'w').write(open(OV + '/mzK_closestop.py').read())
    blk = [b for b in open('/tmp/claude-1000/s/723778740543/scratchpad/calib/cs_%s.patch' % var).read().split('diff -ruN ') if 'mzK_closestop.py' in b.split('\n')[0]][0]
    open(tmp + '/p', 'w').write('diff -ruN ' + blk); subprocess.run(['patch', '-s', tmp + '/m.py', tmp + '/p'], check=True)
    sp = importlib.util.spec_from_file_location('cs_' + var, tmp + '/m.py'); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
P_ = '/home/jiwon/projects/'
bags = ['drive_final_B_cson_limit2_a4_d7_cpu_20261216_104805', 'drive_final_B_cson_limit5_a4_d7_cpu_20261216_101442', 'drive_k9_limit8_a4_d7_cpu_20261214_162702']
for var, ov in (('ssv10', dict(start_straight_v=1.0)), ('ssm05', dict(start_straight_m=0.5)), ('ssm10', dict(start_straight_m=1.0))):
    M = patched(var); base_off = M.CloseStop(bumper=.22)
    for b in bags:
        db = sorted(glob.glob(P_ + b + '/*.db3'))[0]; c = GB.connect(db)
        S = GB.rows(c, '/scan'); D = GB.rows(c, '/drive'); L = GB.rows(c, '/rosout')
        dt = np.array([r[0] for r in D], float) * 1e-9; dv = np.array([FB.parse_drive(bytes(x)) for _, x in D]).reshape(-1, 2)
        starts = sorted(r[0] * 1e-9 for r in L if 'enabled by l' in FB.parse_log(bytes(r[1]))[2])
        mk = dict(pat=lambda: M.CloseStop(bumper=.22, **ov), sim=lambda: CS(bumper=.22, **ov), pat0=lambda: M.CloseStop(bumper=.22), base=lambda: C._closestop_base()(bumper=.22))
        gs = {k: f() for k, f in mk.items()}; seq = {k: [] for k in gs}; si = 0
        for ts, x in S:
            t = ts * 1e-9
            while si < len(starts) and starts[si] <= t: gs = {k: f() for k, f in mk.items()}; si += 1
            j = np.searchsorted(dt, t) - 1
            if j < 0: continue
            amin, inc, rmin, rmax, rr = GB.parse_scan(bytes(x)); obs = GB.to_obs(amin, inc, rr)
            for k, g in gs.items(): seq[k].append(g.update(obs, float(dv[j, 1]), float(dv[j, 0])))
        assert seq['pat'] == seq['sim'], (var, b); assert seq['pat0'] == seq['base'], (var, b)
        print('%-6s %-55s patch==sim %s  patch(defaults)==HEAD %s  active patch %d head %d' % (var, b, True, True, sum(seq['pat']), sum(seq['base'])))
