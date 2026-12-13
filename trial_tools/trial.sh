#!/usr/bin/env bash
set -euo pipefail
TRIAL_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
ACTION=${1:-help}
CAP=${2:-3}

# This process never imports .bashrc or the old workspace's environment.
if [[ ${EXTERNAL_TRIAL_CLEAN:-0} != 1 ]]; then
  exec env -i HOME="$HOME" USER="$(id -un)" LOGNAME="$(id -un)" \
    PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    TERM="${TERM:-xterm}" LANG="${LANG:-C.UTF-8}" \
    ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-0}" ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-0}" \
    EXTERNAL_TRIAL_CLEAN=1 PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 bash --noprofile --norc "$TRIAL_ROOT/trial_tools/trial.sh" "$@"
fi
cd "$TRIAL_ROOT"
case "$ACTION" in
  help)
    printf '%s\n' 'Usage: bash trial_tools/trial.sh {setup|build|check|dry-run|drive|record|keyboard|status|list} [speed_cap=3]' \
      'All commands use this worktree only. check has no motor commands. dry-run never publishes /drive.'
    exit 0 ;;
  list)
    find "$HOME" -maxdepth 1 -type d -name 'drive_external_v10b_limit*' ! -name '*_settings' | sort -r
    exit 0 ;;
  setup|build|check|dry-run|drive|record|keyboard|status) ;;
  *) echo "Unknown action: $ACTION" >&2; exit 2 ;;
esac
if [[ ! -f /opt/ros/foxy/setup.bash ]]; then
  echo 'ROS2 Foxy is required here. Run these field commands on the Jetson.' >&2; exit 1
fi
set +u
source /opt/ros/foxy/setup.bash
set -u
if [[ "$ACTION" == setup ]]; then
  python3 -c 'import sys; assert sys.version_info[:2] == (3,8), "ROS2 Foxy requires Python3.8"'
  python3 -c 'import numpy, scipy, cv2, yaml, rclpy' || {
    echo 'Install system dependencies: sudo apt-get install python3-venv python3-numpy python3-scipy python3-opencv python3-yaml' >&2
    exit 1
  }
  if [[ ! -f .venv/bin/activate ]]; then
    python3 -m venv --system-site-packages .venv
  fi
fi
if [[ ! -f .venv/bin/activate ]]; then
  echo 'Run bash trial_tools/trial.sh setup first.' >&2; exit 1
fi
set +u
source .venv/bin/activate
set -u
PYTHON_BIN="$TRIAL_ROOT/.venv/bin/python"
"$PYTHON_BIN" -c 'import sys,numpy,scipy,cv2,yaml,rclpy; assert sys.version_info[:2] == (3,8)'
if [[ "$ACTION" == setup ]]; then
  echo "Independent environment prepared: $VIRTUAL_ENV"; exit 0
fi
if [[ "$ACTION" == build ]]; then
  if "$PYTHON_BIN" -c 'import sys;sys.path.insert(0,"trial_tools");from trial_profile import localization_backend;sys.exit(localization_backend()!="native_wallmap")'; then
    "$PYTHON_BIN" trial_tools/native_wallmap.py --build
  fi
  cd "$TRIAL_ROOT/ros2_ws"
  "$PYTHON_BIN" "$TRIAL_ROOT/trial_tools/build_workspace.py" build --symlink-install --packages-up-to external_racing_trial
  cd "$TRIAL_ROOT"
  "$PYTHON_BIN" -c 'import sys;sys.path.insert(0,"trial_tools");from trial_profile import runtime_digest;print(runtime_digest())' > ros2_ws/install/trial_source_digest.txt
  exit 0
fi
if [[ ! -f ros2_ws/install/setup.bash ]]; then
  echo 'Run bash trial_tools/trial.sh build first.' >&2; exit 1
fi
set +u
source ros2_ws/install/setup.bash
set -u
"$PYTHON_BIN" trial_tools/check_environment.py
CAP=$("$PYTHON_BIN" -c 'import sys;sys.path.insert(0,"trial_tools");from trial_profile import checked_cap;print(checked_cap(sys.argv[1]))' "$CAP")
RECEIPT="$TRIAL_ROOT/reports/local/preflight_limit${CAP%.0}.json"
case "$ACTION" in
  check)
    exec "$PYTHON_BIN" trial_tools/preflight.py --cap "$CAP" --output "$RECEIPT" ;;
  dry-run|drive)
    "$PYTHON_BIN" trial_tools/check_environment.py --no-running
    "$PYTHON_BIN" -c 'import sys;sys.path.insert(0,"trial_tools");from trial_profile import verify_bundle;from pathlib import Path;p=verify_bundle();assert Path(p["vehicle"]["port"]).exists(), "VESC USB device missing: "+p["vehicle"]["port"]'
    LIVE=false
    if [[ "$ACTION" == drive ]]; then
      "$PYTHON_BIN" trial_tools/preflight.py --cap "$CAP" --output "$RECEIPT" --receipt-only
      LIVE=true
    fi
    exec ros2 launch external_racing_trial trial_launch.py project_root:="$TRIAL_ROOT" \
      vesc_config:="$TRIAL_ROOT/trial_configs/vesc.yaml" sensors_config:="$TRIAL_ROOT/trial_configs/sensors.yaml" \
      speed_cap:="$CAP" live:="$LIVE" ;;
  keyboard) exec ros2 run external_racing_trial trial_keyboard ;;
  status) exec "$PYTHON_BIN" trial_tools/snapshot.py ;;
  record)
    LABEL=${CAP%.0}
    BAG="$HOME/drive_external_v10b_limit${LABEL}_$(date +%Y%m%d_%H%M%S)"
    if [[ -e "$BAG" || -e "${BAG}_settings" ]]; then echo 'Recording name already exists' >&2; exit 1; fi
    mkdir "${BAG}_settings"
    "$PYTHON_BIN" trial_tools/snapshot.py --cap "$CAP" --output "${BAG}_settings/runtime_status.json"
    cp trial_configs/*.yaml "${BAG}_settings/"
    cp provenance/upstream_archive.json "${BAG}_settings/"
    if [[ -f "$RECEIPT" ]]; then cp "$RECEIPT" "${BAG}_settings/preflight.json"; fi
    git rev-parse HEAD > "${BAG}_settings/commit.txt"
    git status --short > "${BAG}_settings/git_status.txt"
    echo "Recording: $BAG"
    exec ros2 bag record -o "$BAG" /scan /sensors/core /ackermann_cmd /drive \
      /commands/motor/speed /commands/servo/position /odom /tf /tf_static \
      /external_trial/candidate /external_trial/prediction /external_trial/pose \
      /external_trial/status /external_trial/armed /external_trial/keyboard /parameter_events /rosout ;;
esac
