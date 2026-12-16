#!/bin/bash
# One recorded drive through the usual checks (read only, no simulation). Writes NAME_*.txt next to the field notes and the
# map-matched track to the scratch folder. usage: drive_check.sh BAG NAME [T0 T1]
#   BAG = folder name under ~/projects, NAME = short label for the output files, T0 T1 = the bag seconds to report the bend passes for
#   (default: the last l-to-s segment). Compare tracks (earlier R17f drives) are added to the bend table when they exist.
set -u
H=$(cd "$(dirname "$0")" && pwd); D=$H/..; T=$H/../../../tools; PY=${PY:-/home/jiwon/venv/torch210/bin/python3}; S=${S:-/tmp/claude-1000/s/723778740543/scratchpad}
export PYTHONDONTWRITEBYTECODE=1; B=$1; N=$2
$PY $H/ls_events.py $B | tee $D/${N}_events.txt
$PY $H/scanfix_field.py $B | tee $D/${N}_scanfix.txt
T0=${3:-$(grep '^LAST' $D/${N}_events.txt | cut -d' ' -f2)}; T1=${4:-$(grep '^LAST' $D/${N}_events.txt | cut -d' ' -f3)}
$PY $T/final_bag_check.py ~/projects/$B 2>&1 | grep -v ' log ' > $D/${N}_bagcheck.txt; grep -E '랩|근접 정지 작동|최소|확인' $D/${N}_bagcheck.txt
$PY $T/field_contact_check.py ~/projects/$B --no-icp 2>&1 | grep -v '^  log ' > $D/${N}_contacts.txt; head -12 $D/${N}_contacts.txt | cut -c1-200
OUT=$S/$N.npz $PY $H/lap_profile.py $B > $D/${N}_lap_profile.txt 2>&1; head -24 $D/${N}_lap_profile.txt | cut -c1-200
X=""; [ -f $S/r17f_n1.npz ] && X="$X R17f_1934=$S/r17f_n1.npz"; [ -f $S/r17f_off.npz ] && X="$X R17f_1732=$S/r17f_off.npz"; [ -f $S/r19s_1956.npz ] && X="$X R19s_1956=$S/r19s_1956.npz"
$PY $H/bend_pass.py ${N}_segment=$S/$N.npz:$T0:$T1 ${N}_all=$S/$N.npz $X > $D/${N}_bend_pass.txt 2>&1; grep -A2 -E '^[A-Za-z0-9_]+: passes' $D/${N}_bend_pass.txt | grep -v '^   in t' | cut -c1-220
$PY $H/approach_speed.py ${N}_segment=$S/$N.npz:$T0:$T1 ${N}_all=$S/$N.npz $X > $D/${N}_approach_speed.txt 2>&1; grep -E 'passes|p50' $D/${N}_approach_speed.txt | cut -c1-200
W=drive_final_R17f_csoff_limit8_a4_d7_cpu_20261216_173228
if [ -f $S/r17f_off.npz ] && [ -d ~/projects/$W ]; then ( for side in R L; do SIDE=$side S0=0 S1=12 FW=70 $PY $H/wall_place.py d1732=$W:$S/r17f_off.npz $N=$B:$S/$N.npz; done ) > $D/${N}_wall_place.txt 2>&1; grep -E 'minus|wall on' $D/${N}_wall_place.txt | cut -c1-200; fi
$PY $H/lap_times.py $N=$B:$S/$N.npz | tee $D/${N}_lap_times.txt      # laps at the s = 20 gate; the s = 0 lines are unreliable (pose is loose along the straight)
$PY $H/zone_pass.py $S/$N.npz straight=2:5 bend=8.5:12 c15=13:17.5 S=19:28 hairpins=31:41 hairpin_exit=41:45 | tee $D/${N}_zones.txt | grep -E "^[a-zA-Z]|passes"      # clearance of every pass by place (full list in the file)
echo "DONE $N segment $T0 $T1"
