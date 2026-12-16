#!/usr/bin/env bash
# W025: which W024-line model is the fastest at the node limits the car has NOW (speed limit 8; the launcher takes any ramp)?  Evaluation only: no training, no deploy change.
# Tool = overlay mzK_w024.py (commit 9738380, unchanged); only W24_CAP / W24_RAMP differ per condition.  The car's motor only (W24_ACT=car, 30 A, 3.3 m/s2).  Lab WSL only.
# Conditions  A = speed limit 8, ramp 12/9 (launcher: --speed 8 --accel 12 --decel 9)     B = speed limit 8, ramp 4/7 (launcher default)
# Drivers: W024 students S3-S8, W024L students A2-A8 / B2-B8, W024 SAC exports, references R21 and R19s.  Rule (fixed before any result): orders/W025_cap8_eval.md.
# Needs exported: RUN PY SRC MZK_MAP MZK_W OUTF WK, env_pkg.sh sourced.  Waits for W024_END and W024L_END.  Judge seeds 3099xx are not used.
set -u
RUN=${RUN:?RUN required}; PY=${PY:?PY required}; SRC=${SRC:?SRC required}; OUTF=${OUTF:?OUTF required}; WK=${WK:-4}; BUDGET=${BUDGET:-3600}; WAIT=${WAIT:-10800}
D=$RUN/out/w025; LOG=$RUN/logs/w025.log; mkdir -p "$D" "$RUN/logs" "$OUTF/models"; cd "$SRC" || exit 2
P4=${P4:-$HOME/projects/final_k9map_runs/W024}; PL=${PL:-$HOME/projects/final_k9map_runs/W024L}; LR=${LR:-$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports}
IN=$RUN/src/final_k9map; R21_TS=$IN/deploy/models/final_out_R21_Oc5_S_r5.ts; R19_TS=$IN/deploy/models/final_out_R19s_S_r4.ts
export W24_ACT=car; CAP=8; RAMP=12,9; T0=$(date +%s)
note() { echo "$(date '+%F %T') $*" | tee -a "$OUTF/w025_progress.txt" "$LOG"; }
keep() { cp "$D"/*.txt "$OUTF/" 2>> "$LOG"; for f in "$D"/res_*.json; do [ -s "$f" ] && gzip -c "$f" > "$OUTF/$(basename "$f").gz"; done 2>> "$LOG"; }
fin() { keep; note "W025_END $*"; exit 0; }
left() { echo $(( BUDGET - $(date +%s) + T0 )); }
errs() { grep -o "errors [0-9]*" "$1" | awk '{print $2}' | tail -1; }
M() { W24_CAP=$CAP W24_RAMP=$RAMP "$PY" mzK_w024.py "$@"; }
choice() { awk '$1=="SCHOICE"{print $2}' "$1"; }
how() { awk '$1=="SCHOICE"{print ($2 == "none" ? "-" : ($3 == "" ? "pass" : $3))}' "$1"; }
spec() { echo "$DRV" | tr ' ' '\n' | grep "^$1=" | cut -d= -f2-; }
ev() {      # ev TAG CAP RAMP WALLS SEEDS NAME=SPEC ... : the car's motor only -> res_TAG.json run_TAG.txt pick_TAG.txt
  local t=$1 w=$4 s=$5; CAP=$2; RAMP=$3; shift 5
  M jobs "$D/jobs_$t.json" "$w" "$@" >> "$LOG" 2>&1 || { note "jobs failed for $t"; return 1; }
  M run "$D/res_$t.json" "$WK" 3 "$s" "$D/jobs_$t.json" > "$D/run_$t.txt" 2>&1; [ "$(errs "$D/run_$t.txt")" = 0 ] || note "ERRORS in $t (run_$t.txt)"
  M pick "$D/pick_$t.txt" S "car=$D/res_$t.json" >> "$LOG" 2>&1
}

# ---- wait for the two jobs that make the models (one job at a time on the lab machine)
note "W025 waiting for W024_END and W024L_END (at most $WAIT s)"
ended() { grep -q "W024_END" "$LR/W024_files/w024_progress.txt" 2> /dev/null && { [ "${SKIP_W024L:-0}" = 1 ] || grep -q "W024L_END" "$LR/W024L_files/w024l_progress.txt" 2> /dev/null; }; }      # SKIP_W024L=1: W024L was cancelled
while ! ended; do
  [ $(( $(date +%s) - T0 )) -gt "$WAIT" ] && fin "STOP waited $WAIT s, W024 or W024L has not ended"; sleep 20
done
T0=$(date +%s); note "W025 start wk $WK budget $BUDGET s"
[ "$(sha256sum "$R21_TS" | cut -c1-64)" = 583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344 ] && [ "$(sha256sum "$R19_TS" | cut -c1-64)" = dda54ffa516d2b121661db08ce0bcdae666283a63b6d636c076adeea85a66455 ] || fin "STOP reference model SHA256 differs"
M check > "$D/check_out.txt" 2>&1 || fin "STOP check failed (check_out.txt)"

# ---- drivers: every exported student of W024 and W024L and every SAC export that exists
DRV=""; : > "$D/drivers.txt"
add() { [ -n "$2" ] && [ -s "$2" ] && { DRV="$DRV $1=$2"; echo "$1 $(sha256sum "$2" | cut -c1-64) $2" >> "$D/drivers.txt"; }; }
fl() { find "$1" -path "*/$2" 2> /dev/null | sort | head -1; }
for r in 3 4 5 6 7 8; do add "S$r" "$(fl "$P4/out" "dW/ts/S_r$r.ts")"; done
for r in 2 3 4 5 6 7 8; do add "A$r" "$(fl "$PL/out" "dA/ts/S_r$r.ts")"; add "B$r" "$(fl "$PL/out" "dB/ts/S_r$r.ts")"; done
for f in "$P4"/out/w024/sac/K*.ts; do [ -s "$f" ] && add "$(basename "$f" .ts)" "$f"; done
N=$(wc -l < "$D/drivers.txt"); note "DRIVERS $N: $(awk '{printf "%s ", $1}' "$D/drivers.txt")"
[ "$N" -ge 1 ] || fin "STOP no model found under $P4/out and $PL/out"

# ---- 1: selection at the two conditions (walls of the night x and of the evening e, seeds 301965 301966, plants FN FE FC)
ev A 8 12,9 x,e 301965,301966 "refR21=$R21_TS" "refR19s=$R19_TS" $DRV; CA=$(choice "$D/pick_A.txt"); HA=$(how "$D/pick_A.txt")
note "COND A cap 8 ramp 12/9: SCHOICE ${CA:-none} $HA | $(grep -E "^S (refR21|refR19s|${CA:-xx}) " "$D/pick_A.txt" | cut -c1-110 | tr '\n' ';')"; keep
ev B 8 4,7 x,e 301965,301966 "refR21=$R21_TS" "refR19s=$R19_TS" $DRV; CB=$(choice "$D/pick_B.txt"); HB=$(how "$D/pick_B.txt")
note "COND B cap 8 ramp 4/7: SCHOICE ${CB:-none} $HB | $(grep -E "^S (refR21|refR19s|${CB:-xx}) " "$D/pick_B.txt" | cut -c1-110 | tr '\n' ';')"; keep
[ "$CA" = none ] && CA=""; [ "$CB" = none ] && CB=""
CH=""; for c in $CA $CB; do case " $CH " in *" $c="*) ;; *) CH="$CH $c=$(spec "$c")";; esac; done
[ -n "$CH" ] || fin "choice none at both conditions | elapsed $(( $(date +%s) - T0 )) s"
[ -n "$CA" ] && cp "$(spec "$CA")" "$OUTF/models/w025_cap8_ramp12-9_${CA}_${HA}_sim_only.ts"; [ -n "$CB" ] && cp "$(spec "$CB")" "$OUTF/models/w025_cap8_ramp4-7_${CB}_${HB}_sim_only.ts"
(cd "$OUTF/models" && sha256sum -- *.ts > SHA256SUMS)

