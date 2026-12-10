#!/bin/bash
# stage 2: v4 candidates vs v3 (on its own acc35 line), all in the accel-5 sim
cd /c/Users/Yun/Desktop/ros2_ws/src/f1tenth
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
PY=.venv/Scripts/python.exe
S=/c/Users/Yun/AppData/Local/Temp/claude/s/904943276098/scratchpad
OUT=runs/eval_v4
OLD=installation/maps/QUAL1201/QUAL1201_raceline_acc35.csv
D=runs/bc_QUAL1201_v4/residual_priv/ckpt
P4="$D/it1300/policy.npz $D/it1400/policy.npz $D/it1464/policy.npz"
P3=runs/bc_QUAL1201_v3/residual/policy.npz
ev() { tag=$1; shift; $PY -m racing.evaluate $P4 "$@" --workers 24 --no_expert 2>/dev/null | grep "policy.npz" > $OUT/s2_$tag.txt
       $PY -m racing.evaluate $P3 --raceline $OLD "$@" --workers 24 --no_expert 2>/dev/null | grep "policy.npz" >> $OUT/s2_$tag.txt; }
ev v4_192 --rand v4 --episodes 192 --seed0 30000
ev default_192 --episodes 192 --seed0 30000
ev loc0_96 --episodes 96 --loc_level 0
$PY $S/delay0c.py $P4 "$P3@$OLD" 2>/dev/null > $OUT/s2_delay0.txt
for p in $P4 $P3; do
  n=$(echo $p | sed 's#runs/##; s#/policy.npz##; s#/#_#g'); RL=""; [ $p = $P3 ] && RL="--raceline $OLD"
  $PY -m racing.car_sim_test --policy $p $RL --mirror --eps 72 --workers 24 2>/dev/null > $OUT/s2_mirror_$n.txt
  $PY -m racing.car_sim_test --policy $p $RL --eps 24 --workers 24 2>/dev/null > $OUT/s2_normal_$n.txt
done
for f in $OUT/s2_v4_192.txt $OUT/s2_default_192.txt $OUT/s2_loc0_96.txt; do
  echo "== $f"
  $PY -c "
import sys, json
for l in open(sys.argv[1]):
    p, j = l.split(' ', 1); D = json.loads(j.replace('NaN', 'null')); d = D['rand']
    print(p.replace('runs/', '')[:44].ljust(44), 'crash', d['crash'], 'lap2', d['lap2_mean'], 'norand', D['no_rand']['lap2_mean'], 'delay', d['crash_by_delay'], 'wrong', d['crash_wrong_start'], 'over', d['over_turn'], 'wall', d['wall_min'])" $f
done
echo "== delay0"; cat $OUT/s2_delay0.txt
for f in $OUT/s2_mirror_* $OUT/s2_normal_*; do echo "$(basename $f): $(tail -1 $f)"; done
