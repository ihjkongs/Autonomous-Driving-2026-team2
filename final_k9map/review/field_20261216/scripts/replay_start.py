"""Replay every l-start of the field bags through the close-stop rule, HEAD vs review/closestop_startstraight.patch (start_straight_v 1.0),
only while autonomous drive is enabled. Output: review/field_20261216/restart_replay.txt. Read-only on bags; no sim."""
import sys, glob, importlib.util, numpy as np
sys.path.insert(0, '/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map/tools')
import guard_bag_replay as GB, final_bag_check as FB
def mod(path, name):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
OLD = mod('/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map/overlay/files/src/f1tenth/mzK_closestop.py', 'cs_old')
import os, subprocess, tempfile
REPO = '/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map'
_tmp = tempfile.mkdtemp(); open(_tmp + '/mzK_closestop.py', 'w').write(open(REPO + '/overlay/files/src/f1tenth/mzK_closestop.py').read())
_blk = [b for b in open(REPO + '/review/closestop_startstraight.patch').read().split('diff -ruN ') if 'mzK_closestop.py' in b.split('\n')[0]][0]
open(_tmp + '/cs.patch', 'w').write('diff -ruN ' + _blk); subprocess.run(['patch', '-s', _tmp + '/mzK_closestop.py', _tmp + '/cs.patch'], check=True)
NEW = mod(_tmp + '/mzK_closestop.py', 'cs_new')    # the close-stop module with review/closestop_startstraight.patch applied (temp copy)
P = '/home/jiwon/projects/'
bags = ['drive_final_B_cson_limit2_a4_d7_cpu_20261216_104805', 'drive_final_B_cson_limit3_a4_d7_cpu_20261216_101101', 'drive_final_B_cson_limit5_a4_d7_cpu_20261216_101442',
        'drive_k9_limit8_a3_d8_cpu_20261215_132608', 'drive_k9_limit8_a4_d7_cpu_20261215_132428', 'drive_k9_limit8_a4_d7_cpu_20261214_220304',
        'drive_k9_limit8_a4_d7_cpu_20261214_224201', 'drive_k9_limit8_a4_d7_cpu_20261214_175243', 'drive_k9_limit8_a4_d7_cpu_20261214_162702', 'drive_k9_limit8_a4_d7_auto_20261214_161341']
for b in bags:
    db = sorted(glob.glob(P + b + '/*.db3'))[0]; c = GB.connect(db)
    S = GB.rows(c, '/scan'); D = GB.rows(c, '/drive'); L = GB.rows(c, '/rosout')
    dt = np.array([r[0] for r in D], float) * 1e-9; dv = np.array([FB.parse_drive(bytes(x)) for _, x in D]).reshape(-1, 2)
    starts = sorted(r[0] * 1e-9 for r in L if 'enabled by l' in FB.parse_log(bytes(r[1]))[2])
    stops = sorted(r[0] * 1e-9 for r in L if any(k in FB.parse_log(bytes(r[1]))[2] for k in ('stopped by s', 'heartbeat lost')))
    def enabled(t):
        a = [x for x in starts if x <= t]; b = [x for x in stops if x <= t]
        return bool(a) and (not b or max(a) > max(b))
    res = {}
    for tag, M, over in (('old', OLD, dict(bumper=0.22)), ('new', NEW, dict(bumper=0.22, start_straight_v=1.0))):
        g = M.CloseStop(**over); si = 0; eng = []; fr = 0
        for ts, x in S:
            t = ts * 1e-9
            while si < len(starts) and starts[si] <= t: g = M.CloseStop(**over); si += 1
            j = np.searchsorted(dt, t) - 1
            if j < 0 or not enabled(t): continue
            amin, inc, rmin, rmax, r = GB.parse_scan(bytes(x)); obs = GB.to_obs(amin, inc, r)
            was = g.active; a = g.update(obs, float(dv[j, 1]), float(dv[j, 0])); fr += int(a)
            if a and not was: eng.append(round(t - S[0][0] * 1e-9, 1))
        res[tag] = (len(eng), round(fr * 0.025, 1), eng[:8])
    print('%-55s starts %d | old: eng %d, stopped %.1f s %s | new: eng %d, stopped %.1f s %s' % (b, len(starts), *res['old'], *res['new']))
