#!/usr/bin/env bash
# Dispatch today's comparison to the existing, individually labelled helpers.
set -eo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
TASK_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
TASK_STAGE=${1:-help}
if [[ "$TASK_STAGE" == help || "$TASK_STAGE" == --help || "$TASK_STAGE" == -h ]]; then
    cat <<'HELP'
Run on the Jetson in ~/Autonomous-Driving-2026-team2.
  bash tools/field_test.sh reference drive 8     # canonical Model26: preserved physical reference
  bash tools/field_test.sh reference record 8
  bash tools/field_test.sh segment drive 8       # canonical Model27: binary3/6 experiment
  bash tools/field_test.sh segment record 8
The stages below retain their original historical meaning; baseline is NOT Model26.
  bash tools/field_test.sh check                 # all three profiles; no motor commands
  bash tools/field_test.sh keyboard              # separate SSH TTY: l=start, s=stop
  bash tools/field_test.sh baseline drive 6       # Model24 decel6 straight35 reference
  bash tools/field_test.sh baseline record 6      # separate SSH terminal, before l
  bash tools/field_test.sh exit drive 6           # Model24 corridor-exit candidate
  bash tools/field_test.sh exit record 6
  bash tools/field_test.sh map dry-run 6          # Model25 candidate calculations; no /drive
  bash tools/field_test.sh map shadow 6           # Model24 straight35 drives; Model25 candidate only
  bash tools/field_test.sh map record 6
  bash tools/field_test.sh list                  # today's actual bags, excluding _settings
Only the exit comparison is a new physical control candidate. Model25 active drive is unqualified.
Stop with s before ending recording with Ctrl+C, then stop the launch with Ctrl+C.
Full procedure: docs/field_test_20261208.txt
HELP
    exit 0
fi
cd "$TASK_ROOT"
if [[ "$TASK_STAGE" == list ]]; then
    python3 - <<'PY'
from datetime import datetime
from pathlib import Path
day=datetime.now().strftime('%Y%m%d')
bags=sorted([p for p in Path.home().glob('drive_*_'+day+'_*')
    if p.is_dir() and ((p/'metadata.yaml').exists() or any(p.glob('*.db3')))],
    key=lambda p:p.stat().st_mtime,reverse=True)
for p in bags:
    print(p)
    sibling=p.with_name(p.name+'_settings')
    if sibling.is_dir():print('  settings:',sibling)
if not bags:print('No drive bags dated '+day+' yet; stop recording with Ctrl+C before copying.')
PY
    exit 0
fi
if [[ "$TASK_STAGE" == keyboard ]]; then
    exec bash tools/model24_exit_test.sh keyboard
fi
if [[ "$TASK_STAGE" == check ]]; then
    TASK_CHECK_DIR="$HOME/field_preflight_$(date +%Y%m%d_%H%M%S)"
    mkdir "$TASK_CHECK_DIR"
    printf 'Checks run before driving; log directory: %s\n' "$TASK_CHECK_DIR"
    bash "$TASK_ROOT/tools/field_test.sh" baseline check 6 | tee "$TASK_CHECK_DIR/baseline.log"
    bash "$TASK_ROOT/tools/field_test.sh" exit check 6 | tee "$TASK_CHECK_DIR/exit.log"
    bash "$TASK_ROOT/tools/field_test.sh" map check 6 | tee "$TASK_CHECK_DIR/map.log"
    exit 0
fi
TASK_ACTION=${2:-help}
TASK_CAP=${3:-6}
case "$TASK_STAGE" in reference|segment|26|27) TASK_CAP=${3:-8};; esac
case "$TASK_STAGE:$TASK_ACTION" in
    reference:check|reference:dry-run|reference:drive|reference:record|26:check|26:dry-run|26:drive|26:record)
        TASK_HELPER=tools/model26_test.sh ;;
    segment:check|segment:dry-run|segment:drive|segment:record|27:check|27:dry-run|27:drive|27:record)
        TASK_HELPER=tools/model27_test.sh ;;
    baseline:check|baseline:dry-run|baseline:drive|baseline:record)
        TASK_HELPER=tools/model24_straight35_test.sh ;;
    exit:check|exit:dry-run|exit:drive|exit:record)
        TASK_HELPER=tools/model24_exit_test.sh ;;
    map:check|map:dry-run|map:shadow|map:record)
        TASK_HELPER=tools/model25_test.sh ;;
    *) printf 'Unknown stage/action: %s %s. Run bash tools/field_test.sh help.\n' "$TASK_STAGE" "$TASK_ACTION" >&2; exit 2 ;;
esac
TASK_PYTHON="$HOME/venv/torch210/bin/python"
[[ -x "$TASK_PYTHON" ]] || { printf 'Missing %s\n' "$TASK_PYTHON" >&2; exit 1; }
"$TASK_PYTHON" - "$TASK_ROOT" "$TASK_CAP" <<'PY'
from pathlib import Path
import math,subprocess,sys,yaml
root=Path(sys.argv[1]);cap=float(sys.argv[2])
if not math.isfinite(cap) or not 0<cap<=8:raise SystemExit('Command cap must be in (0,8] m/s')
branch=subprocess.check_output(['git','branch','--show-current'],cwd=root,text=True).strip()
if branch!='main':raise SystemExit('Expected main for this comparison; current branch: '+branch)
cfg=yaml.safe_load((root/'src/f1tenth_ros/f1tenth_stack/config/vesc.yaml').read_text())['/**']['ros__parameters']
for key,expected in dict(speed_to_erpm_gain=3350.,speed_to_erpm_offset=0.,
        steering_angle_to_servo_gain=1.,steering_angle_to_servo_offset=.512).items():
    if type(cfg[key]) is not float or abs(cfg[key]-expected)>1e-8:
        raise SystemExit('Calibration differs from today\'s comparison: %s=%r; preserve/review the Jetson edits before changing it.'%(key,cfg[key]))
PY
exec bash "$TASK_HELPER" "$TASK_ACTION" "$TASK_CAP"
