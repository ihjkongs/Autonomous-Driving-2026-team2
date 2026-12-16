"""Start (l) / stop (s) segments and node events of a recorded drive (read only): each l-to-s segment with its length, and the
close-stop, scan-repair, scan-rejected and heartbeat lines in between. Also the /odom rate (a second publisher shows as a high rate).
usage: ls_events.py BAG      (BAG = folder name under ~/projects)"""
import sys, os, glob, numpy as np
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../tools')]
import guard_bag_replay as GB, final_bag_check as FB
b = sys.argv[1]; db = sorted(glob.glob(os.path.join(os.path.expanduser('~/projects'), b, '*.db3')))[0]; c = GB.connect(db)
R = GB.rows(c, '/scan'); t0 = R[0][0] * 1e-9; dur = R[-1][0] * 1e-9 - t0; O = GB.rows(c, '/odom')
L = [(r[0] * 1e-9 - t0,) + FB.parse_log(bytes(r[1])) for r in GB.rows(c, '/rosout')]
print('%s: %.1f s, scans %d (%.1f Hz), odom %.0f Hz' % (b[12:], dur, len(R), len(R) / dur, len(O) / dur)); on = None; seg = []
for t, lv, n, m in L:
    if 'enabled by l' in m: on = t
    elif ('stopped by s' in m or 'heartbeat lost' in m or 'disarm' in m.lower()) and on is not None: seg.append((on, t, m[:60])); on = None
if on is not None: seg.append((on, dur, 'recording ended'))
for k, (a, e, m) in enumerate(seg): print('  segment %d: %7.2f - %7.2f s (%.1f s), ended by: %s' % (k + 1, a, e, e - a, m))
for t, lv, n, m in L:
    if any(k in m for k in ('Close-range stop engaged', 'Scan re', 'heartbeat lost', 'disarm')): print('  %7.2f  %s' % (t, m[:120]))
if seg: print('LAST %.2f %.2f' % seg[-1][:2])
