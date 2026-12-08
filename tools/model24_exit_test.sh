#!/usr/bin/env bash
# Separate Model24 corridor-exit experiment; frozen CNN, new causal controller. Does not change calibration.
set -eo pipefail
TASK_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
TASK_ACTION=${1:-help}
TASK_CAP=${2:-6.0}
TASK_DEVICE=${3:-auto}
case "$TASK_DEVICE" in auto|cpu|cuda:0) ;; *) printf 'Device must be auto, cpu or cuda:0.\n' >&2; exit 2;; esac
TASK_BACKEND=${4:-torchscript}
case "$TASK_BACKEND" in torchscript|split) ;; *) printf 'Backend must be torchscript or split.\n' >&2; exit 2;; esac
TASK_VARIANT=exit_release
TASK_POLICY="$TASK_ROOT/src/f1tenth/results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real/driving_policy_exit_release.ts"
TASK_AGENT_CONFIG="$TASK_ROOT/src/f1tenth_ros/f1tenth_stack/config/agent_model24_exit.yaml"
TASK_MANIFEST="$(dirname "$TASK_POLICY")/deployment_exit_release.json"
TASK_EXPECTED_SHA=4e389ebf9ce19b8d012f124bb5641d3e07c1a1cf7b15b885ec35486c69ddbde4
TASK_DECELERATION=6.0
TASK_LABEL=model24_exit
TASK_VESC_CONFIG="$TASK_ROOT/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml"
TASK_PYTHON="$HOME/venv/torch210/bin/python"
TASK_EXTRA_TOPICS=()

# Opt-in companion profile; the existing exit helper keeps its original default.
if [[ ${MODEL24_SEGMENT_TEST:-0} == 1 ]]; then
    TASK_POLICY="$(dirname "$TASK_POLICY")/driving_policy_segment_acceleration.ts"
    TASK_MANIFEST="${TASK_POLICY%.ts}.json"
    TASK_EXPECTED_SHA=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha256"])' "$TASK_MANIFEST")
    TASK_AGENT_CONFIG="$TASK_ROOT/src/f1tenth_ros/f1tenth_stack/config/agent_model24_segment.yaml"
    TASK_LABEL=model24_segment_acceleration
fi

