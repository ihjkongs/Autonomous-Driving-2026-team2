#!/usr/bin/env bash
# Record a mapping bag (start BEFORE driving, Ctrl+C after stopping).  hj_record_map.sh <tag e.g. manual1|model5>
TAG=${1:-map}
source /opt/ros/foxy/setup.bash
exec ros2 bag record -o $HOME/map_${TAG}_$(date +%Y%m%d_%H%M%S) /scan /odom /sensors/core /drive /ackermann_cmd /teleop /commands/motor/speed /commands/servo/position /sensors/servo_position_command /tf /tf_static
