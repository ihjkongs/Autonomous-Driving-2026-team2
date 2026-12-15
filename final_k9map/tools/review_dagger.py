#!/usr/bin/env python3
"""Laptop review of a lab DAgger report copy (W005a2/W005c/W005b2 ..._files), no simulation.

    /home/jiwon/venv/torch210/bin/python final_k9map/tools/review_dagger.py final_k9map/lab/reports/W005c_files [LINE.npz]

Prints per round: collection outcomes, loss, exported speed range, quick dev (devq); then every non-complete D1/D2/TM6 run with
its centreline arc, the nearest teacher-line point (default W004 out_vm03_v07.npz) and the signed lateral offset from that line
(+ = left of the driving direction, - = right), the line's curvature and planned speed there, and the run's peak speed.
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FK = HERE.parent
CL = FK / 'overlay/files/src/f1tenth/installation/maps/FinalIsland_20261215_out/FinalIsland_20261215_out_centerline.csv'
LINE = FK / 'lab/reports/W004_files/out_vm03_v07.npz'


def main():
    d = Path(sys.argv[1]); line = Path(sys.argv[2]) if len(sys.argv) > 2 else LINE
    C = np.loadtxt(CL, delimiter=',', comments='#'); cxy = C[:, :2]; cs = np.r_[0, np.cumsum(np.hypot(*np.diff(cxy, axis=0).T))]
    z = np.load(line); P = z['P']; ls = np.r_[0, np.cumsum(z['ds'][:-1])]
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    if (d / 'rounds.json').is_file():
        print('round  eps  outcomes                                   loss    speed_out      devq')
        for t in json.load(open(d / 'rounds.json')):
            o = t.get('outcomes', {}); e = t.get('export', {})
            oc = ' '.join('%s %d/%d' % (k, o.get(k + ':complete', 0), sum(v for kk, v in o.items() if kk.startswith(k + ':')))
                          for k in sorted({k.split(':')[0] for k in o}))
            dq = ' '.join('%s %s' % (k.split('/')[0], v[0]) for k, v in (t.get('devq') or {}).items())
            print('r%-4d %4s  %-42s %.4f  %.2f-%.2f  %s' % (t['round'], t.get('eps'), oc, t.get('loss', float('nan')),
                                                         e.get('speed_min', float('nan')), e.get('speed_max', float('nan')), dq))
    for f in ('d1.jsonl', 'd2tm6.jsonl', 'base_d1.jsonl'):
        if not (d / f).is_file(): continue
        R = [json.loads(l) for l in open(d / f) if l.strip()]
        done = {}
        for r in R: done.setdefault((r['label'], r.get('set')), [0, 0]); done[(r['label'], r.get('set'))][0] += r['outcome'] == 'complete'; done[(r['label'], r.get('set'))][1] += 1
        print('\n%s: %s' % (f, ', '.join('%s %s %d/%d' % (k[0], k[1], v[0], v[1]) for k, v in sorted(done.items()))))
        for r in R:
            if r['outcome'] == 'complete': continue
            q = np.array(r['min_clearance_at'][:2]); i = int(np.argmin(np.hypot(*(cxy - q).T))); j = int(np.argmin(np.hypot(*(P - q).T)))
            off = float(np.cross(T[j], q - P[j]))
            print('  %-6s %-4s %-9s seed %d %-10s laps %s  at (%.2f, %.2f)  centre s %.1f  line s %.1f off %+.2f m  line kap %+.2f v %.2f  peak %.2f' % (
                r['label'], r.get('set'), r.get('plant'), r['seed'], r['outcome'], r.get('laps_done'), q[0], q[1], cs[i], ls[j], off,
                z['kap'][j], z['v'][j], r.get('v_max') or r.get('peak_speed') or float('nan')))


if __name__ == '__main__':
    main()
