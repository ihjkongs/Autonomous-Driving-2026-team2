#!/bin/bash
# v9 (12/10): v8 (obs 119, line alat9b, queue-aware MPC teacher) plus
#  - deformed walls per episode (tools/mapping/deform_walls.py --pool): 40 % QUAL1201, 40 % QUAL1201S* (12 dents +-10 cm),
#    20 % QUAL1201L* (12 dents +-20 cm + 1-2 panels ending 0.15 m short of to 0.30 m past the line, free width >= 0.65 m;
#    6 of 16 cover the line); the MPC teacher gets each episode's walls as the free interval at every line point
#    (racing/mpc_expert.py wall_bounds: beside the line where a wall covers it)
#  - BC: 7 DAgger rounds (v8: 4), 24 workers, data set saved
#  - residual PPO: scale 0.15, init_std 0.2, turn penalty 10 from ratio 1.05, lateral-accel penalty 3 from ratio 1.10,
#    critic warm-up 50 iterations, lr 1e-4, 20 + 4 workers, fixed 96-episode eval paired with BC, stop rule
# design: docs/xcheck/2026-12-10_ppo-fix-design, runs/worker_test/README.md, runs/wall_deform/README.md
cd /c/Users/Yun/Desktop/ros2_ws/src/f1tenth
export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
LINE=installation/maps/QUAL1201/QUAL1201_raceline_alat9b.csv
POOL='QUAL1201:0.4,QUAL1201S*:0.4,QUAL1201L*:0.2'
R=runs/bc_QUAL1201_v9
.venv/Scripts/python.exe racing/bc.py --rand v4 --expert mpc --expert_kw '{"wall_margin": 0.30}' --raceline $LINE --map_pool "$POOL" \
  --envs 24 --dagger_rounds 7 --save_data --eval_episodes 96 --out $R > $R/bc.log 2>&1 || { echo "bc failed"; exit 1; }
echo "bc done $(date +%H:%M)"
.venv/Scripts/python.exe -m racing.residual_ppo --bc $R --raceline $LINE --map_pool "$POOL" --total_steps 12000000 --priv --rand v4 \
  --scale 0.15 0.15 --init_std 0.2 --turn_penalty 10 --alat_penalty 3 --turn_margin 0.05 --alat_margin 0.10 \
  --critic_warmup 50 --lr 1e-4 --envs 20 --eval_envs 4 --eval_episodes 96 --eval_every 50 --stop_rule \
  --out $R/residual_priv > $R/ppo_priv.log 2>&1 || { echo "ppo failed"; exit 1; }
echo "ppo done $(date +%H:%M)"
