"""Test of the scan repair (deploy/closestop_assist.repair_ranges of review/scanfix_deploy.patch) without ROS (read only):
synthetic cases, then every scan of a bag through the stack's own scan_to_observation with and without the repair, and the model
output on repaired scans against the scans just before and after.
usage: scanfix_replay.py DIR_WITH_PATCHED_closestop_assist.py MODEL.ts BAG [BAG ...]"""
import sys, os, glob, importlib.util, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, '../../../tools'), H]
import guard_bag_replay as GB
def mod(path, name):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
CA = mod(os.path.join(sys.argv[1], 'closestop_assist.py'), 'ca_patched'); PI = mod(os.path.join(H, '../../../../src/f1tenth_ros/f1tenth_stack/f1tenth_stack/policy_input.py'), 'pi_stack')
r = np.linspace(1., 2., 1081); a = r.copy(); a[500] = .004; o, n, f = CA.repair_ranges(a, .02); assert f and n == 1 and o[500] == min(r[499], r[501])
a = r.copy(); a[10:14] = .004; o, n, f = CA.repair_ranges(a, .02); assert f and n == 4 and (o[10:12] == r[9]).all() and (o[12:14] == r[14]).all()
a = r.copy(); a[:3] = .004; a[-2:] = .004; o, n, f = CA.repair_ranges(a, .02); assert f and (o[:3] == r[3]).all() and (o[-2:] == r[-3]).all()
a = r.copy(); a[100:100 + CA.SCAN_FIX_MAX + 1] = .004; o, n, f = CA.repair_ranges(a, .02); assert not f and n == CA.SCAN_FIX_MAX + 1 and (o == a).all()
a = r.copy(); a[7] = np.nan; a[9] = .004; o, n, f = CA.repair_ranges(a, .02); assert f and np.isnan(o[7]) and o[9] == r[8]
a = r.copy(); a[300] = np.inf; a[301] = .004; a[302] = np.inf; o, n, f = CA.repair_ranges(a, .02); assert f and np.isinf(o[301])
o, n, f = CA.repair_ranges(r, .02); assert not f and n == 0 and (o == r).all(); print('SYNTHETIC_OK limit', CA.SCAN_FIX_MAX)
import real_vs_sim_scan as X
P = X.StandalonePolicy(sys.argv[2])
for b in sys.argv[3:]:
    db = sorted(glob.glob(os.path.join(os.path.expanduser('~/projects'), b, '*.db3')))[0]; R = GB.rows(GB.connect(db), '/scan'); S = [GB.parse_scan(bytes(x)) for _, x in R]; rej0 = rej1 = fixed = 0; mx = 0; bad = []
    for i, (amin, inc, rmin, rmax, rr) in enumerate(S):
        try: PI.scan_to_observation(rr, amin, inc, rmin, rmax, 0.)
        except ValueError: rej0 += 1; bad.append(i)
        q, n, f = CA.repair_ranges(rr, rmin); fixed += f; mx = max(mx, n)
        try: PI.scan_to_observation(q, amin, inc, rmin, rmax, 0.)
        except ValueError: rej1 += 1
    print('%s: scans %d | rejected by the node as recorded %d | after the repair %d (repaired %d, most invalid rays in one scan %d)' % (b[12:52], len(S), rej0, rej1, fixed, mx))
    def out(i, rep):
        P.reset(); y = None
        for k, j in enumerate(range(i - 3, i + 1)):
            amin, inc, rmin, rmax, rr = S[j]; q = CA.repair_ranges(rr, rmin)[0] if rep else rr; y = P.predict(PI.scan_to_observation(q, amin, inc, rmin, rmax, 0.), 1. + .025 * k)
        return np.array(y, float)
    D = []
    for i in bad:
        nb = [j for j in (i - 4, i - 5, i + 4, i + 5) if 3 <= j < len(S) and all(not ((S[m][4] < S[m][2]).any()) for m in range(j - 3, j + 1))]
        if i < 3 or not nb: continue
        y = out(i, True); z = np.array([out(j, False) for j in nb]); D.append(np.r_[abs(y - z).min(0), abs(z[0] - z[-1]) if len(z) > 1 else [np.nan, np.nan], (R[i][0] - R[0][0]) * 1e-9, int((S[i][4] < S[i][2]).sum())])
    if D:
        D = np.array(D)
        for e in D[np.argsort(-D[:, 1])][:4]: print('   largest speed differences: t %.2f s, %d invalid rays, |steer diff| %.3f rad, |speed diff| %.2f m/s (clean scans 0.2 s apart there: %.3f rad, %.2f m/s)' % (e[4], e[5], e[0], e[1], e[2], e[3]))
        print('   model output on %d repaired scans against clean scans 0.1 s away: |steer diff| p50 %.3f max %.3f rad, |speed diff| p50 %.2f max %.2f m/s (clean scans 0.2 s apart differ by p50 %.3f rad, %.2f m/s)' % (len(D), np.median(D[:, 0]), D[:, 0].max(), np.median(D[:, 1]), D[:, 1].max(), np.nanmedian(D[:, 2]), np.nanmedian(D[:, 3])))
