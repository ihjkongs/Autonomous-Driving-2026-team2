#!/usr/bin/env bash
# W026: the simulator without its own 8 m/s limit.  The package vehicle model has v_max 8.0 (configs/task/dynamic.yaml), so W024 / W024L never drove faster than 8.0 m/s ground
# speed although the node speed limit was 10.  Tool = overlay mzK_w026.py (mzK_w024 unchanged + v_max = W26_VMAX in memory).  The car's motor only (30 A).  Lab WSL only.
# Stages: T teachers with v_max 8 and 12 -> S the existing students with v_max 12 -> D DAgger from the best of them with v_max 12 -> U its students -> confirmation.
# Rule (fixed before any result): orders/W026_vmax_unlocked.md.  Needs exported: RUN PY SRC MZK_MAP MZK_W OUTF WK, env_pkg.sh sourced.  Judge seeds 3099xx are not used.
set -u
RUN=${RUN:?RUN required}; PY=${PY:?PY required}; SRC=${SRC:?SRC required}; OUTF=${OUTF:?OUTF required}; MZK_W=${MZK_W:?MZK_W required}; WK=${WK:-4}; NR=${NR:-6}; NE=${NE:-80}; BUDGET=${BUDGET:-5400}; WAIT=${WAIT:-14400}
D=$RUN/out/w026; LOG=$RUN/logs/w026.log; mkdir -p "$D/teach" "$RUN/logs" "$OUTF/models"; cd "$SRC" || exit 2
P4=${P4:-$HOME/projects/final_k9map_runs/W024}; PL=${PL:-$HOME/projects/final_k9map_runs/W024L}; LR=${LR:-$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports}
IN=$RUN/src/final_k9map; R21_TS=$IN/deploy/models/final_out_R21_Oc5_S_r5.ts
export W24_ACT=car; VMX=12; CAP=10; RAMP=12,9; T0=$(date +%s)
note() { echo "$(date '+%F %T') $*" | tee -a "$OUTF/w026_progress.txt" "$LOG"; }
keep() { cp "$D"/*.txt "$D"/cfg_*.json "$OUTF/" 2>> "$LOG"; for f in "$D"/res_*.json; do [ -s "$f" ] && gzip -c "$f" > "$OUTF/$(basename "$f").gz"; done 2>> "$LOG"; }
fin() { keep; note "W026_END $*"; exit 0; }
left() { echo $(( BUDGET - $(date +%s) + T0 )); }
errs() { grep -o "errors [0-9]*" "$1" | awk '{print $2}' | tail -1; }
M() { W26_VMAX=$VMX W24_CAP=$CAP W24_RAMP=$RAMP "$PY" mzK_w026.py "$@"; }
choice() { awk -v t="$2CHOICE" '$1==t{print $2}' "$1" 2> /dev/null; }                                 # choice FILE PICKTAG
how() { awk -v t="$2CHOICE" '$1==t{print ($2 == "none" ? "-" : ($3 == "" ? "pass" : $3))}' "$1" 2> /dev/null; }
row() { grep -E "^$2 ($3) " "$1" | cut -c1-100 | tr '\n' ';'; }                                         # row FILE PICKTAG NAME|NAME
spec() { echo "$1" | tr ' ' '\n' | grep "^$2=" | cut -d= -f2-; }                                        # spec "NAME=SPEC ..." NAME
ev() {      # ev TAG PICKTAG VMAX WALLS SEEDS NAME=SPEC ... : the car's motor, node limit 10, ramp 12/9 -> res_TAG.json run_TAG.txt pick_TAG.txt
  local t=$1 pt=$2 w=$4 s=$5; VMX=$3; shift 5
  M jobs "$D/jobs_$t.json" "$w" "$@" >> "$LOG" 2>&1 || { note "jobs failed for $t"; return 1; }
  M run "$D/res_$t.json" "$WK" 3 "$s" "$D/jobs_$t.json" > "$D/run_$t.txt" 2>&1; [ "$(errs "$D/run_$t.txt")" = 0 ] || note "ERRORS in $t (run_$t.txt)"
  M pick "$D/pick_$t.txt" "$pt" "car=$D/res_$t.json" >> "$LOG" 2>&1
  "$PY" - "$D/res_$t.json" >> "$D/peak_speed.txt" 2>> "$LOG" <<PY
import json, sys
import numpy as np
p = np.array([r['peak_speed'] for r in json.load(open(sys.argv[1]))['results'] if r.get('peak_speed') is not None])
print('PEAK $t v_max $VMX runs %d peak speed min %.2f median %.2f max %.2f share above 8.05 %.2f' % (len(p), p.min(), np.median(p), p.max(), (p > 8.05).mean()))
PY
}

# ---- wait for the jobs ahead (one job at a time on the lab machine)
ended() {
  grep -q "W024_END" "$LR/W024_files/w024_progress.txt" 2> /dev/null || return 1
  [ "${SKIP_W024L:-0}" = 1 ] || grep -q "W024L_END" "$LR/W024L_files/w024l_progress.txt" 2> /dev/null || return 1
  [ "${SKIP_W025:-0}" = 1 ] || grep -q "W025_END" "$LR/W025_files/w025_progress.txt" 2> /dev/null || return 1
}
note "W026 waiting for W024_END, W024L_END and W025_END (at most $WAIT s)"
while ! ended; do [ $(( $(date +%s) - T0 )) -gt "$WAIT" ] && fin "STOP waited $WAIT s, a job ahead has not ended"; sleep 20; done
T0=$(date +%s); GF=$("$PY" -c "import torch; print(round(min(0.9, 2.4e9 / torch.cuda.get_device_properties(0).total_memory), 3))")
note "W026 start wk $WK rounds $NR episodes $NE budget $BUDGET s gpu_frac $GF"
[ "$(sha256sum "$R21_TS" | cut -c1-64)" = 583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344 ] || fin "STOP R21 model SHA256 differs"
[ -s "$P4/out/w024/cfg_dW.json" ] || fin "STOP missing $P4/out/w024/cfg_dW.json"
VMX=12; M check > "$D/check_out.txt" 2>&1 || fin "STOP check failed (check_out.txt)"; VMX=8; M check > "$D/check_8.txt" 2>&1
note "CHECK $(tail -1 "$D/check_out.txt" | cut -c1-150) || $(tail -1 "$D/check_8.txt" | cut -c1-60)"
: > "$D/peak_speed.txt"

# ---- T: the six teachers that passed in W024, in the simulator as W024 ran it (v_max 8) and without its limit (v_max 12)
VMX=12; TJ=$(M teachers "$D/teach") || fin "STOP teachers failed"
TS=""; for n in Ta00 Ta01 Ta02 Tb00 Tb01 Tb02; do s=$(spec "$TJ" $n); [ -n "$s" ] && TS="$TS $n=$s"; done; [ -n "$TS" ] || fin "STOP no teacher spec"
ev T8 T 8 x,e 301961 "refR21=$R21_TS" $TS; ev T12 T 12 x,e 301961 "refR21=$R21_TS" $TS
[ "$(errs "$D/run_T12.txt")" = 0 ] || fin "STOP teacher runs with v_max 12 had errors (run_T12.txt)"
grep -q "share above 8.05 0.00" <(grep "PEAK T12" "$D/peak_speed.txt") && fin "STOP no run above 8.05 m/s with v_max 12: the limit is still in place (peak_speed.txt)"
# teacher for D: the fastest that passes with v_max 12 and keeps 9 cm; else the passing one with the largest clearance
TD=$(awk '$1=="T" && $3=="pass" && $2!~/^ref/ && $13+0>=9 {print $9, $2}' "$D/pick_T12.txt" | sort -n | head -1 | awk '{print $2}')
[ -n "$TD" ] || TD=$(awk '$1=="T" && $3=="pass" && $2!~/^ref/ {print $13, $2}' "$D/pick_T12.txt" | sort -rn | head -1 | awk '{print $2}')
note "TEACHER v_max 8: $(row "$D/pick_T8.txt" T 'Ta00|Ta01|Ta02|Tb00|Tb01|Tb02') || v_max 12: $(row "$D/pick_T12.txt" T 'Ta00|Ta01|Ta02|Tb00|Tb01|Tb02') || teacher for D: ${TD:-none} || $(tr '\n' ';' < "$D/peak_speed.txt")"; keep

# ---- S: every existing student with v_max 12 (W024 S3-S8, W024L A2-A8 / B2-B8)
DRV=""; : > "$D/drivers.txt"
add() { [ -n "$2" ] && [ -s "$2" ] && { DRV="$DRV $1=$2"; echo "$1 $(sha256sum "$2" | cut -c1-64) $2" >> "$D/drivers.txt"; }; }
fl() { find "$1" -path "*/$2" 2> /dev/null | sort | head -1; }
for r in 3 4 5 6 7 8; do add "S$r" "$(fl "$P4/out" "dW/ts/S_r$r.ts")"; done
for r in 2 3 4 5 6 7 8; do add "A$r" "$(fl "$PL/out" "dA/ts/S_r$r.ts")"; add "B$r" "$(fl "$PL/out" "dB/ts/S_r$r.ts")"; done
note "DRIVERS $(wc -l < "$D/drivers.txt"): $(awk '{printf "%s ", $1}' "$D/drivers.txt")"
[ -n "$DRV" ] || fin "STOP no student found under $P4/out and $PL/out"
ev S12 S 12 x,e 301961,301962 "refR21=$R21_TS" $DRV; SC=$(choice "$D/pick_S12.txt" S); SH=$(how "$D/pick_S12.txt" S); [ "$SC" = none ] && SC=""
note "STUDENT existing, v_max 12: SCHOICE ${SC:-none} $SH | $(row "$D/pick_S12.txt" S "refR21|S3|${SC:-xx}") | $(grep "PEAK S12" "$D/peak_speed.txt")"; keep

# ---- D: DAgger with v_max 12 from the chosen existing student (S3 when none completes every run), teacher TD, the car's motor only
IT=$(spec "$DRV" "${SC:-S3}"); IN_=${SC:-S3}; IP=${IT%/ts/*}/students/$(basename "$IT" .ts).pt
[ -n "$TD" ] || fin "no teacher passes with v_max 12: D skipped | S ${SC:-none} $SH | elapsed $(( $(date +%s) - T0 )) s"
[ -s "$IT" ] && [ -s "$IP" ] || fin "STOP start weights missing for $IN_ ($IP)"
[ "$(left)" -gt 2400 ] || fin "D skipped ($(left) s left) | S ${SC:-none} $SH | elapsed $(( $(date +%s) - T0 )) s"
"$PY" - "$P4/out/w024/cfg_dW.json" "$D/teach/$TD.json" "$IP" "$IT" dU 301990000 "$GF" "$NE" > "$D/cfg_dU.json" <<'PY' || fin "STOP cfg failed"
import json, sys
c = json.load(open(sys.argv[1])); t, pt, ts, sub, sb, g, ne = sys.argv[2:9]
c.update(teacher_file=t, init_path=pt, init_ts=ts, sub=sub, seed_base=int(sb), gpu_frac=float(g), n_ep=int(ne), p_car=1.0); print(json.dumps(c))
PY
VMX=12; note "DAGGER dU start: from $IN_, teacher $TD, v_max 12 ($(left) s left)"; M dagger 1 "$NR" "$(cat "$D/cfg_dU.json")" > "$D/dagger_dU.log" 2>&1; note "DAGGER dU end rc $? students $(ls "$MZK_W/dU/ts/" 2> /dev/null | wc -l)"
grep "\[mzK/dU\]" "$MZK_W/progress.log" > "$D/progress_dU.txt" 2>> "$LOG"; tail -5 "$D/dagger_dU.log" > "$D/dagger_dU_tail.txt"
DU=""; for f in $(ls -v "$MZK_W/dU/ts/"S_r*.ts 2> /dev/null); do r=$(basename "$f" .ts); r=${r#S_r}; [ "$r" -ge 2 ] && DU="$DU U$r=$f"; done
[ -n "$DU" ] || fin "STOP DAgger made no student (dagger_dU_tail.txt)"

# ---- U: its students with v_max 12 (same walls and seeds as S)
ev U S 12 x,e 301961,301962 "refR21=$R21_TS" "refInit=$IT" $DU; UC=$(choice "$D/pick_U.txt" S); UH=$(how "$D/pick_U.txt" S); [ "$UC" = none ] && UC=""
note "STUDENT new, v_max 12: SCHOICE ${UC:-none} $UH | $(row "$D/pick_U.txt" S "refR21|refInit|${UC:-xx}")"; keep
[ -n "$UC" ] || fin "choice none | S ${SC:-none} $SH | elapsed $(( $(date +%s) - T0 )) s"
UT=$(spec "$DU" "$UC"); cp "$UT" "$OUTF/models/w026_out_vmax12_cap10_${UC}_${UH}_sim_only.ts"; (cd "$OUTF/models" && sha256sum -- *.ts > SHA256SUMS)

# ---- confirmation (report only): walls and seeds not used for the choice; and the same model in the simulator with the limit, at the node limit the car has now
if [ "$(left)" -gt 420 ]; then ev CU S 12 x,e,n,d 301969,301970 "refR21=$R21_TS" "refInit=$IT" "$UC=$UT"; note "CONFIRM v_max 12: $(row "$D/pick_CU.txt" S "refR21|refInit|$UC")"; keep; fi
if [ "$(left)" -gt 300 ]; then CAP=8; ev C8 S 8 x,e 301965,301966 "refR21=$R21_TS" "$UC=$UT"; CAP=10; note "NODE LIMIT 8 (ramp 12/9, seeds of W025): $(row "$D/pick_C8.txt" S "refR21|$UC")"; keep; fi
fin "U ${UC:-none} $UH | S ${SC:-none} $SH | teacher $TD | elapsed $(( $(date +%s) - T0 )) s"
