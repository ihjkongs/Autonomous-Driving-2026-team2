#!/usr/bin/env bash
# Jetson helper for the exact frozen Model24 test. Does not change calibration.
set -eo pipefail
TASK_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
TASK_ACTION=${1:-help}
TASK_CAP=${2:-6.0}
TASK_VARIANT=${3:-original}
TASK_POLICY="$TASK_ROOT/src/f1tenth/results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real/driving_policy.ts"
TASK_AGENT_CONFIG="$TASK_ROOT/src/f1tenth_ros/f1tenth_stack/config/agent_model24.yaml"
TASK_EXPECTED_SHA=c4bca85e80249821a9f484ec0df7693b17c1887d576d3b2f9c947ed9faaa1063
TASK_DECELERATION=4.0
TASK_LABEL=model24
case "$TASK_VARIANT" in
    original) ;;
    decel6)
        TASK_POLICY="${TASK_POLICY%.ts}_decel6.ts"
        TASK_AGENT_CONFIG="${TASK_AGENT_CONFIG%.yaml}_decel6.yaml"
        TASK_MANIFEST="$(dirname "$TASK_POLICY")/deployment_decel6.json"
        TASK_EXPECTED_SHA=197a5bb0f080ea4675d0137d3b8d4e7a936cfaf56be92df29a6ebaf69f146b56
        TASK_DECELERATION=6.0
        TASK_LABEL=model24_decel6
        ;;
    straight)
        TASK_POLICY="${TASK_POLICY%.ts}_decel6_straight.ts"
        TASK_AGENT_CONFIG="${TASK_AGENT_CONFIG%.yaml}_decel6_straight.yaml"
        TASK_MANIFEST="$(dirname "$TASK_POLICY")/deployment_decel6_straight.json"
        TASK_EXPECTED_SHA=bcc64c6a1fa90816b88ac681226eb2f83aa076343a79ca75e955dd916407a580
        TASK_DECELERATION=6.0
        TASK_LABEL=model24_decel6_straight
        ;;
    straight35)
        TASK_POLICY="${TASK_POLICY%.ts}_decel6_straight35.ts"
        TASK_AGENT_CONFIG="${TASK_AGENT_CONFIG%.yaml}_decel6_straight35.yaml"
        TASK_MANIFEST="$(dirname "$TASK_POLICY")/deployment_decel6_straight35.json"
        TASK_EXPECTED_SHA=69757f2fa5e59cd82e9984f7466634108fe99d8dd637e8b3b612df7773036d47
        TASK_DECELERATION=6.0
        TASK_LABEL=model24_decel6_straight35
        ;;
    *) printf 'Unknown Model24 variant: %s\n' "$TASK_VARIANT" >&2; exit 2 ;;
esac
TASK_VESC_CONFIG="$TASK_ROOT/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml"
TASK_PYTHON="$HOME/venv/torch210/bin/python"

if [[ "$TASK_ACTION" == help || "$TASK_ACTION" == --help || "$TASK_ACTION" == -h ]]; then
    cat <<'HELP'
bash tools/model24_test.sh check [6.0]    # CPU/CUDA/model/config/USB checks; no commands to motors
bash tools/model24_test.sh dry-run [6.0]  # full stack, predictions only; keyboard l still required
bash tools/model24_test.sh drive [6.0]    # full stack, waits for keyboard l; s stops
bash tools/model24_test.sh record [6.0]   # timestamped bag + actual parameters/settings
bash tools/model24_test.sh keyboard      # use in a separate SSH TTY: l=start, s=stop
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
    raise SystemExit('Model24 policy hash mismatch')
p=yaml.safe_load(Path(sys.argv[2]).read_text())['agent_node']['ros__parameters']
if p.get('response_compensation_file') or p.get('left_turn_assist') or p.get('enable_speed_limiter'):
    raise SystemExit('Use the Model24 config without extra response/assist/rate limiting')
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
if not os.path.exists(port):
    raise SystemExit('VESC port missing: %s; check USB/cdc_acm/udev before launch' % port)
