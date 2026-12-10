#!/bin/bash
# stage 1: checkpoints of v6 (MPC teacher, steering-100% line), v4 preset, 96 episodes;
# v4 1300 (on its own _acc5 line) as reference. Sim limits: accel 5, brake 6, max 8 m/s.
cd /c/Users/Yun/Desktop/ros2_ws/src/f1tenth
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
PY=.venv/Scripts/python.exe
OUT=runs/eval_v6; mkdir -p $OUT
D=runs/bc_QUAL1201_v6/residual_priv
P="$D/policy.npz"
for it in 0700 0900 1000 1100 1125 1200 1225 1300 1400 1425 1450 1464; do
  [ -f $D/ckpt/it$it/policy.npz ] && P="$P $D/ckpt/it$it/policy.npz"
done
$PY -m racing.evaluate $P --rand v4 --seed0 40000 --workers 24 --no_expert 2>/dev/null | grep "policy.npz" > $OUT/stage1_v6.txt
$PY -m racing.evaluate runs/bc_QUAL1201_v4/residual/policy.npz --raceline installation/maps/QUAL1201/QUAL1201_raceline_acc5.csv --rand v4 --seed0 40000 --workers 24 --no_expert 2>/dev/null | grep "policy.npz" > $OUT/stage1_v4ref.txt
cat $OUT/stage1_v6.txt $OUT/stage1_v4ref.txt | $PY -c "
import sys, json
for l in sys.stdin:
    p, j = l.split(' ', 1); D = json.loads(j.replace('NaN', 'null')); d = D['rand']
    print(p.replace('runs/', '')[:44].ljust(44), 'crash', d['crash'], 'lap2', d['lap2_mean'], 'norand', D['no_rand']['lap2_mean'], 'wrong', d['crash_wrong_start'], 'over', d['over_turn'])"