# Canonical registered identities26/27 use the same proven launch/record path.
# Their frozen vehicle files reproduce the reference without editing live YAML.
if [[ -n ${DRIVING_MODEL_NUMBER:-} ]]; then
    mapfile -t TASK_PROFILE < <(python3 "$TASK_ROOT/tools/driving_model_registry.py" "$DRIVING_MODEL_NUMBER" --shell)
    if [[ ${#TASK_PROFILE[@]} != 7 ]]; then
        printf 'Could not verify registered driving model %s.\n' "$DRIVING_MODEL_NUMBER" >&2
        exit 1
    fi
    TASK_POLICY="$TASK_ROOT/${TASK_PROFILE[0]}"
    TASK_AGENT_CONFIG="$TASK_ROOT/${TASK_PROFILE[1]}"
    TASK_MANIFEST="$TASK_ROOT/${TASK_PROFILE[2]}"
    TASK_EXPECTED_SHA="${TASK_PROFILE[3]}"
    TASK_VESC_CONFIG="$TASK_ROOT/${TASK_PROFILE[4]}"
    TASK_LABEL="${TASK_PROFILE[5]}"
    printf 'Model%s: %s\n' "$DRIVING_MODEL_NUMBER" "${TASK_PROFILE[6]}"
fi

# Explicit trial profile. The frozen Model26 reference and Model27 are untouched.
if [[ ${MODEL26_JTURN_TEST:-0} == 1 ]]; then
    mapfile -t TASK_PROFILE < <(python3 "$TASK_ROOT/tools/model26_jturn_profile.py" --shell)
    if [[ ${#TASK_PROFILE[@]} != 7 ]]; then
        printf 'Could not verify the J-turn trial release.\n' >&2
        exit 1
    fi
    TASK_POLICY="$TASK_ROOT/${TASK_PROFILE[0]}"
    TASK_AGENT_CONFIG="$TASK_ROOT/${TASK_PROFILE[1]}"
    TASK_MANIFEST="$TASK_ROOT/${TASK_PROFILE[2]}"
    TASK_EXPECTED_SHA="${TASK_PROFILE[3]}"
    TASK_VESC_CONFIG="$TASK_ROOT/${TASK_PROFILE[4]}"
    TASK_LABEL="${TASK_PROFILE[5]}"
    TASK_EXTRA_TOPICS=(/agent/corner_status)
    printf 'Model26 J-turn trial: %s\n' "${TASK_PROFILE[6]}"
fi
if [[ "$TASK_DEVICE" != auto ]]; then
    TASK_LABEL="${TASK_LABEL}_${TASK_DEVICE//:/_}"
fi
if [[ "$TASK_BACKEND" != torchscript ]]; then
    TASK_LABEL="${TASK_LABEL}_${TASK_BACKEND}"
fi

if [[ "$TASK_ACTION" == help || "$TASK_ACTION" == --help || "$TASK_ACTION" == -h ]]; then
    cat <<'HELP'
bash tools/model24_exit_test.sh check [6.0] [auto|cpu|cuda:0]    # checks; no motor commands
bash tools/model24_exit_test.sh dry-run [6.0] [auto|cpu|cuda:0]  # predictions only
bash tools/model24_exit_test.sh drive [6.0] [auto|cpu|cuda:0]    # waits for l; s stops
bash tools/model24_exit_test.sh record [6.0] [auto|cpu|cuda:0]   # bag + actual parameters/settings
bash tools/model24_exit_test.sh keyboard      # use in a separate SSH TTY: l=start, s=stop
HELP
    exit 0
fi
case "$TASK_ACTION" in check|dry-run|drive|record|keyboard) ;; *) printf 'Unknown action: %s\n' "$TASK_ACTION" >&2; exit 2;; esac
cd "$TASK_ROOT"
if [[ ! -f "$TASK_ROOT/install/setup.bash" ]]; then
    printf 'Build f1tenth_stack first, then source install/setup.bash.\n' >&2
    exit 1
fi
source "$TASK_ROOT/install/setup.bash"
if [[ ! -x "$TASK_PYTHON" ]]; then
    printf 'Missing PyTorch interpreter: %s\n' "$TASK_PYTHON" >&2
    exit 1
fi
source "$HOME/venv/torch210/bin/activate"
command -v ros2 >/dev/null
"$TASK_PYTHON" - "$TASK_CAP" <<'PY'
import math,sys
cap=float(sys.argv[1])
if not math.isfinite(cap) or not 0 < cap <= 8: raise SystemExit('speed cap must be in (0,8] m/s')
PY

verify_files() {
    "$TASK_PYTHON" - "$TASK_POLICY" "$TASK_AGENT_CONFIG" "$TASK_EXPECTED_SHA" <<'PY'
import hashlib,sys,yaml
from pathlib import Path
expected=sys.argv[3]
if hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()!=expected:
    raise SystemExit('Selected policy hash mismatch')
p=yaml.safe_load(Path(sys.argv[2]).read_text())['agent_node']['ros__parameters']
if p.get('response_compensation_file') or p.get('left_turn_assist') or p.get('enable_speed_limiter'):
    raise SystemExit('Use the selected profile without extra response/assist/rate limiting')
PY
}

check_device() {
    "$TASK_PYTHON" - "$TASK_VESC_CONFIG" <<'PY'
import os,sys,yaml
from pathlib import Path
cfg=yaml.safe_load(Path(sys.argv[1]).read_text())['/**']['ros__parameters']
port=cfg['port']
for key in ['speed_to_erpm_gain','speed_to_erpm_offset','steering_angle_to_servo_gain','steering_angle_to_servo_offset']:
    v=cfg[key]
    if type(v) is not float: raise SystemExit('%s must be a YAML double, got %r' % (key,v))
    print('%s: %s' % (key,v),flush=True)
for k,expected in [('speed_to_erpm_gain',3350.),('speed_to_erpm_offset',0.),('steering_angle_to_servo_gain',1.),('steering_angle_to_servo_offset',.512)]:
    if abs(cfg[k]-expected)>1e-8: raise SystemExit('Calibration differs from this experiment: %s=%s' % (k,cfg[k]))
if not os.path.exists(port):
    raise SystemExit('VESC port missing: %s; check USB/cdc_acm/udev before launch' % port)
if not os.access(port,os.R_OK|os.W_OK): raise SystemExit('VESC port lacks read/write permission: '+port)
print('VESC port: %s -> %s' % (port,os.path.realpath(port)),flush=True)
PY
}

case "$TASK_ACTION" in
    check)
        verify_files
        TASK_PREFLIGHT_REPORT="$HOME/model${DRIVING_MODEL_NUMBER:-24}_preflight_$(date +%Y%m%d_%H%M%S).json"
        if [[ ${MODEL26_JTURN_TEST:-0} == 1 ]]; then
            TASK_PREFLIGHT_REPORT="$HOME/model26_jturn_preflight_${TASK_DEVICE//:/_}_${TASK_BACKEND}_$(date +%Y%m%d_%H%M%S).json"
        fi
        printf 'Preflight timing report (also retained on timing failure): %s\n' "$TASK_PREFLIGHT_REPORT"
        if [[ ${MODEL26_JTURN_TEST:-0} == 1 ]]; then
            "$TASK_PYTHON" tools/model26_jturn_preflight.py --speed-cap "$TASK_CAP" --device "$TASK_DEVICE" --backend "$TASK_BACKEND" --output "$TASK_PREFLIGHT_REPORT"
        else
            "$TASK_PYTHON" tools/model24_exit_preflight.py --speed-cap "$TASK_CAP" --policy "$TASK_POLICY" --device "$TASK_DEVICE" --backend "$TASK_BACKEND" --output "$TASK_PREFLIGHT_REPORT"
        fi
        check_device
        printf 'Jetson software/config/device checks passed. No motor commands sent.\n'
        ;;
    dry-run|drive)
        verify_files
        check_device
        # Refuse to layer another stack on top of an existing drive publisher/driver.
        TASK_NODES=$(ros2 node list)
        if printf '%s\n' "$TASK_NODES" | grep -Eq '^/(agent_node|vesc_driver_node|ackermann_to_vesc_node|ackermann_mux|key_teleop)$'; then
            printf 'An existing driving stack is running. Stop its launch with Ctrl+C before relaunching.\n' >&2
            exit 1
        fi
        TASK_DRY=false
        if [[ "$TASK_ACTION" == dry-run ]]; then TASK_DRY=true; fi
        exec ros2 launch f1tenth_stack bringup_launch.py \
            "project_root:=$TASK_ROOT" \
            "agent_python:=$TASK_PYTHON" \
            "agent_device:=$TASK_DEVICE" \
            "agent_backend:=$TASK_BACKEND" \
            "agent_config:=$TASK_AGENT_CONFIG" \
            "policy_file:=$TASK_POLICY" \
            "vesc_config:=$TASK_VESC_CONFIG" \
            "speed_limit:=$TASK_CAP" \
            enable_agent:=true \
            enable_speed_limiter:=false \
            max_acceleration:=6.0 "max_deceleration:=$TASK_DECELERATION" \
            left_turn_assist:=false keyboard_control:=true \
            "dry_run:=$TASK_DRY"
        ;;
    keyboard)
        exec ros2 run f1tenth_stack agent_keyboard
        ;;
    record)
        verify_files
        TASK_DIR="$HOME/drive_${TASK_LABEL}_limit${TASK_CAP%.0}_$(date +%Y%m%d_%H%M%S)"
        TASK_SNAPSHOT="${TASK_DIR}_settings"
        mkdir "$TASK_SNAPSHOT"
        cp "$TASK_AGENT_CONFIG" "$TASK_SNAPSHOT/$(basename "$TASK_AGENT_CONFIG")"
        cp "$TASK_VESC_CONFIG" "$TASK_SNAPSHOT/vesc.yaml"
        git rev-parse HEAD > "$TASK_SNAPSHOT/git_commit.txt"
        git diff -- src/f1tenth_ros/f1tenth_stack/config/vesc.yaml > "$TASK_SNAPSHOT/vesc_local_changes.diff"
        sha256sum "$TASK_POLICY" > "$TASK_SNAPSHOT/policy_sha256.txt"
        ros2 node list > "$TASK_SNAPSHOT/nodes.actual.txt"
        printf '%s\n' "${ROS_DOMAIN_ID:-0}" > "$TASK_SNAPSHOT/ros_domain_id.txt"
        printf '%s\n' "$TASK_DEVICE" > "$TASK_SNAPSHOT/requested_device.txt"
        printf '%s\n' "$TASK_BACKEND" > "$TASK_SNAPSHOT/policy_backend.txt"
        # Decel6 trial contained interleaved repeated VESC states. Preserve the
        # next run's endpoint identities to distinguish duplicate publishers.
        if ros2 topic info --help | grep -q -- '--verbose'; then
            ros2 topic info /sensors/core --verbose > "$TASK_SNAPSHOT/sensors_core_publishers.txt"
        else
            ros2 topic info /sensors/core > "$TASK_SNAPSHOT/sensors_core_publishers.txt"
        fi
        if [[ -n ${TASK_MANIFEST:-} ]]; then
            cp "$TASK_MANIFEST" "$TASK_SNAPSHOT/$(basename "$TASK_MANIFEST")"
        fi
        if [[ ${MODEL26_JTURN_TEST:-0} == 1 ]]; then
            # Retain the matching successful hardware-runtime check, if present.
            "$TASK_PYTHON" - "$TASK_CAP" "$TASK_EXPECTED_SHA" "$TASK_SNAPSHOT" "$TASK_DEVICE" "$TASK_BACKEND" <<'PY'
