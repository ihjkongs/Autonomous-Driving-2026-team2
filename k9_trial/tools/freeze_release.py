"""Explicit maintainer operation: hash a reviewed release, never run by drive."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TRIAL = ROOT/'k9_trial'

if __name__ == '__main__':
    path = TRIAL/'release.json'
    release = json.loads(path.read_text())
    release['files'] = {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(TRIAL.rglob('*'))
        if p.is_file() and not any(k in p.parts for k in ('__pycache__', 'local', '.pytest_cache', 'reports', 'tests'))
        and p.name not in ('release.json', 'README.md', '.gitignore')}
    path.write_text(json.dumps(release, indent=2)+'\n')
