"""ERPM gain really used in each field bag (read only): node parameters saved at READY, and from messages: motor ERPM command / limited speed
command, measured VESC ERPM / odom speed. usage: gain_check.py BAG [BAG ...]"""
import sys, os, glob, json, struct, numpy as np
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')); sys.path[:0] = [R + '/tools']
import guard_bag_replay as GB, final_bag_check as FB, field_contact_check as F
T = lambda r: np.array([x[0] for x in r], float) * 1e-9
for b in sys.argv[1:]:
    b = b.rstrip('/'); c = GB.connect(sorted(glob.glob(b + '/*.db3'))[0]); print(os.path.basename(b))
    try:
        a = json.load(open(b + '_settings/runtime.json'))['actual_parameters']
        print('   READY node parameters:', {n: {k: round(v, 4) for k, v in p.items() if 'erpm' in k} for n, p in a.items() if any('erpm' in k for k in p)})
    except Exception as e: print('   no settings:', e)
    D = GB.rows(c, '/drive'); M = GB.rows(c, '/commands/motor/speed'); C = GB.rows(c, '/sensors/core'); O = GB.rows(c, '/odom')
    dt = T(D); dv = np.array([FB.parse_drive(bytes(x)) for _, x in D]).reshape(-1, 2)[:, 1]; mt = T(M); mv = np.array([struct.unpack_from('<d', bytes(x), 4)[0] for _, x in M])
    j = np.clip(np.searchsorted(dt, mt) - 1, 1, len(dt) - 2); ok = (dv[j] > 1) & (abs(dv[j] - dv[j - 1]) < 1e-3) & (abs(dv[j] - dv[j + 1]) < 1e-3)
    ct = T(C); er = np.array([F.parse_core(bytes(x))[2] for _, x in C]); ov = np.array([GB.parse_odom(bytes(x)) for _, x in O]); oe = np.interp(T(O), ct, er); m = abs(ov) > 1
    print('   motor ERPM command / speed command: p50 %.1f (p5 %.1f p95 %.1f, n %d)' % (np.median(mv[ok] / dv[j][ok]), *np.percentile(mv[ok] / dv[j][ok], [5, 95]), ok.sum()) if ok.sum() else '   no steady command')
    print('   VESC ERPM / odom speed: p50 %.1f   measured ERPM / commanded ERPM while steady p50 %.3f' % (np.median(oe[m] / ov[m]), np.median(np.interp(mt[ok], ct, er) / mv[ok])))
