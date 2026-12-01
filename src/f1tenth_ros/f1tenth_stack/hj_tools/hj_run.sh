#!/usr/bin/env bash
# One command to run an hj policy on the car (bringup + hj agent + rosbag when driving).
#   hj_run.sh <model: 79|85b1|77|75> <dry|drive> [speed_limit m/s, default 1.0]
# Optional env: HJ_SPEED_SOURCE=odom|vesc_core (default vesc_core, as used on 11/25)
#               HJ_ODOM_STALE=<seconds>  relax the stale-speed stop (see WARNING below; default: not set)
# Nothing here changes vesc.yaml, the acceleration/deceleration limits or the guard.
set -e
MODEL=$1; MODE=$2; LIMIT=${3:-1.0}
REPO=${HJ_REPO:-$HOME/Autonomous-Driving-2026-team2}
POL=$REPO/src/f1tenth_ros/f1tenth_stack/models/driving_policy_${MODEL}.ts
PYV=${HJ_PYTHON:-$HOME/venv/torch210/bin/python}
[ -f "$POL" ] || { echo "policy file not found: $POL"; exit 1; }
case "$MODE" in dry) DRY=true; REC=false;; drive) DRY=false; REC=true;; *) echo "mode must be dry or drive"; exit 1;; esac
python3 - "$LIMIT" <<'PY' || { echo "speed_limit must be a number in (0, 6]"; exit 1; }
import sys
v = float(sys.argv[1]); sys.exit(0 if 0 < v <= 6 else 1)
PY
ARGS="policy_file:=$POL dry_run:=$DRY speed_limit:=$LIMIT agent_python:=$PYV speed_source:=${HJ_SPEED_SOURCE:-vesc_core} record:=$REC bag_tag:=hj${MODEL}_${MODE}_lim${LIMIT}"
if [ -n "$HJ_ODOM_STALE" ]; then
  echo "WARNING: stale-speed stop relaxed to ${HJ_ODOM_STALE}s (default 0.1/0.25 s). The policy may act on a speed reading this old."
  echo "         Use only if 'Scan rejected: ... odom' stops make driving impossible, and keep speed_limit low."
  ARGS="$ARGS odom_timeout:=$HJ_ODOM_STALE odom_max_skew:=$HJ_ODOM_STALE"
fi
echo "ros2 launch f1tenth_stack hj_race_launch.py $ARGS"
[ -n "$HJ_ECHO" ] && exit 0
set +e; source /opt/ros/foxy/setup.bash; source $REPO/install/setup.bash; set -e
exec ros2 launch f1tenth_stack hj_race_launch.py $ARGS
