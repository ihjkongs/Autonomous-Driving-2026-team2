#!/usr/bin/env python3
"""Register final models for the car (laptop, after W007/W008 review): copies each TS into final_k9map/deploy/models/ (never
overwrites a different file) and writes release_final.json with SHA256 of the models and of the deploy code files.

    python3 final_k9map/deploy/tools/freeze_final.py --add B=PATH.ts --add A2=PATH.ts --default B [--note TEXT]
    python3 final_k9map/deploy/tools/freeze_final.py --refresh        # code hashes only (keeps models)
"""
import argparse
import json
import shutil
import time
from pathlib import Path

from final_profile import ROOT, DEPLOY, RELEASE, CODE, digest

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--add', action='append', default=[]); p.add_argument('--default'); p.add_argument('--note', default='')
p.add_argument('--refresh', action='store_true')
a = p.parse_args()
rel = json.loads(RELEASE.read_text()) if RELEASE.is_file() else dict(profile='final_out', models={}, default_model=None, notes=[])
for spec in a.add:
    lab, src = spec.split('=', 1); src = Path(src).resolve(); dst = DEPLOY / 'models' / ('final_out_%s_%s' % (lab, src.name))
    if dst.exists() and digest(dst) != digest(src): raise SystemExit('[STOP] different file already at ' + str(dst))
    if not dst.exists(): shutil.copy2(src, dst)
    rel['models'][lab] = dict(file=str(dst.relative_to(ROOT)), sha256=digest(dst), source=str(src.relative_to(ROOT)) if ROOT in src.parents else src.name)
if a.default:
    if a.default not in rel['models']: raise SystemExit('[STOP] default not registered: ' + a.default)
    rel['default_model'] = a.default
if a.note: rel.setdefault('notes', []).append(dict(t=time.strftime('%Y-%m-%d %H:%M:%S %Z'), note=a.note))
rel['closestop'] = dict(bumper=0.22, rule='final_k9map/overlay/files/src/f1tenth/mzK_closestop.py DEFAULT, bumper overridden')
rel['files'] = {c: digest(ROOT / c) for c in CODE}
RELEASE.write_text(json.dumps(rel, ensure_ascii=False, indent=1) + '\n')
(DEPLOY / 'models' / 'SHA256SUMS').write_text(''.join('%s  %s\n' % (m['sha256'], Path(m['file']).name) for m in rel['models'].values()))
print(json.dumps(rel, ensure_ascii=False, indent=1))
