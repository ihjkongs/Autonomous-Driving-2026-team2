#!/usr/bin/env bash
set -euo pipefail
TASK_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TASK_PY="${LAB_PYTHON:-$HOME/venv/final/bin/python}"
TASK_ACTION="${1:-help}"
if test "$#" -gt 0; then shift; fi
if test "$TASK_ACTION" = help; then
  echo 'Lab WSL only: bash final_training/lab.sh {import-assets ARCHIVE|setup|check|space|collect ARGS|train ARGS|evaluate ARGS|diagnose ARGS|pace ARGS|stop NAME|status}'
  exit 0
fi
# Pure-stdlib location check runs before importing torch or the simulator.
env -u PYTHONHOME PYTHONNOUSERSITE=1 PYTHONPATH="$TASK_ROOT" \
  /usr/bin/python3 -c 'from recovery.location import require_lab; require_lab()'
if ! test -x "$TASK_PY"; then
  echo "Prepared lab environment not found: $TASK_PY" >&2
  exit 1
fi
export PYTHONNOUSERSITE=1 PYTHONPATH="$TASK_ROOT" MPLBACKEND=Agg
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
unset PYTHONHOME
cd "$TASK_ROOT/.."
case "$TASK_ACTION" in
  import-assets)
    test "$#" -eq 1
    "$TASK_PY" "$TASK_ROOT/lab_assets.py" install --archive "$1"
    ;;
  setup)
    "$TASK_PY" "$TASK_ROOT/lab_support.py" torch
    "$TASK_PY" "$TASK_ROOT/lab_support.py" space
    if ! "$TASK_PY" -c 'import pip' >/dev/null 2>&1; then
      "$TASK_PY" -m ensurepip --upgrade
    fi
    "$TASK_PY" -m pip install --require-virtualenv --no-cache-dir -r "$TASK_ROOT/requirements_lab.txt"
    "$TASK_PY" -m pip check
    "$TASK_PY" "$TASK_ROOT/lab_support.py" torch
    ;;
  check|space)
    "$TASK_PY" "$TASK_ROOT/lab_support.py" "$TASK_ACTION"
    ;;
  collect|train|evaluate|diagnose|pace)
    "$TASK_PY" "$TASK_ROOT/lab_support.py" check
    "$TASK_PY" -m recovery.experiment "$TASK_ACTION" "$@"
    ;;
  stop)
    test "$#" -eq 1
    "$TASK_PY" - "$TASK_ROOT" "$1" <<'PY'
from pathlib import Path
import sys
root, name = Path(sys.argv[1]), sys.argv[2]
if not name or Path(name).name != name or name in ('.', '..'):
    raise SystemExit('Use one experiment directory name')
dest = root/'recovery_work'/name
if not dest.is_dir():
    raise SystemExit('Experiment does not exist: '+name)
(dest/'STOP').touch()
print('Stop requested: '+str(dest/'STOP'))
PY
    ;;
  status)
    "$TASK_PY" - "$TASK_ROOT" <<'PY'
from pathlib import Path
import json,sys
root=Path(sys.argv[1])/'recovery_work'
for p in sorted(root.glob('*/collection/summary.json'))+sorted(root.glob('*/evaluation_*/summary.json')):
    d=json.loads(p.read_text());print(p.parent.parent.name,p.parent.name,d['outcomes'])
for p in sorted(root.glob('*/STOP')):print('STOP:',p.parent.name)
PY
    ;;
  *) echo "Unknown action: $TASK_ACTION" >&2; exit 2 ;;
esac
