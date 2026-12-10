#!/bin/bash
# v8 (12/09): v7 setup (line alat9b, grip sim, queue-aware MPC teacher) plus
#  - observation 119: line points to 8 m, planned speed / curvature at 4, 5, 6, 8 m, the 4 actions before the previous
#    one, wheel speeds t-1..t-4, pose yaw rate t..t-4 (racing/obs.py)
#  - residual PPO: alat_penalty 10 (true |v r| over the episode's grip limit), critic gets the grip scale,
#    eval on 96 episodes every 50 iterations, score also x (1 - 10 x over-grip fraction)
# then 96-episode evaluation of the checkpoints (ckpt_eval.py)
cd /c/Users/Yun/Desktop/ros2_ws/src/f1tenth
export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
LINE=installation/maps/QUAL1201/QUAL1201_raceline_alat9b.csv
R=runs/bc_QUAL1201_v8
.venv/Scripts/python.exe racing/bc.py --rand v4 --expert mpc --expert_kw '{"wall_margin": 0.30}' --raceline $LINE --out $R > $R/bc.log 2>&1 || { echo "bc failed"; exit 1; }
echo "bc done $(date +%H:%M)"
.venv/Scripts/python.exe -m racing.residual_ppo --bc $R --raceline $LINE --total_steps 12000000 --priv --rand v4 --alat_penalty 10 \
  --eval_episodes 96 --eval_every 50 --out $R/residual_priv > $R/ppo_priv.log 2>&1 || { echo "ppo failed"; exit 1; }
echo "ppo done $(date +%H:%M)"
.venv/Scripts/python.exe $R/ckpt_eval.py 2>&1 | grep -v "Warn\|logger\|WARN" > $R/ckpt_eval_96.txt || { echo "eval failed"; exit 1; }
echo "eval done $(date +%H:%M)"
