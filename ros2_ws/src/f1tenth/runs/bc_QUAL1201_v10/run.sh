#!/bin/bash
# v10 (12/10): v9 with the re-estimated steering table (runs/lap_floor/README.md, configs/task/steer_v10.yaml):
#  real effective full lock halfway between the 12/07 table and the median of 7 real drives (+3 % @1.3 ... +7-9 % @2-3 m/s),
#  sim steering limits recomputed for it (also fixes the 0.35 vs 0.33 wheelbase, ~6 % less turning in v9);
#  line QUAL1201_raceline_v10 (OCP with that table, margin 0.30, a_lat 9: plan 13.00 s vs 14.09 s).
#  Everything else as v9 (pool, teacher walls, 7 DAgger rounds, residual PPO settings, stop rule) except the PPO crash penalty
#  50 (v9: 10; a crash should cost about one episode of progress, not a third of it; v9 PPO crashed more every 50 iterations after the critic warm-up: 12 -> 24/96 by it 350).
#  and learning rate 3e-4 after the critic warm-up (1e-4 during it; v9 1e-4 throughout moved the policy 2-3x slower per update).
# step 0: teacher check on the pool (20 workers); stop if the teacher crashes more than 6/96 (v9 teacher: 3/96).
cd /c/Users/Yun/Desktop/ros2_ws/src/f1tenth
export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
LINE=installation/maps/QUAL1201/QUAL1201_raceline_v10.csv
POOL='QUAL1201:0.4,QUAL1201S*:0.4,QUAL1201L*:0.2'
R=runs/bc_QUAL1201_v10
if [ -z "$SKIP_TEACHER" ]; then  # SKIP_TEACHER=1: use the existing teacher_check.txt
  echo "teacher check $(date +%H:%M)"
  .venv/Scripts/python.exe -u $R/teacher_check.py 2>&1 | grep --line-buffered -v "Warn\|logger\|WARN" > $R/teacher_check.txt
fi
n=$(sed -n 's/^pool: crash \([0-9]*\)\/96.*/\1/p' $R/teacher_check.txt)
[ -n "$n" ] && [ "$n" -le 6 ] || { echo "teacher check failed (pool crash '${n}')"; exit 1; }
if [ -z "$SKIP_BC" ]; then  # SKIP_BC=1: BC already in $R (bc.log ends with "saved")
echo "bc start $(date +%H:%M)"
.venv/Scripts/python.exe racing/bc.py --rand v4 --expert mpc --expert_kw '{"wall_margin": 0.30}' --raceline $LINE --map_pool "$POOL" \
  --steer_table v10 --envs 24 --dagger_rounds 7 --save_data --eval_episodes 96 --out $R > $R/bc.log 2>&1 || { echo "bc failed"; exit 1; }
echo "bc done $(date +%H:%M)"
fi
.venv/Scripts/python.exe -m racing.residual_ppo --bc $R --raceline $LINE --map_pool "$POOL" --steer_table v10 --crash_penalty 50 --total_steps 12000000 --priv --rand v4 \
  --scale 0.15 0.15 --init_std 0.2 --turn_penalty 10 --alat_penalty 3 --turn_margin 0.05 --alat_margin 0.10 \
  --critic_warmup 50 --lr_warmup 1e-4 --lr 3e-4 --envs 20 --eval_envs 4 --eval_episodes 96 --eval_every 50 --stop_rule \
  --out $R/residual_priv > $R/ppo_priv.log 2>&1 || { echo "ppo failed"; exit 1; }
echo "ppo done $(date +%H:%M)"
