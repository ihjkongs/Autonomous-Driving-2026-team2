#!/usr/bin/env bash
# W022: SHORTCUT policy with more room at the channel (orders/W022_shortcut_margin_dagger.md). Teachers (36, race lines with 11-16 cm margin, slower plan only around the channel)
# -> DAgger from W020 S_r8 -> solo evaluation on three wall sets and the measured speed response -> 2-car set sc2 -> pick. Rules: overlay mzK_w022 (fixed before any result). Lab WSL only.
# Needs exported: RUN PY SRC MZK_W MZK_MAP OUTF WK, env_pkg.sh sourced. Judge seeds 3099xx are not used.
set -u
OUTF=${OUTF:?OUTF required}; WK=${WK:-4}; NR=${NR:-9}; NE=${NE:-80}; [ "${MZK_MAP:-}" = FinalIsland_20261216_sc ] || { echo '[STOP] MZK_MAP must be FinalIsland_20261216_sc'; exit 2; }
D=$RUN/out/w022; LOG=$RUN/logs/w022.log; mkdir -p "$D/teach" "$OUTF/models"; cd "$SRC" || exit 2
P=$HOME/projects/final_k9map_runs/W020/out/dagger/dSs; P_PT=$P/students/S_r8.pt; P_TS=$P/ts/S_r8.ts; P_SHA=2f862b142992881e4856cf566218dbd825f9f15c67e3565d86c8f50ad56b41ff
GF=$("$PY" -c "import torch; print(round(min(0.9, 2.4e9 / torch.cuda.get_device_properties(0).total_memory), 3))"); Q=C3,C4,C3r,C4r,M1r,M2r
note() { echo "$(date '+%F %T') $*" | tee -a "$OUTF/w022_progress.txt" "$LOG"; }
keep() { cp "$D"/*.txt "$D"/*.json "$OUTF/" 2>> "$LOG"; cp "$D/teach/${TC:-none}.json" "$OUTF/" 2>> "$LOG"; }
fin() { keep; note "W022_END $*"; exit 0; }
errs() { grep -o "errors [0-9]*" "$1" | awk '{print $2}'; }
note "W022 start wk $WK rounds $NR episodes $NE gpu_frac $GF"
for f in "$P_PT" "$P_TS"; do [ -s "$f" ] || fin "STOP missing input $f"; done; [ "$(sha256sum "$P_TS" | awk '{print $1}')" = "$P_SHA" ] || fin "STOP sha256 of W020 S_r8 differs"
TJ=$("$PY" mzK_w022.py teachers "$D/teach") || fin "STOP teachers failed"
"$PY" mzK_w022.py jobs "$D/jobs_t.json" 8.0 $Q n,d,e $TJ >> "$LOG" 2>&1; "$PY" mzK_w022.py run "$D/res_t.json" "$WK" 3 301951 "$D/jobs_t.json" > "$D/run_t.txt" 2>&1; [ "$(errs "$D/run_t.txt")" = 0 ] || fin "STOP teacher runs had errors (see run_t.txt)"
"$PY" mzK_w022.py tpick "$D/tpick.txt" "$D/res_t.json" >> "$LOG" 2>&1; TC=$(awk '$1=="TCHOICE"{print $2}' "$D/tpick.txt"); note "TEACHER $(tail -1 "$D/tpick.txt") | $(head -3 "$D/tpick.txt" | cut -c1-52 | tr '\n' ';')"; keep; [ -n "$TC" ] && [ "$TC" != none ] || fin "STOP no teacher completes C3, C4, C3r, C4r"
CFG=$("$PY" - "$D/teach/$TC.json" "$P_PT" "$P_TS" "$GF" "$MZK_MAP" "$NE" <<'PYEOF'
import json, sys
t, pt, ts, g, m, ne = sys.argv[1:7]
print(json.dumps({"combo": "K9", "upd": 5000, "lr": 0.0001, "bs": 256, "teacher_file": t, "tm_share": 0.0, "limits": [8.0], "laps": 3, "n_ep": int(ne), "n_workers": 4, "lon_real_p": 0.6,
                  "recent_w": 2.0, "p_rand": 0.5, "beta": {"1": 0.4, "2": 0.2, "default": 0.0}, "init": "X9", "init_path": pt, "init_ts": ts, "rounds_used": None, "p_sd": 0.3, "sub": "dV",
                  "lon_wide_p": 0.5, "seed_base": 301910000, "gpu_frac": float(g), "w_tc": 0.0, "devq_seeds": "301801", "min_free_gb": 20, "p_opp": 0.6, "opp_stop": "priv", "follow": {"lat_max": 1.2},
                  "opp_spec": {"lat_run": 0.35, "p_out": 0.35}, "extra_dirs": [], "maps": {m: 0.4, m + "_d": 0.3, m + "_e": 0.3},
                  "plant_dr": {"Ku": [0.08, 0.15], "b": [-0.03, 0.02], "k": [1.11, 1.25], "loss": [0.94, 1.0], "p_delay": 0.3, "p_loss": 0.7, "s": [1.0, 1.07], "steer_tau": [0.03, 0.07]}}))
PYEOF
)
echo "$CFG" > "$D/cfg.json"; note "DAGGER start teacher $TC"; "$PY" mzK_w022.py dagger 1 "$NR" "$CFG" > "$D/dagger.log" 2>&1; note "DAGGER end rc $?"; cp "$MZK_W/dV/rounds.json" "$D/rounds.json" 2>> "$LOG"; grep "\[mzK/dV\]" "$MZK_W/progress.log" > "$D/progress_dV.txt"; keep
DR=""; for t in $(ls -v "$MZK_W/dV/ts/"S_r*.ts 2>/dev/null); do r=$(basename "$t" .ts); r=${r#S_r}; [ "$r" -ge 4 ] && DR="$DR V$r=$t"; done; [ -n "$DR" ] || fin "PICK none (no student from round 4 on)"
"$PY" mzK_w022.py jobs "$D/jobs_s.json" 8.0 $Q n,d,e $DR >> "$LOG" 2>&1; "$PY" mzK_w022.py run "$D/res_s.json" "$WK" 3 301951,301952 "$D/jobs_s.json" > "$D/run_s.txt" 2>&1; "$PY" mzK_w022.py solo "$D/solo.txt" "$D/res_s.json" 3 >> "$LOG" 2>&1; "$PY" mzK_w022.py rank "$D/rank_s.txt" "$D/res_s.json" >> "$LOG" 2>&1; "$PY" -c "import mzK_w022 as M; M.W.table('$D/table_s.txt', '$D/res_s.json')" >> "$LOG" 2>&1
note "SOLO $(head -1 "$D/run_s.txt") | $(cut -c1-58 "$D/solo.txt" | tr '\n' ';')"; keep
ch=$(awk '$1=="TWO"{$1=""; print}' "$D/solo.txt"); T2=""; for n in $ch; do x=$(echo $DR | tr ' ' '\n' | grep "^$n=" || true); T2="$T2 $x"; done; [ -n "${T2// /}" ] || fin "PICK none (no student completes the core plants)"
"$PY" mzK_w022.py two "$D/jobs_2.json" n $T2 >> "$LOG" 2>&1; "$PY" mzK_w022.py run2 "$D/res_2.json" "$WK" 3 301941,301942 "$D/jobs_2.json" > "$D/run_2.txt" 2>&1; "$PY" mzK_w022.py pick "$D/pick.txt" "$D/res_s.json" "$D/res_2.json" >> "$LOG" 2>&1
note "$(tr '\n' ';' < "$D/pick.txt" | cut -c1-900)"; PK=$(awk '$1=="PICK"{print $2}' "$D/pick.txt"); suf=""; if [ -z "$PK" ] || [ "$PK" = none ]; then PK=$(echo $ch | awk '{print $1}'); suf=_not_picked; fi
sx=$(echo $DR | tr ' ' '\n' | grep "^$PK=" | cut -d= -f2); cp "$sx" "$OUTF/models/final_sc_R22s_$PK$suf.ts"; (cd "$OUTF/models" && sha256sum -- *.ts > SHA256SUMS); note "MODEL final_sc_R22s_$PK$suf.ts $(sha256sum "$sx" | awk '{print $1}')"
fin "PICK $(awk '$1=="PICK"{print $2}' "$D/pick.txt")"
