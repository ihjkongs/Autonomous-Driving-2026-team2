#!/bin/bash
# v7 (12/09): line QUAL1201_raceline_alat9b.csv (a_lat 9, wall margin 0.30, a_acc 5, profile with the OCP's combined
# constraints, 14.09 s); sim with the grip limit (real_grip 9.5 +-7%); MPC teacher wall_margin 0.30, grip-aware
# steering cap, queued steering/speed commands in the delay prediction. Teacher check first, then BC, then residual PPO.
cd /c/Users/Yun/Desktop/ros2_ws/src/f1tenth
export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
LINE=installation/maps/QUAL1201/QUAL1201_raceline_alat9b.csv
S=$(cygpath -m /c/Users/Yun/AppData/Local/Temp/claude/s/904943276098/scratchpad)
.venv/Scripts/python.exe $S/mpc_try.py $LINE v4 96 wall_margin=0.30 2>&1 | grep "^mpc" | tee runs/bc_QUAL1201_v7/teacher_check.txt
n=$(sed -n 's/.* crash \([0-9]*\)\/96.*/\1/p' runs/bc_QUAL1201_v7/teacher_check.txt)
echo "teacher ends: $n/96"
if [ -z "$n" ] || [ "$n" -gt 5 ]; then echo "teacher not good enough, stop"; exit 1; fi
.venv/Scripts/python.exe racing/bc.py --rand v4 --expert mpc --expert_kw '{"wall_margin": 0.30}' --raceline $LINE --out runs/bc_QUAL1201_v7 > runs/bc_QUAL1201_v7/bc.log 2>&1 || { echo "bc failed"; exit 1; }
echo "bc done"
.venv/Scripts/python.exe -m racing.residual_ppo --bc runs/bc_QUAL1201_v7 --raceline $LINE --total_steps 12000000 --priv --rand v4 --out runs/bc_QUAL1201_v7/residual_priv > runs/bc_QUAL1201_v7/ppo_priv.log 2>&1 || { echo "ppo failed"; exit 1; }
echo "ppo done"
