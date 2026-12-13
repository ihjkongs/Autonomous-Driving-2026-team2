#!/usr/bin/env bash
set -euo pipefail
K9_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
K9_ACTION=${1:-help}
K9_CAP=${2:-3}
K9_DEVICE=${3:-auto}
case "$K9_DEVICE" in auto|cpu|cuda:0) ;; *) echo 'Device must be auto, cpu or cuda:0' >&2; exit 2;; esac
if [[ ${K9_CLEAN_ENV:-0} != 1 ]]; then
  exec env -i HOME="$HOME" USER="$(id -un)" LOGNAME="$(id -un)" \
    PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    TERM="${TERM:-xterm}" LANG="${LANG:-C.UTF-8}" \
    ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-0}" ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-0}" \
    K9_CLEAN_ENV=1 PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 bash --noprofile --norc "$K9_ROOT/k9_trial/run.sh" "$@"
fi
cd "$K9_ROOT"
if [[ "$K9_ACTION" == help || "$K9_ACTION" == --help ]]; then
  cat <<'HELP'
K9 Smooth1 EXPERIMENT (original neural weights; weak straight-end filter; fixed4/7)
bash k9_trial/run.sh build
bash k9_trial/run.sh check [3|6|8] [auto|cpu|cuda:0]  # no motor commands
bash k9_trial/run.sh dry-run [3|6|8] [device]        # prediction only
bash k9_trial/run.sh drive [3|6|8] [device]          # waits for keyboard l
bash k9_trial/run.sh record [3|6|8] [device]         # actual settings + bag
bash k9_trial/run.sh keyboard                      # l=start, s=stop
bash k9_trial/run.sh list
HELP
  exit 0
fi
if [[ "$K9_ACTION" == list ]]; then
  find "$HOME" -maxdepth 1 -type d -name 'drive_k9_*' ! -name '*_settings' | sort -r
  exit 0
fi
case "$K9_ACTION" in build|check|dry-run|drive|record|keyboard) ;; *) echo 'Unknown K9 action' >&2; exit 2;; esac
if [[ ! -f /opt/ros/foxy/setup.bash ]]; then echo 'Run these field commands on the Jetson with ROS2 Foxy.' >&2; exit 1; fi
set +u
source /opt/ros/foxy/setup.bash
set -u
if [[ "$K9_ACTION" == build ]]; then
  /usr/bin/python3 k9_trial/tools/build_workspace.py build --symlink-install --packages-up-to f1tenth_stack \
    --cmake-args -DPYTHON_EXECUTABLE=/usr/bin/python3
  exit 0
fi
if [[ ! -f install/setup.bash ]]; then echo 'Run bash k9_trial/run.sh build first.' >&2; exit 1; fi
set +u
source install/setup.bash
set -u
K9_PYTHON="$HOME/venv/torch210/bin/python"
if [[ ! -x "$K9_PYTHON" ]]; then echo "PyTorch interpreter missing: $K9_PYTHON" >&2; exit 1; fi
K9_CAP=$("$K9_PYTHON" -c 'import sys;sys.path.insert(0,"k9_trial/tools");from k9_profile import checked_cap;print(checked_cap(sys.argv[1]))' "$K9_CAP")
K9_LABEL=${K9_CAP%.0}
K9_DEVICE_LABEL=${K9_DEVICE//:/_}
K9_RECEIPT="$K9_ROOT/k9_trial/local/preflight_${K9_LABEL}_${K9_DEVICE_LABEL}.json"
case "$K9_ACTION" in
  check)
    "$K9_PYTHON" k9_trial/tools/preflight.py --cap "$K9_CAP" --device "$K9_DEVICE" --output "$K9_RECEIPT"
    exec "$K9_PYTHON" k9_trial/tools/field.py --no-running
    ;;
  dry-run|drive)
    "$K9_PYTHON" k9_trial/tools/field.py --no-running
    K9_DRY=true
    if [[ "$K9_ACTION" == drive ]]; then
      "$K9_PYTHON" k9_trial/tools/preflight.py --cap "$K9_CAP" --device "$K9_DEVICE" --output "$K9_RECEIPT" --receipt-only
      K9_DRY=false
    fi
    exec ros2 launch f1tenth_stack bringup_launch.py \
      "project_root:=$K9_ROOT" "agent_python:=$K9_PYTHON" "agent_device:=$K9_DEVICE" agent_backend:=torchscript \
      "policy_file:=$K9_ROOT/k9_trial/models/driving_policy_99d_K9_A7_0039m_off.ts" \
      "agent_config:=$K9_ROOT/k9_trial/configs/agent.yaml" \
      "vesc_config:=$K9_ROOT/k9_trial/configs/vesc.yaml" \
      "sensors_config:=$K9_ROOT/k9_trial/configs/sensors.yaml" \
      "mux_config:=$K9_ROOT/k9_trial/configs/mux.yaml" \
      "speed_limit:=$K9_CAP" max_acceleration:=4.0 max_deceleration:=7.0 \
      enable_agent:=true enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true "dry_run:=$K9_DRY"
    ;;
  keyboard) exec ros2 run f1tenth_stack agent_keyboard ;;
  record)
    K9_BAG="$HOME/drive_k9_smooth1_limit${K9_LABEL}_a4_d7_${K9_DEVICE_LABEL}_$(date +%Y%m%d_%H%M%S)"
    "$K9_PYTHON" k9_trial/tools/field.py --cap "$K9_CAP" --device "$K9_DEVICE" --snapshot "${K9_BAG}_settings"
    if [[ -f "$K9_RECEIPT" ]]; then cp "$K9_RECEIPT" "${K9_BAG}_settings/preflight.json"; fi
    printf 'Recording: %s\nSettings: %s_settings\n' "$K9_BAG" "$K9_BAG"
    exec ros2 bag record -o "$K9_BAG" /scan /agent/prediction /agent/nominal_command \
      /agent/command_preview /agent/compensated_candidate /agent/assist_status /agent/control \
      /agent/steering_filter_status /drive /ackermann_cmd /commands/motor/speed /commands/servo/position /sensors/core \
      /sensors/servo_position_command /odom /tf /tf_static /rosout /parameter_events /diagnostics
    ;;
esac
