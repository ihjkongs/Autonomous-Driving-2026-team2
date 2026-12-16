#!/usr/bin/env bash
# W016 real-plant DAgger from B (written on the laptop 2026-12-16 11:4x KST for orders/W016; lab WSL only, background from W016 step 3).
# Rules are in orders/W016_out_real_plant_dagger.md and overlay mzK_calib (tcheck / rpick, fixed before any W016 result).
#   1 teachers T_R0..T_R2 = B's teacher (W005c T_out) with plan_plant = the conservative W015b matched plant (Ku + 0 / .03 / .06)
#   2 teacher check: matched plants, limit 8, 5 laps x seeds 301951-53 -> TCHOICE (first passing) or stop
#   3 DAgger ROUNDS rounds from B, new labels only, plant_dr around the matched plants (+ hard-steer speed loss), B's other settings
#   4 cands (mzK_select: rounds >= 3 with every PF/TM/PC quick check complete) -> eval on the matched plants, limits 8/5/3, 5 laps x 3 seeds
#   5 rpick vs B's best W015b setting (>= 3 % faster) -> RPICK; then dev2 2-car (PF, TM, close-stop lidar, dev seeds) for RPICK and B: report only
# Needs exported: RUN PY SRC MZK_W MZK_MAP OUTF W15B WK, env_pkg.sh sourced. Judge seeds 3099xx are not used.
set -u
OUTF=${OUTF:?OUTF required}; W15B=${W15B:?W15B required}
ROUNDS=${ROUNDS:-6}; WK=${WK:-4}; SUB=dR; SEED0=${SEED0:-301800000}
D=$RUN/out/w016; LOG=$RUN/logs/w016.log; mkdir -p "$D" "$OUTF"
PLJ=$W15B/out/match.txt.plants.json; REFRES=$W15B/out/res_AB.json
BT=$HOME/projects/final_k9map_runs/W005c/out/teach/T_out.json
BPT=$HOME/projects/final_k9map_runs/W005b2/out/dagger/dOpp/students/S_r7.pt
BTS=$HOME/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts
cd "$SRC" || exit 2
GPUFRAC=${GPUFRAC:-$("$PY" -c "import torch; print(round(min(0.9, 2.4e9 / torch.cuda.get_device_properties(0).total_memory), 3))")}
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
note() { echo "$(date '+%F %T') $*" >> "$OUTF/w016_progress.txt"; say "$*"; }
fin() { cp "$D"/*.txt "$D"/*.json "$OUTF/" 2>> "$LOG"; note "W016_END $*"; exit 0; }
note "W016 start rounds $ROUNDS seed0 $SEED0 wk $WK gpu_frac $GPUFRAC plants $(cat "$PLJ")"
# 1-2 teacher
"$PY" mzK_calib.py teacher_real "$D/teach" "$BT" "$PLJ" > "$D/teachers.txt" 2>> "$LOG" || fin "STOP teacher_real failed"
"$PY" mzK_calib.py jobs_eval "$D/jobs_t.json" "$PLJ" 8.0 "T_R0=teacher:$D/teach/T_R0.json" "T_R1=teacher:$D/teach/T_R1.json" "T_R2=teacher:$D/teach/T_R2.json" >> "$LOG" 2>&1
"$PY" mzK_calib.py run "$D/res_t.json" "$WK" 5 301951,301952,301953 "$D/jobs_t.json" > "$D/run_t.txt" 2>&1
"$PY" mzK_calib.py tcheck "$D/tcheck.txt" "$D/res_t.json" "$PLJ" >> "$LOG" 2>&1
TCH=$(awk '$1=="TCHOICE"{print $2}' "$D/tcheck.txt")
note "TEACHER $(head -1 "$D/run_t.txt") -> TCHOICE ${TCH:-?}"
[ -n "$TCH" ] && [ "$TCH" != none ] || fin "STOP no_teacher"
# 3 DAgger
DR=$("$PY" mzK_calib.py plant_dr "$PLJ")
CFG=$("$PY" - "$D/teach/$TCH.json" "$BPT" "$BTS" "$GPUFRAC" "$SUB" "$SEED0" "$DR" <<'EOF'
import json, sys
t, pt, ts, g, sub, sb, dr = sys.argv[1:8]
print(json.dumps({"combo": "K9", "upd": 5000, "lr": 0.0001, "bs": 256, "teacher_file": t, "tm_share": 0.1, "limits": [8.0], "laps": 3, "n_ep": 60,
                  "recent_w": 2.0, "p_rand": 0.5, "beta": {"1": 0.3, "default": 0.0}, "init": "X9", "init_path": pt, "init_ts": ts,
                  "rounds_used": None, "p_sd": 0.3, "sub": sub, "lon_wide_p": 0.5, "seed_base": int(sb), "workers": 3, "gpu_frac": float(g), "w_tc": 0.0,
                  "devq_seeds": "301801,301802", "min_free_gb": 20, "p_opp": 0.5, "opp_stop": "priv", "follow": {}, "extra_dirs": [],
                  "plant_dr": json.loads(dr)}))
EOF
)
echo "$CFG" > "$D/cfg.json"
note "DAGGER start teacher $TCH plant_dr $DR"
"$PY" mzK_dagger.py rounds 1 "$ROUNDS" "$CFG" > "$D/dagger.log" 2>&1
note "DAGGER end rc $?"
cp "$MZK_W/$SUB/rounds.json" "$D/rounds.json" 2>> "$LOG"; grep "\[mzK/$SUB\]" "$MZK_W/progress.log" > "$D/progress_$SUB.txt" 2>> "$LOG"
# 4 eval
"$PY" mzK_select.py cands "$MZK_W/$SUB/rounds.json" 4 > "$D/cands.txt" 2>> "$LOG"
[ -s "$D/cands.txt" ] || fin "STOP no_cands (no round >= 3 with every quick check complete)"
"$PY" mzK_calib.py jobs_eval "$D/jobs_e.json" "$PLJ" 8.0,5.0,3.0 $(cat "$D/cands.txt") >> "$LOG" 2>&1
"$PY" mzK_calib.py run "$D/res_e.json" "$WK" 5 301951,301952,301953 "$D/jobs_e.json" > "$D/run_e.txt" 2>&1
"$PY" mzK_calib.py table "$D/table_e.txt" "$D/res_e.json" >> "$LOG" 2>&1
"$PY" mzK_calib.py rpick "$D/rpick.txt" "$D/res_e.json" "$PLJ" "$REFRES" >> "$LOG" 2>&1
RP=$(awk '$1=="RPICK"{print $2}' "$D/rpick.txt")
note "EVAL $(head -1 "$D/run_e.txt") -> $(grep '^REF' "$D/rpick.txt") RPICK ${RP:-?}"
[ -n "$RP" ] && [ "$RP" != none ] || fin "RPICK none"
# 5 model copy + dev2 (report only)
SL=${RP%%@*}; SX=$(awk -F= -v l="$SL" '$1==l{print $2}' "$D/cands.txt")
mkdir -p "$OUTF/models"; cp "$SX" "$OUTF/models/final_out_R16_${SL}.ts"; (cd "$OUTF/models" && sha256sum -- *.ts > SHA256SUMS)
"$PY" mzK_opp.py jobs "$D/jobs_dev2.json" dev2 K9 PF,TM "R16_$SL=$SX" "REF=$BTS" STOP=lidar >> "$LOG" 2>&1
"$PY" mzK_opp.py run "$D/dev2.json" "$WK" 3 301941,301942 "$D/jobs_dev2.json" > "$D/dev2_run.txt" 2>&1
"$PY" mzK_opp.py gate "$D/dev2_gate.json" "$D/dev2.json" > "$D/dev2_gate.txt" 2>&1
fin "RPICK $RP $(awk '{print $1}' "$OUTF/models/SHA256SUMS" | head -1)"
