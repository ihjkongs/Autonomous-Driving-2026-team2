#!/bin/bash
# Same model, same 8/4/7, old detection box against new box (read only, no simulation). Run drive_check.sh BAG NAME first: it makes $S/NAME.npz.
# usage: box_compare.sh OLDBAG OLDNAME NEWBAG NEWNAME > NAME_box_compare.txt      BAG = folder under ~/projects, NAME = track name in $S
set -u
H=$(cd "$(dirname "$0")" && pwd); PY=${PY:-/home/jiwon/venv/torch210/bin/python3}; export S=${S:-/tmp/claude-1000/s/723778740543/scratchpad} PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2
OB=$1 ON=$2 NB=$3 NN=$4
echo "## laps (s = 20 gate)";            $PY $H/lap_times.py $ON=$OB:$S/$ON.npz $NN=$NB:$S/$NN.npz
echo "## first bend, stretch times";     $PY $H/bend_entry.py $ON=$S/$ON.npz $NN=$S/$NN.npz
echo "## walls, new minus old";          for side in R L; do SIDE=$side S0=0 S1=14 FW=70 $PY $H/wall_place.py $ON=$OB:$S/$ON.npz $NN=$NB:$S/$NN.npz; done
echo "## wheel response";                $PY $H/tau_by_drive.py $OB $NB
echo "## own body in the scan";          $PY $H/self_returns.py $ON=$OB $NN=$NB | grep -iE "fixed|moving"
for x in "$ON $OB" "$NN $NB"; do set -- $x; echo "## turning response $1"; GW=1.05 $PY $H/dtheta_fit.py $1=$S/$1.npz:$2; done
echo "BOX_COMPARE_DONE"
