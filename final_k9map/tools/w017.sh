#!/usr/bin/env bash
# W017: corrected map (FinalIsland_20261216_out) -> field reproduction check -> new teacher -> DAgger from R16 -> pick.
# Written on the laptop 2026-12-16 15:2x KST for orders/W017_out_map_fix_dagger.md; lab WSL only, background from W017 step 3.
# Rules are in the order and in overlay mzK_w017 (fixed before any W017 result). Judge seeds 3099xx are not used.
# Needs exported: RUN PY SRC MZK_W MZK_MAP OUTF WK, env_pkg.sh sourced.
set -u
OUTF=${OUTF:?OUTF required}; ROUNDS=${ROUNDS:-5}; WK=${WK:-4}; SUB=dM; SEED0=${SEED0:-301820000}
[ "${MZK_MAP:-}" = FinalIsland_20261216_out ] || { echo '[STOP] MZK_MAP must be FinalIsland_20261216_out'; exit 2; }
D=$RUN/out/w017; LOG=$RUN/logs/w017.log; mkdir -p "$D/teach" "$OUTF"
W16=$HOME/projects/final_k9map_runs/W016
R16PT=$W16/out/dagger/dR/students/S_r6.pt; R16TS=$W16/out/dagger/dR/ts/S_r6.ts
BTS=$HOME/projects/final_k9map_runs/W005b2/out/dagger/dOpp/ts/S_r7.ts
BASET=$W16/out/w016/teach/T_R1.json; BASEL=$HOME/projects/final_k9map_runs/W004/out/tline/out_vm03_v07.npz
SEEDS=301951,301952,301953
cd "$SRC" || exit 2
GPUFRAC=${GPUFRAC:-$("$PY" -c "import torch; print(round(min(0.9, 2.4e9 / torch.cuda.get_device_properties(0).total_memory), 3))")}
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
note() { echo "$(date '+%F %T') $*" >> "$OUTF/w017_progress.txt"; say "$*"; }
fin() { cp "$D"/*.txt "$D"/*.json "$OUTF/" 2>> "$LOG"; cp "$D/teach/"*.json "$OUTF/" 2>> "$LOG"; note "W017_END $*"; exit 0; }
note "W017 start rounds $ROUNDS seed0 $SEED0 wk $WK gpu_frac $GPUFRAC map $MZK_MAP"
# A: new teacher line (background, 1 process) + field reproduction on the corrected map
"$PY" mzK_w017.py line "$D/line_new.npz" "$BASEL" > "$D/line.txt" 2>&1 &
LPID=$!
"$PY" mzK_w017.py jobs_field "$D/jobs_a.json" "R16=$R16TS" "B=$BTS" >> "$LOG" 2>&1
"$PY" mzK_w017.py run "$D/res_a.json" "$((WK - 1))" 5 "$SEEDS" "$D/jobs_a.json" > "$D/run_a.txt" 2>&1
"$PY" mzK_w017.py table "$D/table_a.txt" "$D/res_a.json" >> "$LOG" 2>&1
"$PY" mzK_w017.py plants "$D/plants.json" "$D/res_a.json" > "$D/plants.txt" 2>> "$LOG"
note "FIELD $(head -1 "$D/run_a.txt") -> $(grep '^PLANTS' "$D/plants.txt")"
cp "$D"/table_a.txt "$D"/plants.txt "$OUTF/" 2>> "$LOG"
grep -q '^PLANTS C' "$D/plants.txt" || { wait "$LPID"; fin "STOP no_plants (no plant reproduces the clean field runs on the corrected map)"; }
wait "$LPID"; note "LINE rc $? $(grep '^LINE new' "$D/line.txt")"
# B: teachers (old/new line x vmax 6/7 x plan Ku +0/+0.03); a failed new line leaves the four old-line teachers
if [ -s "$D/line_new.npz" ]; then NL=$D/line_new.npz; else NL=$BASEL; note "LINE failed: new-line teachers use the old line"; fi
TJ=$("$PY" mzK_w017.py teachers "$D/teach" "$BASET" "$NL" "$D/plants.json" 2> "$D/teachers.txt") || fin "STOP teachers failed"
"$PY" mzK_calib.py jobs_eval "$D/jobs_t.json" "$D/plants.json" 8.0 $TJ >> "$LOG" 2>&1
"$PY" mzK_w017.py run "$D/res_t.json" "$WK" 5 "$SEEDS" "$D/jobs_t.json" > "$D/run_t.txt" 2>&1
"$PY" mzK_w017.py table "$D/table_t.txt" "$D/res_t.json" >> "$LOG" 2>&1
"$PY" mzK_w017.py tpick "$D/tpick.txt" "$D/res_t.json" "$D/plants.json" >> "$LOG" 2>&1
TCH=$(awk '$1=="TCHOICE"{print $2}' "$D/tpick.txt")
note "TEACHER $(head -1 "$D/run_t.txt") -> TCHOICE ${TCH:-?}"
cp "$D"/table_t.txt "$D"/tpick.txt "$OUTF/" 2>> "$LOG"
[ -n "$TCH" ] && [ "$TCH" != none ] || fin "STOP no_teacher"
# C: DAgger from R16 on the corrected map
DR=$("$PY" mzK_w017.py plant_dr "$D/plants.json")
CFG=$("$PY" - "$D/teach/$TCH.json" "$R16PT" "$R16TS" "$GPUFRAC" "$SUB" "$SEED0" "$DR" <<'EOF'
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
# D: candidates on all four plants, limits 8 / 6 / 5
"$PY" mzK_select.py cands "$MZK_W/$SUB/rounds.json" 4 > "$D/cands.txt" 2>> "$LOG"
[ -s "$D/cands.txt" ] || fin "STOP no_cands (no round >= 3 with every quick check complete)"
echo '{"tag": "W017_all", "plants": ["C1", "C2", "C3", "C4"]}' > "$D/plants_all.json"
"$PY" mzK_calib.py jobs_eval "$D/jobs_e.json" "$D/plants_all.json" 8.0,6.0,5.0 $(cat "$D/cands.txt") >> "$LOG" 2>&1
"$PY" mzK_w017.py run "$D/res_e.json" "$WK" 5 "$SEEDS" "$D/jobs_e.json" > "$D/run_e.txt" 2>&1
"$PY" mzK_w017.py table "$D/table_e.txt" "$D/res_e.json" >> "$LOG" 2>&1
"$PY" mzK_w017.py pick "$D/pick.txt" "$D/res_e.json" "$D/res_a.json" >> "$LOG" 2>&1
PK=$(awk '$1=="PICK"{print $2}' "$D/pick.txt")
note "EVAL $(head -1 "$D/run_e.txt") -> $(grep '^REF' "$D/pick.txt" | tr '\n' ';') PICK ${PK:-?}"
[ -n "$PK" ] && [ "$PK" != none ] || fin "PICK none"
# E: model copy + 2-car dev2 against R16 (report only)
SL=${PK%%@*}; SX=$(awk -F= -v l="$SL" '$1==l{print $2}' "$D/cands.txt")
mkdir -p "$OUTF/models"; cp "$SX" "$OUTF/models/final_out_R17_${SL}.ts"; (cd "$OUTF/models" && sha256sum -- *.ts > SHA256SUMS)
cp "$D"/*.txt "$OUTF/" 2>> "$LOG"; note "MODEL final_out_R17_${SL}.ts $(awk '{print $1}' "$OUTF/models/SHA256SUMS" | head -1) (dev2 follows)"
"$PY" mzK_opp.py jobs "$D/jobs_dev2.json" dev2 K9 PF,TM "R17_$SL=$SX" "REF=$R16TS" STOP=lidar >> "$LOG" 2>&1
"$PY" mzK_opp.py run "$D/dev2.json" "$WK" 3 301941,301942 "$D/jobs_dev2.json" > "$D/dev2_run.txt" 2>&1
"$PY" mzK_opp.py gate "$D/dev2_gate.json" "$D/dev2.json" > "$D/dev2_gate.txt" 2>&1
fin "PICK $PK $(awk '{print $1}' "$OUTF/models/SHA256SUMS" | head -1)"