# ---- 2: the chosen models at other node settings (report only, same seeds): the trained setting, a middle ramp, the first real-car step
for c in "10 12,9" "8 8,8" "6 12,9" "6 4,7"; do
  [ "$(left)" -gt 600 ] || { note "OTHER $c skipped ($(left) s left)"; continue; }
  set -- $c; t=X$1_${2/,/-}; ev "$t" "$1" "$2" x,e 301965,301966 "refR21=$R21_TS" $CH
  note "OTHER cap $1 ramp ${2/,//}: $(grep -v -E 'BEST|CHOICE' "$D/pick_$t.txt" | cut -c1-110 | tr '\n' ';')"; keep
done

# ---- 3: confirmation with seeds and walls not used for the choice (report only)
conf() {      # conf TAG CAP RAMP NAME
  [ -n "$4" ] && [ "$(left)" -gt 420 ] || return 0
  ev "$1" "$2" "$3" x,e,n,d 301967,301968 "refR21=$R21_TS" "$4=$(spec "$4")"; note "CONFIRM $1 cap $2 ramp ${3/,//}: $(grep -v -E 'BEST|CHOICE' "$D/pick_$1.txt" | cut -c1-190 | tr '\n' ';')"; keep
}
conf CA 8 12,9 "$CA"; conf CB 8 4,7 "$CB"

# ---- 4: 2-car sets at node speed limit 8 (report only)
two() {      # two TAG RAMP NAME
  [ -n "$3" ] && [ "$(left)" -gt 420 ] || return 0
  CAP=8; RAMP=$2; M two "$D/jobs_2$1.json" e "refR21=$R21_TS" "$3=$(spec "$3")" >> "$LOG" 2>&1 && M run2 "$D/res_2$1.json" "$WK" 3 301943,301944 "$D/jobs_2$1.json" > "$D/run_2$1.txt" 2>&1
  "$PY" - "$D/res_2$1.json" > "$D/two_$1.txt" 2>> "$LOG" <<'PY'
import json, sys
T = {}
for r in json.load(open(sys.argv[1]))['results']:
    pn, dn, sn = r['label'].split('|'); d = T.setdefault(dn, dict(n=0, bad=0, contact=0)); d['n'] += 1; d['bad'] += r['outcome'] != 'complete'; d['contact'] += bool(r.get('contact'))
for k, d in sorted(T.items()): print('TWO %s runs %d incomplete %d contact %d' % (k, d['n'], d['bad'], d['contact']))
PY
  note "TWO $1 ramp ${2/,//}: $(tr '\n' ';' < "$D/two_$1.txt")"; keep
}
two A 12,9 "$CA"; [ "$CB" != "$CA" ] && two B 4,7 "$CB"
fin "A ${CA:-none} $HA | B ${CB:-none} $HB | elapsed $(( $(date +%s) - T0 )) s"
