#!/usr/bin/env bash
set -euo pipefail
SURVEY_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
SURVEY_ACTION=${1:-help}
if [[ ${SURVEY_CLEAN_ENV:-0} != 1 ]]; then
  exec env -i HOME="$HOME" USER="$(id -un)" LOGNAME="$(id -un)" \
    PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    TERM="${TERM:-xterm}" LANG="${LANG:-C.UTF-8}" \
    ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-2}" ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-0}" \
    SURVEY_CLEAN_ENV=1 PYTHONNOUSERSITE=1 \
    bash --noprofile --norc "$SURVEY_ROOT/survey/run.sh" "$@"
fi
cd "$SURVEY_ROOT"
case "$SURVEY_ACTION" in
  help|--help)
    printf '%s\n' 'Model5 + Dec1 original left assist: cap1.5, acceleration1, deceleration3; target14 complete laps.' \
      'bash survey/run.sh build | check | drive | record | keyboard | list' \
      'Island mapping: record-island | control [--speed 0.5 --reverse-speed 0.3 --port 8765]' \
      'Manual-only (no policy/GPU): manual-drive | record-manual | control'
    exit 0;;
  list)
    find "$HOME" -maxdepth 1 -type d \( -name 'survey_model5_v1_*' -o -name 'survey_island_model5_*' -o -name 'survey_island_manual_*' \) \
      ! -name '*_settings' -printf '%T@ %p\n' | sort -nr | cut -d' ' -f2-
    exit 0;;
  build|check|drive|manual-drive|record|record-island|record-manual|keyboard|control) ;;
  *) echo 'Unknown survey action' >&2; exit 2;;
esac
[[ -f /opt/ros/foxy/setup.bash ]] || { echo 'Run this command on the ROS2 Foxy Jetson.' >&2; exit 1; }
set +u
source /opt/ros/foxy/setup.bash
set -u
if [[ "$SURVEY_ACTION" == build ]]; then
  exec /usr/bin/python3 survey/tools/build_workspace.py build --symlink-install --packages-up-to f1tenth_stack \
    --cmake-args -DPYTHON_EXECUTABLE=/usr/bin/python3
fi
[[ -f install/setup.bash ]] || { echo 'Run bash survey/run.sh build first.' >&2; exit 1; }
set +u
source install/setup.bash
set -u
SURVEY_PYTHON="$HOME/venv/torch210/bin/python"
if [[ "$SURVEY_ACTION" == check || "$SURVEY_ACTION" == drive ]]; then
  [[ -x "$SURVEY_PYTHON" ]] || { echo "Missing $SURVEY_PYTHON" >&2; exit 1; }
fi
case "$SURVEY_ACTION" in
  check)
    /usr/bin/python3 survey/tools/field.py idle
    exec "$SURVEY_PYTHON" survey/tools/preflight.py;;
  drive)
    /usr/bin/python3 survey/tools/field.py idle
    "$SURVEY_PYTHON" survey/tools/preflight.py --receipt-only
    exec ros2 launch f1tenth_stack bringup_launch.py \
      "project_root:=$SURVEY_ROOT" "agent_python:=$SURVEY_PYTHON" \
      "policy_file:=$SURVEY_ROOT/src/f1tenth/results/imitation/5_bc_cnn_6mps_dagger_avgpool4_270pts/sim2real/driving_policy.ts" \
      "agent_config:=$SURVEY_ROOT/survey/configs/agent.yaml" \
      "vesc_config:=$SURVEY_ROOT/survey/configs/vesc.yaml" \
      "sensors_config:=$SURVEY_ROOT/survey/configs/sensors.yaml" \
      "mux_config:=$SURVEY_ROOT/survey/configs/mux.yaml" \
      speed_limit:=1.5 max_acceleration:=1.0 max_deceleration:=3.0 \
      enable_speed_limiter:=true left_turn_assist:=true \
      left_assist_steer:=0.45 left_assist_speed:=0.8 \
      left_assist_front_distance:=2.6 left_assist_left_distance:=3.0 \
      left_assist_front_min_distance:=1.5 left_assist_model_steer_max:=0.2 \
      keyboard_control:=true dry_run:=false;;
  manual-drive)
    /usr/bin/python3 survey/tools/field.py idle
    exec ros2 launch f1tenth_stack bringup_launch.py \
      "project_root:=$SURVEY_ROOT" enable_agent:=false \
      "vesc_config:=$SURVEY_ROOT/survey/configs/vesc.yaml" \
      "sensors_config:=$SURVEY_ROOT/survey/configs/sensors.yaml" \
      "mux_config:=$SURVEY_ROOT/survey/configs/mux.yaml";;
  record) exec /usr/bin/python3 survey/tools/field.py record;;
  record-island) exec /usr/bin/python3 survey/tools/field.py record --coverage;;
  record-manual) exec /usr/bin/python3 survey/tools/field.py record --coverage --manual-only;;
  control)
    /usr/bin/python3 survey/tools/field.py recording
    exec /usr/bin/python3 survey/tools/control_web.py "${@:2}";;
  keyboard)
    /usr/bin/python3 survey/tools/field.py recording
    exec ros2 run f1tenth_stack agent_keyboard;;
esac
