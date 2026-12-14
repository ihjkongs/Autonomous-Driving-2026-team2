"""Isolated, simulation-only finals research environment. No ROS or motor publishers."""
import os
from pathlib import Path
import sys
import json
import hashlib
import time

ROOT = Path(__file__).resolve().parent
UPSTREAM = ROOT / 'upstream'
SRC = UPSTREAM / 'src/f1tenth'
MAPS = ROOT / 'maps'
RUNS = ROOT / 'runs'
for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMBA_NUM_THREADS'):
    os.environ[key] = '1'
os.environ.setdefault('MPLBACKEND', 'Agg')
os.environ.setdefault('PYTHONDONTWRITEBYTECODE', '1')
for p in (SRC / 'installation', SRC, ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str) + '\n')
    os.replace(str(tmp), str(path))


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(2**20), b''):
            h.update(block)
    return h.hexdigest()


def patch_track_lookup(map_root=None):
    import f1tenth_gym.envs.track.track as track
    import f1tenth_gym.envs.track.utils as utils
    original = utils.find_track_dir
    selected_root = Path(map_root) if map_root is not None else MAPS
    def lookup(name):
        if (selected_root / name).is_dir():
            return selected_root / name
        return original(name)
    track.find_track_dir = lookup
    utils.find_track_dir = lookup


def stop_requested(run):
    run = Path(run)
    cfg = json.loads((run / 'config.json').read_text())
    return (run / 'STOP').exists() or time.time() >= cfg['deadline_unix']
