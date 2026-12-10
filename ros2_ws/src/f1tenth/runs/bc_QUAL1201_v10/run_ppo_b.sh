#!/bin/bash
# v10b PPO: same as run.sh PPO but turn_margin 0.05 -> 0.15 (turn_ratio_check.txt: BC is over ratio 1.05 on 1.9% of steps,
# over 1.15 on 0.0%), eval score counts only over_turn / over_alat increase vs BC.
cd /c/Users/Yun/Desktop/ros2_ws/src/f1tenth
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
R=runs/bc_QUAL1201_v10
LINE=installation/maps/QUAL1201/QUAL1201_raceline_v10.csv
POOL='QUAL1201:0.4,QUAL1201S*:0.4,QUAL1201L*:0.2'
echo "ppo b start $(date +%H:%M)" >> $R/run.out
.venv/Scripts/python.exe -m racing.residual_ppo --bc $R --raceline $LINE --map_pool "$POOL" --steer_table v10 --crash_penalty 50 \
  --total_steps 12000000 --priv --rand v4 --scale 0.15 0.15 --init_std 0.2 --turn_penalty 10 --alat_penalty 3 \
  --turn_margin 0.15 --alat_margin 0.10 --critic_warmup 50 --lr_warmup 1e-4 --lr 3e-4 --envs 20 --eval_envs 4 \
  --eval_episodes 96 --eval_every 50 --stop_rule --out $R/residual_priv_b > $R/ppo_priv_b.log 2>&1
echo "ppo b done $(date +%H:%M)" >> $R/run.out
