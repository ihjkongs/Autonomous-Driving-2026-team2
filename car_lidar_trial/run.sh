#!/usr/bin/env bash
set -euo pipefail
CAR_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
CAR_ACTION=${1:-help}
CAR_CAP=${2:-3}
CAR_SOLO=${3:-it0650}
CAR_GATE=${4:-off}
if [[ ${CAR_LIDAR_CLEAN:-0} != 1 ]]; then
  exec env -i HOME="$HOME" USER="$(id -un)" LOGNAME="$(id -un)" \
    PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    TERM="${TERM:-xterm}" LANG="${LANG:-C.UTF-8}" \
    ROS_DOMAIN_ID=2 ROS_LOCALHOST_ONLY=0 \
    CAR_LIDAR_CLEAN=1 PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 bash --noprofile --norc "$CAR_ROOT/car_lidar_trial/run.sh" "$@"
fi
cd "$CAR_ROOT"
case "$CAR_ACTION" in
  help|--help)
    echo 'bash car_lidar_trial/run.sh {build|check|dry-run|drive|record|keyboard|status|list} [cap=3] [solo=it0650] [gate=off]'
    echo 'solo: it0650/it0850; gate: off/c0/b/r. Start with it0650 and gate off.'
    exit 0 ;;
  list)
    find "$HOME" -maxdepth 1 -type d -name 'drive_car_lidar_*' ! -name '*_settings' | sort -r
    exit 0 ;;
  build|check|dry-run|drive|record|keyboard|status) ;;
  *) echo 'Unknown action' >&2; exit 2 ;;
esac
if [[ ! -f /opt/ros/foxy/setup.bash ]]; then echo 'Run on the Jetson with ROS2 Foxy.' >&2; exit 1; fi
set +u
source /opt/ros/foxy/setup.bash
set -u
CAR_PY=/usr/bin/python3
export PYTHONPATH="$CAR_ROOT/car_lidar_trial/tools${PYTHONPATH:+:$PYTHONPATH}"
"$CAR_PY" -c 'import sys,numpy,scipy,yaml,rclpy;assert sys.version_info[:2]==(3,8), "Use Jetson system Python3.8"'
CAR_CAP=$("$CAR_PY" -c 'import sys;from model_profile import Profile,checked_cap;Profile(sys.argv[2],sys.argv[3]).verify();print(checked_cap(sys.argv[1]))' "$CAR_CAP" "$CAR_SOLO" "$CAR_GATE")
if [[ "$CAR_ACTION" == build ]]; then
  "$CAR_PY" car_lidar_trial/tools/build_workspace.py build --symlink-install --packages-up-to car_lidar_field \
    --cmake-args -DPYTHON_EXECUTABLE=/usr/bin/python3
  "$CAR_PY" -c 'from model_profile import runtime_digest;print(runtime_digest())' > install/car_lidar_source_digest.txt
  exit 0
fi
if [[ ! -f install/setup.bash ]]; then echo 'Run bash car_lidar_trial/run.sh build first.' >&2; exit 1; fi
set +u
source install/setup.bash
set -u
"$CAR_PY" car_lidar_trial/tools/field.py
case "$CAR_ACTION" in
  check)
    "$CAR_PY" car_lidar_trial/tools/field.py --no-running
    exec "$CAR_PY" car_lidar_trial/tools/preflight.py --cap "$CAR_CAP" --solo "$CAR_SOLO" --gate "$CAR_GATE" ;;
  dry-run|drive)
    "$CAR_PY" car_lidar_trial/tools/field.py --no-running
    if [[ ! -c /dev/sensors/vesc ]]; then echo 'VESC device missing: /dev/sensors/vesc' >&2; exit 1; fi
    CAR_LIVE=false
    if [[ "$CAR_ACTION" == drive ]]; then
      "$CAR_PY" car_lidar_trial/tools/preflight.py --cap "$CAR_CAP" --solo "$CAR_SOLO" --gate "$CAR_GATE" --receipt-only
      CAR_LIVE=true
    fi
    exec ros2 launch car_lidar_field trial_launch.py "project_root:=$CAR_ROOT" \
      "speed_cap:=$CAR_CAP" "solo:=$CAR_SOLO" "gate:=$CAR_GATE" "live:=$CAR_LIVE" ;;
  keyboard) exec ros2 run car_lidar_field trial_keyboard ;;
  status) exec "$CAR_PY" car_lidar_trial/tools/status.py ;;
  record)
    CAR_BAG="$HOME/drive_car_lidar_${CAR_SOLO}_gate${CAR_GATE}_limit${CAR_CAP%.0}_$(date +%Y%m%d_%H%M%S)"
    "$CAR_PY" car_lidar_trial/tools/status.py --cap "$CAR_CAP" --solo "$CAR_SOLO" --gate "$CAR_GATE" --output "${CAR_BAG}_settings"
    echo "Recording: $CAR_BAG"
    exec ros2 bag record -o "$CAR_BAG" /scan /sensors/core /ackermann_cmd /drive \
      /commands/motor/speed /commands/servo/position /sensors/servo_position_command \
      /odom /tf /tf_static /car_lidar/candidate /car_lidar/prediction /car_lidar/status \
      /car_lidar/armed /car_lidar/keyboard /parameter_events /rosout /diagnostics ;;
esac
