"""What the node did with scans that carry rays below range_min, from a recorded drive (read only). For drives after the scan
repair went into the deploy code (2026-12-16 19:1x): were such scans repaired, and did the drive still get disarmed?
From /scan: scans with such rays, rays per scan, how many are within the repair limit (1..LIMIT rays) and how many over it.
From /rosout: 'Scan repaired' lines (the node logs at most one per second; each carries its running count), lines that say a
scan was rejected, and enable / stop lines.
usage: scanfix_field.py BAG [BAG ...]      (BAG = folder name under ~/projects)"""
import sys, os, glob, re, numpy as np
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../tools'), os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../deploy')]
import guard_bag_replay as GB, final_bag_check as FB
from closestop_assist import SCAN_FIX_MAX as LIMIT
for b in sys.argv[1:]:
    db = sorted(glob.glob(os.path.join(os.path.expanduser('~/projects'), b, '*.db3')))[0]; c = GB.connect(db); R = GB.rows(c, '/scan'); t0 = R[0][0] * 1e-9; ev = []
    for q, x in R:
        amin, inc, rmin, rmax, r = GB.parse_scan(bytes(x)); n = int((r < rmin).sum())
        if n: ev.append((q * 1e-9 - t0, n))
    L = [(r[0] * 1e-9 - t0,) + FB.parse_log(bytes(r[1])) for r in GB.rows(c, '/rosout')]
    rep = [(t, m) for t, lv, n, m in L if 'Scan repaired' in m]; rej = [(t, m) for t, lv, n, m in L if 'reject' in m.lower() and 'scan' in m.lower()]
    cnt = [int(k.group(1)) for k in (re.search(r'so far (\d+)', m) for t, m in rep) if k]
    en = [t for t, lv, n, m in L if 'enabled by l' in m]; st = [t for t, lv, n, m in L if 'stopped by s' in m or 'heartbeat lost' in m]
    a = np.array(ev).reshape(-1, 2); ok = int((a[:, 1] <= LIMIT).sum()); over = len(a) - ok
    print('%s: scans %d (%.0f s) | with rays below range_min: %d (rays per scan %s) -> within the repair limit %d: %d, over it: %d' % (
        b[12:], len(R), R[-1][0] * 1e-9 - t0, len(a), '%d-%d' % (a[:, 1].min(), a[:, 1].max()) if len(a) else '-', LIMIT, ok, over))
    print('   node log: "Scan repaired" lines %d, node count of repaired scans %s | scan rejected lines %d | enabled by l %d, stopped %d' % (
        len(rep), max(cnt) if cnt else 0, len(rej), len(en), len(st)))
    for t, m in rej[:8]: print('   rejected  t %7.2f  %s' % (t, m[:110]))
    for t, m in rep[:8]: print('   repaired  t %7.2f  %s' % (t, m[:110]))
    if len(a) and not rep and not rej: print('   note: the scan has such rays but the log has neither line: check that the drive ran the node with close-stop on')
