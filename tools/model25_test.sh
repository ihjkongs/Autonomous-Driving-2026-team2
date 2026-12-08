#!/usr/bin/env bash
# Opt-in Model25 experiment. Does not edit calibration or start from this laptop.
set -eo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
TASK_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
TASK_ACTION=${1:-help}
TASK_CAP=${2:-6}
TASK_PYTHON="$HOME/venv/torch210/bin/python"
TASK_MODEL="$TASK_ROOT/src/f1tenth/results/imitation/25_map_segment_hybrid_model24_1080_270_8mps_4frames"
if [[ "$TASK_ACTION" == help || "$TASK_ACTION" == --help ]]; then
    cat <<'HELP'
Run on the Jetson, in its repository:
  bash tools/model25_test.sh check 6     # hashes, calibration, CPU/CUDA, timing, USB; sends no motor commands
  bash tools/model25_test.sh dry-run 6   # active candidate, predictions only; no /drive publishing
  bash tools/model25_test.sh shadow 6    # drives the Model24 parent after l; map candidate is logged only
  bash tools/model25_test.sh drive 6     # active map control; blocked until the recorded qualification passes
  bash tools/model25_test.sh record 6    # snapshot real running settings and record; before l
  bash tools/model25_test.sh keyboard    # another SSH terminal: l=start, s=stop
Map/initial-pose viewer: laptop ssh -N -L 8789:127.0.0.1:8789 team2@JETSON_IP
Then http://127.0.0.1:8789 ; set vehicle centre and heading while stopped.
No policy, calibration or Git branch is changed by this script.
HELP
    exit 0
fi
case "$TASK_ACTION" in check|dry-run|shadow|drive|record|keyboard) ;; *) printf 'Unknown action: %s\n' "$TASK_ACTION" >&2; exit 2;; esac
cd "$TASK_ROOT"
[[ -f install/setup.bash && -x "$TASK_PYTHON" ]] || { printf 'Build f1tenth_stack and install ~/venv/torch210 first.\n' >&2; exit 1; }
source install/setup.bash
source "$HOME/venv/torch210/bin/activate"
"$TASK_PYTHON" - "$TASK_CAP" <<'PY'
import math,sys
x=float(sys.argv[1])
if not math.isfinite(x) or not 0<x<=8:raise SystemExit('Cap must be in (0,8] m/s')
PY
command -v ros2 >/dev/null

check_device() {
    "$TASK_PYTHON" - <<'PY'
import os,yaml
from pathlib import Path
p=yaml.safe_load(Path('src/f1tenth_ros/f1tenth_stack/config/vesc.yaml').read_text())['/**']['ros__parameters']['port']
if not os.path.exists(p):raise SystemExit('VESC USB device missing: '+p)
if not os.access(p,os.R_OK|os.W_OK):raise SystemExit('VESC USB permissions do not allow read/write: '+p)
print('VESC:',p,'->',os.path.realpath(p))
PY
}

case "$TASK_ACTION" in
    check)
        "$TASK_PYTHON" tools/model25_preflight.py --speed-cap "$TASK_CAP"
        check_device
        ;;
    dry-run|shadow|drive)
        "$TASK_PYTHON" tools/model25_preflight.py --files-only
        check_device
        TASK_NODES=$(ros2 node list)
        if printf '%s\n' "$TASK_NODES" | grep -Eq '^/(agent_node|vesc_driver_node|ackermann_to_vesc_node|ackermann_mux)$'; then
            printf 'Stop the existing driving launch with Ctrl+C before launching another stack.\n' >&2
            exit 1
        fi
        TASK_MODE=active; TASK_DRY=false
        if [[ "$TASK_ACTION" == dry-run ]]; then TASK_DRY=true; fi
        if [[ "$TASK_ACTION" == shadow ]]; then TASK_MODE=shadow; fi
        if [[ "$TASK_ACTION" == drive ]]; then
            "$TASK_PYTHON" - "$TASK_MODEL/deployment.json" <<'PY'
import json,sys
m=json.load(open(sys.argv[1]))
if not m['active_drive_qualified']:
    raise SystemExit('Active Model25 drive has not passed its qualification. Use dry-run/shadow. See '+m['validation_report'])
