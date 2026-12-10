#!/bin/bash
# start v10 once v9 has finished (run.out says done/failed) or its log has been idle 30 min (v9 stopped by hand)
cd /c/Users/Yun/Desktop/ros2_ws/src/f1tenth
V9=runs/bc_QUAL1201_v9
while ! grep -qE "ppo done|failed" $V9/run.out 2>/dev/null; do
  L=$(ls -t $V9/ppo_priv.log $V9/bc.log 2>/dev/null | head -1)
  [ -n "$L" ] && [ $(( $(date +%s) - $(stat -c %Y $L) )) -gt 1800 ] && { echo "v9 log idle 30 min, starting v10"; break; }
  sleep 60
done
echo "v9: $(tail -1 $V9/run.out) | v10 start $(date +%H:%M)"
bash runs/bc_QUAL1201_v10/run.sh
