#!/bin/bash
# stage 1: checkpoints 500..1464 of v4, v4 preset, 96 episodes; v3 (on its own acc35 line) as reference
cd /c/Users/Yun/Desktop/ros2_ws/src/f1tenth
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
PY=.venv/Scripts/python.exe
OUT=runs/eval_v4; mkdir -p $OUT
D=runs/bc_QUAL1201_v4/residual_priv
P="$D/policy.npz"
for it in 0500 0600 0700 0800 0900 1000 1100 1200 1300 1400 1464; do
  [ -f $D/ckpt/it$it/policy.npz ] && P="$P $D/ckpt/it$it/policy.npz"
done
$PY -m racing.evaluate $P --rand v4 --seed0 40000 --workers 24 --no_expert 2>/dev/null | grep "policy.npz" > $OUT/stage1_v4.txt
$PY -m racing.evaluate runs/bc_QUAL1201_v3/residual/policy.npz --raceline installation/maps/QUAL1201/QUAL1201_raceline_acc35.csv --rand v4 --seed0 40000 --workers 24 --no_expert 2>/dev/null | grep "policy.npz" > $OUT/stage1_v3ref.txt
cat $OUT/stage1_v4.txt $OUT/stage1_v3ref.txt | $PY -c "
import sys, json
for l in sys.stdin:
    p, j = l.split(' ', 1); D = json.loads(j.replace('NaN', 'null')); d = D['rand']
    print(p.replace('runs/', '')[:44].ljust(44), 'crash', d['crash'], 'lap2', d['lap2_mean'], 'norand', D['no_rand']['lap2_mean'], 'wrong', d['crash_wrong_start'], 'over', d['over_turn'])"