import json,sys,shutil
from pathlib import Path
for file in sorted(Path.home().glob('model26_jturn_preflight_*.json'),reverse=True):
    try: report=json.loads(file.read_text())
    except (OSError,ValueError): continue
    if (report.get('passed') and report.get('policy_sha256')==sys.argv[2]
            and report.get('speed_cap_mps')==float(sys.argv[1])
            and report.get('requested_device','auto')==sys.argv[4]
            and report.get('backend','torchscript')==sys.argv[5]
            and (sys.argv[4]=='auto' or report.get('device')==sys.argv[4])):
        shutil.copyfile(file,Path(sys.argv[3])/'preflight.actual.json')
        break
else:
    print('No matching passed J-turn timing report was found for this settings snapshot.',file=sys.stderr)
PY
        fi
        # ROS dump failure must be visible; do not record under an unverified label.
        # Foxy needs --print; newer CLI versions print YAML by default.
        # https://github.com/ros2/ros2cli/blob/foxy/ros2param/ros2param/verb/dump.py
        TASK_DUMP_OPTIONS=()
        if ros2 param dump --help | grep -q -- '--print'; then
            TASK_DUMP_OPTIONS=(--print)
        fi
        ros2 param dump /agent_node "${TASK_DUMP_OPTIONS[@]}" > "$TASK_SNAPSHOT/agent_node.actual.yaml"
        ros2 param dump /ackermann_to_vesc_node "${TASK_DUMP_OPTIONS[@]}" > "$TASK_SNAPSHOT/ackermann_to_vesc.actual.yaml"
        ros2 param dump /vesc_driver_node "${TASK_DUMP_OPTIONS[@]}" > "$TASK_SNAPSHOT/vesc_driver.actual.yaml"
        "$TASK_PYTHON" - "$TASK_SNAPSHOT/agent_node.actual.yaml" "$TASK_CAP" "$TASK_POLICY" "$TASK_DEVICE" "$TASK_BACKEND" <<'PY'
