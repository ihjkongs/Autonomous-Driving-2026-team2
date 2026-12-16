#!/usr/bin/env bash
# W020: SHORTCUT policy, the R19s way. Teachers on the shortcut race line -> branch s (plan Ku 0.15) DAgger from R19s -> solo eval -> 2-car set sc2 -> pick;
# then branch f (plan Ku 0.12, faster corners) DAgger from branch s -> the same. Every step runs on three wall sets (narrow / day / evening).
# Written on the laptop 2026-12-16 21:0x KST for orders/W020_shortcut_follow_dagger.md; lab WSL only. Rules are in the order and in overlay mzK_w020
# (fixed before any W020 result). Judge seeds 3099xx are not used.
# Needs exported: RUN PY SRC MZK_W MZK_MAP OUTF WK, env_pkg.sh sourced.
set -u
OUTF=${OUTF:?OUTF required}; WK=${WK:-4}; RS=${RS:-8}; RF=${RF:-5}; BRANCHES=${BRANCHES:-"s f"}
[ "${MZK_MAP:-}" = FinalIsland_20261216_sc ] || { echo '[STOP] MZK_MAP must be FinalIsland_20261216_sc'; exit 2; }
D=$RUN/out/w020; LOG=$RUN/logs/w020.log; mkdir -p "$D/teach" "$OUTF/models"
W19=$HOME/projects/final_k9map_runs/W019/out/dagger/dTs; P_PT=$W19/students/S_r4.pt; P_TS=$W19/ts/S_r4.ts
P_SHA=dda54ffa516d2b121661db08ce0bcdae666283a63b6d636c076adeea85a66455
SEEDS=301951,301952; SEEDS2=301941,301942; cd "$SRC" || exit 2; LINE=$PWD/installation/maps/$MZK_MAP/${MZK_MAP}_line.npz
GPUFRAC=${GPUFRAC:-$("$PY" -c "import torch; print(round(min(0.9, 2.4e9 / torch.cuda.get_device_properties(0).total_memory), 3))")}
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
note() { echo "$(date '+%F %T') $*" >> "$OUTF/w020_progress.txt"; say "$*"; }
keep() { cp "$D"/*.txt "$D"/*.json "$OUTF/" 2>> "$LOG"; cp "$D/teach/"*.json "$OUTF/" 2>> "$LOG"; }
fin() { keep; note "W020_END $*"; exit 0; }
errs() { grep -o "errors [0-9]*" "$1" | awk '{print $2}'; }
two() {      # two NAME DRIVER=SPEC ... : set sc2 on the narrow walls, node close-range stop, 3 laps x 2 seeds
  local n=$1; shift
  "$PY" mzK_opp.py jobs "$D/jobs_${n}_sc2.json" sc2 K9 PF,TM "$@" STOP=lidar >> "$LOG" 2>&1
  "$PY" - "$D/jobs_${n}_sc2.json" >> "$LOG" 2>&1 <<'PYEOF'
import json, sys      # close-range stop as on the car (FOV 50); a teacher driver follows as its DAgger labels do (lat_max 1.2)
f = sys.argv[1]; J = json.load(open(f))
for j in J:
    j['stop'] = {'fov_deg': 50.0}
    if j['pol'].get('driver') == 'teacher': j['pol']['follow'] = {'lat_max': 1.2}
json.dump(J, open(f, 'w'), indent=1); print('stop / follow set in', len(J), 'jobs')
PYEOF
  "$PY" mzK_opp.py run "$D/${n}_sc2.json" "$WK" 3 "$SEEDS2" "$D/jobs_${n}_sc2.json" > "$D/${n}_sc2_run.txt" 2>&1
}
branch() {      # branch TAG TEACHER PT TS ROUNDS MIN_ROUND BETA SEED0
  local b=$1 tc=$2 pt=$3 ts=$4 nr=$5 mr=$6 beta=$7 sb=$8 SUB=dS$1 CFG TWO PK
  CFG=$("$PY" - "$D/teach/$tc.json" "$pt" "$ts" "$GPUFRAC" "$SUB" "$sb" "$beta" "$MZK_MAP" <<'PYEOF'
import json, sys
t, pt, ts, g, sub, sb, beta, m = sys.argv[1:9]
print(json.dumps({"combo": "K9", "upd": 5000, "lr": 0.0001, "bs": 256, "teacher_file": t, "tm_share": 0.1, "limits": [8.0], "laps": 3, "n_ep": 60,
                  "recent_w": 2.0, "p_rand": 0.5, "beta": json.loads(beta), "init": "X9", "init_path": pt, "init_ts": ts, "rounds_used": None, "p_sd": 0.3, "sub": sub,
                  "lon_wide_p": 0.5, "seed_base": int(sb), "workers": 3, "gpu_frac": float(g), "w_tc": 0.0, "devq_seeds": "301801,301802", "min_free_gb": 20,
                  "p_opp": 0.7, "opp_stop": "priv", "follow": {"lat_max": 1.2}, "opp_spec": {"lat_run": 0.35, "p_out": 0.35}, "extra_dirs": [],
                  "maps": {m: 0.4, m + "_d": 0.3, m + "_e": 0.3},
                  "plant_dr": {"Ku": [0.08, 0.15], "b": [-0.03, 0.02], "k": [1.11, 1.25], "loss": [0.94, 1.0], "p_delay": 0.3, "p_loss": 0.7, "s": [1.0, 1.07], "steer_tau": [0.03, 0.07]}}))
PYEOF
)
  echo "$CFG" > "$D/cfg_$b.json"; note "DAGGER $b start teacher $tc rounds $nr from $(basename "$(dirname "$(dirname "$pt")")")/$(basename "$pt")"
  "$PY" mzK_dagger.py rounds 1 "$nr" "$CFG" > "$D/dagger_$b.log" 2>&1; note "DAGGER $b end rc $?"
  cp "$MZK_W/$SUB/rounds.json" "$D/rounds_$b.json" 2>> "$LOG"; grep "\[mzK/$SUB\]" "$MZK_W/progress.log" > "$D/progress_$SUB.txt" 2>> "$LOG"; keep
  [ -s "$D/rounds_$b.json" ] || { note "PICK $b none (no rounds)"; return 0; }
  "$PY" mzK_w020.py cands "$MZK_W/$SUB/rounds.json" "$mr" 4 > "$D/cands_$b.txt" 2>> "$D/cands_${b}_note.txt"
  "$PY" mzK_w020.py jobs "$D/jobs_e_$b.json" 8.0,6.0 $(cat "$D/cands_$b.txt") >> "$LOG" 2>&1
  "$PY" mzK_w020.py run "$D/res_e_$b.json" "$WK" 5 "$SEEDS" "$D/jobs_e_$b.json" > "$D/run_e_$b.txt" 2>&1
  "$PY" mzK_w020.py table "$D/table_e_$b.txt" "$D/res_e_$b.json" >> "$LOG" 2>&1
  "$PY" mzK_w020.py solo "$D/solo_$b.txt" "$D/res_e_$b.json" "$D/cands_$b.txt" >> "$LOG" 2>&1
  note "EVAL $b $(head -1 "$D/run_e_$b.txt") | $(grep '^SOLO.*@L8' "$D/solo_$b.txt" | tr '\n' ';')"; keep
  TWO=$(awk '$1=="TWO"{$1=""; print}' "$D/solo_$b.txt"); if [ -z "${TWO// /}" ]; then note "PICK $b none (no candidate passes the solo rule)"; return 0; fi
  two "c$b" $TWO; "$PY" mzK_w020.py pick "$D/pick_$b.txt" "$D/solo_$b.txt" "$D/c${b}_sc2.json" >> "$LOG" 2>&1
  PK=$(awk '$1=="PICK"{print $2}' "$D/pick_$b.txt"); note "PICK $b ${PK:-?} | $(grep '^CAND2' "$D/pick_$b.txt" | tr '\n' ';')"
  local sl=$PK suf=""; if [ -z "$PK" ] || [ "$PK" = none ]; then sl=$(echo $TWO | awk '{print $1}' | cut -d= -f1); suf=_solo_only; fi
  local sx=$(awk -F= -v l="$sl" '$1==l{print $2}' "$D/cands_$b.txt"); cp "$sx" "$OUTF/models/final_sc_R20${b}_${sl}$suf.ts" && (cd "$OUTF/models" && sha256sum -- *.ts > SHA256SUMS); note "MODEL final_sc_R20${b}_${sl}$suf.ts $(sha256sum "$sx" | awk '{print $1}')"; keep
}
note "W020 start branches [$BRANCHES] wk $WK gpu_frac $GPUFRAC map $MZK_MAP"
for f in "$P_PT" "$P_TS" "$LINE"; do [ -s "$f" ] || fin "STOP missing input $f"; done
[ "$(sha256sum "$P_TS" | awk '{print $1}')" = "$P_SHA" ] || fin "STOP sha256 of R19s differs"
# A: teachers, solo on all plants and wall sets
TJ=$("$PY" mzK_w020.py teachers "$D/teach" "$LINE") || fin "STOP teachers failed"
"$PY" mzK_w020.py jobs "$D/jobs_t.json" 8.0 $TJ >> "$LOG" 2>&1
"$PY" mzK_w020.py run "$D/res_t.json" "$WK" 3 "$SEEDS" "$D/jobs_t.json" > "$D/run_t.txt" 2>&1
[ "$(errs "$D/run_t.txt")" = 0 ] || fin "STOP teacher runs had errors (see run_t.txt)"
"$PY" mzK_w020.py table "$D/table_t.txt" "$D/res_t.json" >> "$LOG" 2>&1
"$PY" mzK_w020.py tpick "$D/tpick_s.txt" "$D/res_t.json" T0,T1,T2 >> "$LOG" 2>&1; "$PY" mzK_w020.py tpick "$D/tpick_f.txt" "$D/res_t.json" T3,T4,T5 >> "$LOG" 2>&1
TS_=$(awk '$1=="TCHOICE"{print $2}' "$D/tpick_s.txt"); TF_=$(awk '$1=="TCHOICE"{print $2}' "$D/tpick_f.txt")
note "TEACHER $(head -1 "$D/run_t.txt") -> s $(tail -1 "$D/tpick_s.txt") f $(tail -1 "$D/tpick_f.txt") | $(cat "$D/tpick_s.txt" "$D/tpick_f.txt" | grep '^T[0-9]' | cut -c1-60 | tr '\n' ';')"; keep
[ -n "$TS_" ] && [ "$TS_" != none ] || fin "STOP no_teacher for branch s"
# A2: the same teacher behind / beside lead cars and at the merge (report only, but errors stop the job)
two t "$TS_=teacher:$D/teach/$TS_.json"; grep -q '"outcome": "error"' "$D/t_sc2.json" && fin "STOP 2-car teacher runs had errors (see t_sc2_run.txt)"; [ -s "$D/t_sc2.json" ] || fin "STOP 2-car teacher runs missing"
note "TEACHER2 $(grep -o '"label": "[^"]*", "done": "[^"]*", "contact": [0-9]*, "wall": [0-9]*' "$D/t_sc2_run.txt" | sed 's/"//g; s/label: //; s/, done: / /; s/, contact: / c/; s/, wall: / w/' | tr '\n' ';')"; keep
for b in $BRANCHES; do
  case $b in
    s) branch s "$TS_" "$P_PT" "$P_TS" "$RS" 5 '{"1": 0.85, "2": 0.5, "3": 0.25, "default": 0.0}' 301870000 ;;
    f) L=$(ls -v "$MZK_W"/dSs/students/S_r*.pt 2>/dev/null | tail -1); N=$(basename "${L:-none}" .pt)
       if [ -z "$TF_" ] || [ "$TF_" = none ] || [ ! -s "$MZK_W/dSs/ts/$N.ts" ]; then note "PICK f none (no teacher or no branch s student)"; continue; fi
       branch f "$TF_" "$L" "$MZK_W/dSs/ts/$N.ts" "$RF" 3 '{"1": 0.3, "default": 0.0}' 301880000 ;;
  esac
done
fin "PICK_s $(awk '$1=="PICK"{print $2}' "$D/pick_s.txt" 2>/dev/null) PICK_f $(awk '$1=="PICK"{print $2}' "$D/pick_f.txt" 2>/dev/null)"
