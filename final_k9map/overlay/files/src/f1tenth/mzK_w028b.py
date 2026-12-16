"""W028b (final_k9map, 2026-12-17; simulation only, nothing here is used by the node): the residual SAC of W024 on a DAgger student, the car's motor only.
Replaces W028 before it started: W024L (04:22) showed that S3 does not hold on two of the four wall sets (15 of 24 runs complete), while its continuation A8
does (24 of 24, 6.7 cm) and is as clean with another car as R21.  So A8 is added as a base; S3 + SAC stays as the run the user asked for.

Everything is mzK_w028 (unchanged; W028's waiting job uses that file), except the note written into an exported model: mzK_w028 writes "W028 S3 + residual SAC",
which would be wrong for a model on A8.  The base is named in the NOTE argument by tools/w028b.sh.

CLI (cwd src/f1tenth): as mzK_w028.py
  check | cfg OUT.json TEMPLATE.json BASE.ts TEACHER.json VPROF.npz HOURS [OVER_JSON] | train CFG.json OUTDIR | export CK.pt OUT.ts [NOTE]
  teachers vprof jobs run pick two run2: as mzK_w024.py
"""
import os, sys

import mzK_w028 as A

B = A.B


def export(ck, out, note=''):
    B.sac_export(ck, out, 'W028b residual SAC on a DAgger student, car motor only. ' + note)


if __name__ == '__main__':
    a = sys.argv[1:]
    if os.environ.get('MZK_MAP') != B.X.MAP: sys.exit('[STOP] MZK_MAP must be FinalIsland_20261216_out')
    if not a or a[0] not in ('check', 'cfg', 'train', 'export', 'teachers', 'vprof', 'jobs', 'run', 'pick', 'two', 'run2'): sys.exit(__doc__)
    B.setup(); A.car_only()
    if a[0] == 'export': export(*a[1:])
    elif a[0] in ('check', 'cfg', 'train'): getattr(A, a[0])(*a[1:])
    elif a[0] == 'run': B.W.run(a[1], int(a[2]), int(a[3]), [int(x) for x in a[4].split(',')], a[5])
    elif a[0] == 'run2': B.X.run2(*a[1:])
    else: getattr(B, a[0])(*a[1:])