import sys,yaml
from pathlib import Path
cfg=yaml.safe_load(Path(sys.argv[1]).read_text())
p=next(iter(cfg.values()))['ros__parameters']
expected=dict(dry_run=False,keyboard_control=True,enable_speed_limiter=False,left_turn_assist=False,response_compensation_file='')
for k,v in expected.items():
    if p.get(k)!=v: raise SystemExit('Runtime parameter mismatch: %s=%r, expected %r' % (k,p.get(k),v))
if abs(p['speed_limit']-float(sys.argv[2]))>1e-6: raise SystemExit('Bag name cap differs from running cap')
if Path(p['policy_file']).resolve()!=Path(sys.argv[3]).resolve(): raise SystemExit('Running policy differs from the selected model')
if p.get('device','auto')!=sys.argv[4]: raise SystemExit('Recording device differs from running agent device; pass the same third argument as drive')
if p.get('policy_backend','torchscript')!=sys.argv[5]: raise SystemExit('Recording backend differs from running agent backend; use the same helper/arguments as drive')
PY
        printf 'ROS bag: %s\nSettings: %s\nStop driving with s, then stop this recording with Ctrl+C.\n' "$TASK_DIR" "$TASK_SNAPSHOT"
        exec ros2 bag record -o "$TASK_DIR" \
            /scan /agent/prediction /agent/nominal_command \
            /agent/compensated_candidate /agent/command_preview /drive \
            /ackermann_cmd /commands/motor/speed /commands/servo/position \
            /sensors/core /odom /tf /tf_static /agent/control /agent/assist_status \
            /agent/acceleration_status "${TASK_EXTRA_TOPICS[@]}" /parameter_events /rosout
        ;;
esac
