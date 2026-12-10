#!/bin/bash
# continue v10 after the running teacher check (its python processes gone), then BC and PPO (run.sh with SKIP_TEACHER=1)
cd /c/Users/Yun/Desktop/ros2_ws/src/f1tenth
while powershell -NoProfile -Command "if (Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { \$_.CommandLine -like '*teacher_check*' }) { exit 0 } else { exit 1 }"; do sleep 30; done
echo "teacher check done $(date +%H:%M)"; cat runs/bc_QUAL1201_v10/teacher_check.txt
SKIP_TEACHER=1 bash runs/bc_QUAL1201_v10/run.sh
