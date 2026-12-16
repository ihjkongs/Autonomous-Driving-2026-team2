#!/usr/bin/env python3
"""Register final models for the car (laptop, after W007/W008 review): copies each TS into final_k9map/deploy/models/ (never
overwrites a different file) and writes release_final.json with SHA256 of the models and of the deploy code files.

    python3 final_k9map/deploy/tools/freeze_final.py --add B=PATH.ts --add A2=PATH.ts --default B [--note TEXT] [--status B=TEXT]
    python3 final_k9map/deploy/tools/freeze_final.py --refresh        # code hashes only (keeps models)
    python3 final_k9map/deploy/tools/freeze_final.py --status X9=TEXT # per-model status line printed by `final.sh check`
A source already named final_out_<LABEL>_* (W007 report copies) keeps its name.
Run it with a python that has torch (model metadata limits are recorded per model and checked by preflight_final).
"""
import argparse
import json
import shutil
import time
from pathlib import Path

from final_profile import ROOT, DEPLOY, RELEASE, CODE, digest



def metadata(path):
    """speed/steer limits from the TS metadata (needs torch: run with the laptop venv python)."""
    import torch
    ex = {'metadata.json': ''}; torch.jit.load(str(path), map_location='cpu', _extra_files=ex); m = json.loads(ex['metadata.json'])
    return dict(max_speed=float(m['max_speed']), min_speed=float(m['min_speed']), max_steer=float(m['max_steer']))


p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--add', action='append', default=[]); p.add_argument('--default'); p.add_argument('--note', default='')
p.add_argument('--refresh', action='store_true'); p.add_argument('--status', action='append', default=[])
p.add_argument('--cap-max', action='append', default=[])
a = p.parse_args()
rel = json.loads(RELEASE.read_text()) if RELEASE.is_file() else dict(profile='final_out', models={}, default_model=None, notes=[])
for spec in a.add:
    lab, src = spec.split('=', 1); src = Path(src).resolve()
    name = src.name if src.name.startswith('final_out_%s_' % lab) else 'final_out_%s_%s' % (lab, src.name)
    dst = DEPLOY / 'models' / name
    if dst.exists() and digest(dst) != digest(src): raise SystemExit('[STOP] different file already at ' + str(dst))
    if not dst.exists(): shutil.copy2(src, dst)
    old = rel['models'].get(lab, {})
    rel['models'][lab] = dict(file=str(dst.relative_to(ROOT)), sha256=digest(dst), source=str(src.relative_to(ROOT)) if ROOT in src.parents else src.name,
                              **metadata(dst))
    if old.get('sha256') == rel['models'][lab]['sha256']: rel['models'][lab].update({k: old[k] for k in ('status', 'cap_max') if k in old})
for spec in a.status:
    lab, text = spec.split('=', 1)
    if lab not in rel['models']: raise SystemExit('[STOP] status for unregistered model: ' + lab)
    rel['models'][lab]['status'] = text
for spec in a.cap_max:
    lab, v = spec.split('=', 1)
    if lab not in rel['models']: raise SystemExit('[STOP] cap_max for unregistered model: ' + lab)
    rel['models'][lab]['cap_max'] = float(v)
if a.default:
    if a.default not in rel['models']: raise SystemExit('[STOP] default not registered: ' + a.default)
    rel['default_model'] = a.default
if a.note: rel.setdefault('notes', []).append(dict(t=time.strftime('%Y-%m-%d %H:%M:%S %Z'), note=a.note))
rel['closestop'] = dict(bumper=0.22, fov_deg=50., rule='final_k9map/overlay/files/src/f1tenth/mzK_closestop.py DEFAULT, bumper and fov_deg overridden (deploy/closestop_assist.REAL_CAR)')
rel['files'] = {c: digest(ROOT / c) for c in CODE}
RELEASE.write_text(json.dumps(rel, ensure_ascii=False, indent=1) + '\n')
(DEPLOY / 'models' / 'SHA256SUMS').write_text(''.join('%s  %s\n' % (m['sha256'], Path(m['file']).name) for m in rel['models'].values()))
print(json.dumps(rel, ensure_ascii=False, indent=1))
