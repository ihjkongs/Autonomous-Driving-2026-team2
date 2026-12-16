#!/bin/bash
# A shortcut drive through the usual checks (read only, no simulation), on the shortcut map. usage: sc_check.sh BAG NAME
# Writes NAME_*.txt next to the field notes and the map-matched track to the scratch folder.
set -u
H=$(cd "$(dirname "$0")" && pwd); D=$H/..; T=$H/../../../tools; PY=${PY:-/home/jiwon/venv/torch210/bin/python3}; S=${S:-/tmp/claude-1000/s/723778740543/scratchpad}; B=$1; N=$2
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 LOC_MAP=${LOC_MAP:-FinalIsland_20261216_sc_e}
$PY $H/ls_events.py $B | tee $D/${N}_events.txt
$PY $H/scanfix_field.py $B > $D/${N}_scanfix.txt; tail -3 $D/${N}_scanfix.txt | cut -c1-200
$PY $T/final_bag_check.py ~/projects/$B 2>&1 | grep -v ' log ' > $D/${N}_bagcheck.txt; grep -E '랩|근접 정지 작동|최소|확인' $D/${N}_bagcheck.txt | cut -c1-200
$PY $T/field_contact_check.py ~/projects/$B --no-icp 2>&1 | grep -v '^  log ' > $D/${N}_contacts.txt; head -20 $D/${N}_contacts.txt | cut -c1-220
OUT=$S/$N.npz $PY $H/lap_profile.py $B > $D/${N}_lap_profile.txt 2>&1; head -24 $D/${N}_lap_profile.txt | cut -c1-220
$PY $H/localize.py $B contacts > $D/${N}_contact_places.txt 2>&1; cut -c1-200 $D/${N}_contact_places.txt
$PY $H/lap_times.py $N=$B:$S/$N.npz | tee $D/${N}_lap_times.txt
$PY $H/zone_pass.py $S/$N.npz straight_start=0:4.4 mouth=4.4:6.6 channel=6.6:8.6 exit=8.6:10.8 after=10.8:25 hairpins=25:34 home=34:42.5 | tee $D/${N}_zones.txt
echo "DONE $N"
