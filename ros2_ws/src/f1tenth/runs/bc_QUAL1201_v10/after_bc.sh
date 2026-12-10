#!/bin/bash
# continue v10 after the running BC (its python processes gone): PPO only (run.sh with SKIP_TEACHER=1 SKIP_BC=1)
cd /c/Users/Yun/Desktop/ros2_ws/src/f1tenth
R=runs/bc_QUAL1201_v10
while powershell -NoProfile -Command "if (Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { \$_.CommandLine -like '*racing/bc.py*' -and \$_.CommandLine -like '*bc_QUAL1201_v10*' }) { exit 0 } else { exit 1 }"; do sleep 60; done
echo "bc process gone $(date +%H:%M)"
grep -q "^saved $R" $R/bc.log || { echo "bc failed (no 'saved' line in bc.log)"; exit 1; }
SKIP_TEACHER=1 SKIP_BC=1 bash $R/run.sh
