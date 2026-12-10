#!/bin/bash
# car_sim_test (real localizer CarDriver) for v10 BC and v10b it2343, sim steer table v10, v10 line
cd /c/Users/Yun/Desktop/ros2_ws/src/f1tenth
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
R=runs/bc_QUAL1201_v10; LINE=installation/maps/QUAL1201/QUAL1201_raceline_v10.csv; O=$R/car_sim.txt
: > $O
for P in $R/policy.npz $R/residual_priv_b/ckpt/it2343/policy.npz; do
  echo "== $P normal" >> $O
  .venv/Scripts/python.exe -m racing.car_sim_test --eps 24 --policy $P --raceline $LINE --steer_table v10 2>/dev/null | tail -1 >> $O
  echo "== $P mirror" >> $O
  .venv/Scripts/python.exe -m racing.car_sim_test --eps 24 --mirror --policy $P --raceline $LINE --steer_table v10 2>/dev/null | tail -1 >> $O
  for M in QUAL1201 QUAL1201W1207c; do
    .venv/Scripts/python.exe runs/wall_deform/car_sim_map.py $M $P 48 $LINE v10 2>/dev/null | grep -v -e warn -e Warning >> $O
  done
done
echo "car_sim done $(date +%H:%M)" >> $R/run.out