if not os.access(port,os.R_OK|os.W_OK): raise SystemExit('VESC port lacks read/write permission: '+port)
print('VESC port: %s -> %s' % (port,os.path.realpath(port)),flush=True)
PY
}

case "$TASK_ACTION" in
    check)
        verify_files
        "$TASK_PYTHON" tools/model24_preflight.py --speed-cap "$TASK_CAP" --variant "$TASK_VARIANT"
        check_device
        printf 'Jetson software/config/device checks passed. No motor commands sent.\n'
        ;;
    dry-run|drive)
        verify_files
        check_device
        # Refuse to layer another stack on top of an existing drive publisher/driver.
        TASK_NODES=$(ros2 node list)
        if printf '%s\n' "$TASK_NODES" | grep -Eq '^/(agent_node|vesc_driver_node|ackermann_to_vesc_node|ackermann_mux)$'; then
            printf 'An existing driving stack is running. Stop its launch with Ctrl+C before relaunching.\n' >&2
            exit 1
        fi
        TASK_DRY=false
        if [[ "$TASK_ACTION" == dry-run ]]; then TASK_DRY=true; fi
        exec ros2 launch f1tenth_stack bringup_launch.py \
            "project_root:=$TASK_ROOT" \
            "agent_python:=$TASK_PYTHON" \
            "agent_config:=$TASK_AGENT_CONFIG" \
            "policy_file:=$TASK_POLICY" \
            "vesc_config:=$TASK_VESC_CONFIG" \
            "speed_limit:=$TASK_CAP" \
            enable_agent:=true \
            enable_speed_limiter:=false \
            max_acceleration:=3.0 "max_deceleration:=$TASK_DECELERATION" \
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
        cp "$TASK_AGENT_CONFIG" "$TASK_SNAPSHOT/agent_model24.yaml"
        cp "$TASK_VESC_CONFIG" "$TASK_SNAPSHOT/vesc.yaml"
        git rev-parse HEAD > "$TASK_SNAPSHOT/git_commit.txt"
        git diff -- src/f1tenth_ros/f1tenth_stack/config/vesc.yaml > "$TASK_SNAPSHOT/vesc_local_changes.diff"
        sha256sum "$TASK_POLICY" > "$TASK_SNAPSHOT/policy_sha256.txt"
        ros2 node list > "$TASK_SNAPSHOT/nodes.actual.txt"
        printf '%s\n' "${ROS_DOMAIN_ID:-0}" > "$TASK_SNAPSHOT/ros_domain_id.txt"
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
        "$TASK_PYTHON" - "$TASK_SNAPSHOT/agent_node.actual.yaml" "$TASK_CAP" "$TASK_POLICY" <<'PY'
import sys,yaml
from pathlib import Path
cfg=yaml.safe_load(Path(sys.argv[1]).read_text())
p=next(iter(cfg.values()))['ros__parameters']
expected=dict(dry_run=False,keyboard_control=True,enable_speed_limiter=False,left_turn_assist=False,response_compensation_file='')
for k,v in expected.items():
    if p.get(k)!=v: raise SystemExit('Runtime parameter mismatch: %s=%r, expected %r' % (k,p.get(k),v))
if abs(p['speed_limit']-float(sys.argv[2]))>1e-6: raise SystemExit('Bag name cap differs from running cap')
if Path(p['policy_file']).resolve()!=Path(sys.argv[3]).resolve(): raise SystemExit('Running policy is not Model24')
PY
        printf 'ROS bag: %s\nSettings: %s\nStop driving with s, then stop this recording with Ctrl+C.\n' "$TASK_DIR" "$TASK_SNAPSHOT"
        exec ros2 bag record -o "$TASK_DIR" \
            /scan /agent/prediction /agent/nominal_command \
            /agent/compensated_candidate /agent/command_preview /drive \
            /ackermann_cmd /commands/motor/speed /commands/servo/position \
            /sensors/core /odom /tf /tf_static /agent/control /agent/assist_status \
            /parameter_events /rosout
        ;;
esac