PY
        fi
        exec ros2 launch f1tenth_stack model25_launch.py \
            "project_root:=$TASK_ROOT" "agent_python:=$TASK_PYTHON" \
            "map_mode:=$TASK_MODE" "speed_limit:=$TASK_CAP" "dry_run:=$TASK_DRY"
        ;;
    keyboard)
        exec ros2 run f1tenth_stack agent_keyboard
        ;;
    record)
        "$TASK_PYTHON" tools/model25_preflight.py --files-only
        TASK_STAMP=$(date +%Y%m%d_%H%M%S)
        TASK_TMP=$(mktemp -d)
        trap 'rm -rf -- "$TASK_TMP"' EXIT
        TASK_DUMP=()
        if ros2 param dump --help | grep -q -- '--print'; then TASK_DUMP=(--print); fi
        ros2 param dump /agent_node "${TASK_DUMP[@]}" > "$TASK_TMP/agent_node.actual.yaml"
        TASK_MODE=$("$TASK_PYTHON" - "$TASK_TMP/agent_node.actual.yaml" "$TASK_CAP" "$TASK_MODEL" <<'PY'
import sys,yaml
from pathlib import Path
x=yaml.safe_load(Path(sys.argv[1]).read_text());p=next(iter(x.values()))['ros__parameters']
if p.get('map_mode') not in ('shadow','active'):raise SystemExit('The running agent is not Model25')
if abs(p['speed_limit']-float(sys.argv[2]))>1e-6:raise SystemExit('Requested bag cap differs from the running cap')
if Path(p['map_profile_file']).resolve()!=Path(sys.argv[3]+'/profile.yaml').resolve():raise SystemExit('Wrong Model25 profile')
if p.get('enable_speed_limiter') or p.get('left_turn_assist') or p.get('response_compensation_file'):raise SystemExit('Unexpected stacked modifiers')
print(p['map_mode']+('_dry' if p['dry_run'] else ''))
PY
)
        TASK_DIR="$HOME/drive_model25_${TASK_MODE}_limit${TASK_CAP%.0}_${TASK_STAMP}"
        TASK_SETTINGS="${TASK_DIR}_settings"
        mkdir "$TASK_SETTINGS"
        cp "$TASK_TMP/agent_node.actual.yaml" "$TASK_SETTINGS/"
        cp "$TASK_MODEL/deployment.json" "$TASK_MODEL/profile.yaml" "$TASK_MODEL/landmarks.json" "$TASK_SETTINGS/"
        cp src/f1tenth_ros/f1tenth_stack/config/vesc.yaml "$TASK_SETTINGS/"
        ros2 param dump /ackermann_to_vesc_node "${TASK_DUMP[@]}" > "$TASK_SETTINGS/ackermann_to_vesc.actual.yaml"
        ros2 param dump /vesc_driver_node "${TASK_DUMP[@]}" > "$TASK_SETTINGS/vesc_driver.actual.yaml"
        "$TASK_PYTHON" - "$TASK_SETTINGS" <<'PY'
from pathlib import Path
import json,sys,yaml
d=Path(sys.argv[1]);m=json.loads((d/'deployment.json').read_text())
p=next(iter(yaml.safe_load((d/'ackermann_to_vesc.actual.yaml').read_text()).values()))['ros__parameters']
for k,v in m['expected_vehicle_calibration'].items():
    if abs(p[k]-v)>1e-6:raise SystemExit('Runtime calibration mismatch: '+k)
PY
        git rev-parse HEAD > "$TASK_SETTINGS/git_commit.txt"
        git diff -- src/f1tenth_ros/f1tenth_stack/config/vesc.yaml > "$TASK_SETTINGS/vesc_local_changes.diff"
        ros2 node list > "$TASK_SETTINGS/nodes.actual.txt"
        ros2 topic info /sensors/core > "$TASK_SETTINGS/sensors_core_publishers.txt"
        date --iso-8601=seconds > "$TASK_SETTINGS/record_started.txt"
        printf 'ROS bag: %s\nSettings: %s\ns stops driving. Ctrl+C stops recording.\n' "$TASK_DIR" "$TASK_SETTINGS"
        # Keep the trap active until ros2 finishes so the temporary directory is removed.
        ros2 bag record -o "$TASK_DIR" /scan /sensors/core /odom /tf /tf_static \
            /drive /ackermann_cmd /commands/motor/speed /commands/servo/position \
            /agent/prediction /agent/command_preview /agent/control \
            /model25/nominal_command /model25/route_candidate /model25/status \
            /model25/pose /model25/initialpose /model25/map /model25/reference_path \
            /model25/scan_points /parameter_events /rosout
        ;;
esac
