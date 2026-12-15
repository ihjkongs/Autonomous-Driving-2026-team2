"""mzK dev / judge evaluator = hj_dev99da (imported, unchanged code path: hj_sim99da closed loop in the judged form, G5 audit and
straight-line wobble from hj_gate97j) with this branch's seed bands instead of the 99d seeds 993xxx.

  dev   (training / selection):  D1 PF 10 laps x 301901-03, D2 8 plants x 301911 x 10 laps, TM6 TM x 301921-26 x 3 laps,
                                 D1X PF 10 laps x 301904-09 (info), T3 8 plants x 301001-02 x 3 laps (teacher style)
  judge (W007 only, never used for training or selection before the judge):
                                 D1 PF 10 laps x 309901-05 (= G1), D2 8 plants x 309911-13 x 10 laps (= G2, 24 runs), TM6 x 309921-26

CLI (cwd src/f1tenth, MZK_MAP set):
  python mzK_dev.py dev|judge run OUT.jsonl WORKERS COMBO SETS label=TS [...]
  table: python hj_dev99da.py table OUT.jsonl [...] --md OUT.md   (the table does not depend on seeds)
Traces go to hj_dev99da.TRACES inside this staged package copy (one copy per job folder).
"""
import json
import os
import sys
import time
from pathlib import Path

import hj_dev99da as D

SEEDSETS = {
    'dev': {'D1': [301901, 301902, 301903], 'D2': [301911], 'TM6': [301921, 301922, 301923, 301924, 301925, 301926],
            'D1X': [301904, 301905, 301906, 301907, 301908, 301909], 'T3': [301001, 301002]},
    'judge': {'D1': [309901, 309902, 309903, 309904, 309905], 'D2': [309911, 309912, 309913],
              'TM6': [309921, 309922, 309923, 309924, 309925, 309926]},
}


def make_jobs_for(seeds):
    def jobs_for(sets, combo, cands):
        J = []
        for l, ts in cands.items():
            for st in sets:
                if st not in seeds:
                    raise SystemExit('[STOP] set %s is not defined for this seed band' % st)
                if st in ('D1', 'D1X'): J += [(st, l, ts, combo, 'PF', s, 10) for s in seeds[st]]
                elif st == 'D2': J += [('D2', l, ts, combo, pn, s, 10) for pn in D.PLANTS for s in seeds['D2']]
                elif st == 'TM6': J += [('TM6', l, ts, combo, 'TM', s, 3) for s in seeds['TM6']]
                elif st == 'T3': J += [('T3', l, ts, combo, pn, s, 3) for pn in D.PLANTS for s in seeds['T3']]
        return J
    return jobs_for


if __name__ == '__main__':
    if not os.environ.get('MZK_MAP'):
        raise SystemExit('[STOP] MZK_MAP is not set')
    if len(sys.argv) > 7 and sys.argv[1] in SEEDSETS and sys.argv[2] == 'run':
        band = sys.argv[1]; seeds = SEEDSETS[band]
        D.SEEDS = dict(seeds); D.jobs_for = make_jobs_for(seeds)
        out, workers, combo, sets = sys.argv[3], int(sys.argv[4]), sys.argv[5], sys.argv[6].split(',')
        if workers > 4:
            raise SystemExit('[STOP] workers > 4')
        cands = {}
        for x in sys.argv[7:]:
            l, ts = x.split('=', 1); p = Path(ts) if os.path.isabs(ts) else D.REPO / ts
            assert p.exists(), p; cands[l] = str(p)
        t0 = time.time(); D.run(out, workers, combo, sets, cands); print('wall', round(time.time() - t0), 'band', band, 'map', os.environ['MZK_MAP'])
        for r in D.summary([out]): print(json.dumps(r, ensure_ascii=False))
    else:
        raise SystemExit(__doc__)
