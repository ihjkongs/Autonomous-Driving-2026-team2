#!/usr/bin/env bash
# W024: the fastest lap the simulator gives when the speed cap (8 -> 10), the node ramp limits (4/7 -> 12/9) and imitation-only training are lifted (orders/W024_unlocked_fastest.md).
# Vehicle = the fit to the car's drives (W023b), evaluated with the car's motor (car, 3.3 m/s2) and with the motor current limit raised (amp, 6.5 m/s2).
#   SMOKE   one teacher + R21 driven once; residual SAC trained for 2 minutes, exported and driven once (SAC is skipped later if this fails)
#   T       teacher sweep, outer route (18)        -> TCHOICE          Tsc  teacher sweep, shortcut (48) -> TCHOICE
#   S       DAgger from R21 with the outer teacher -> SCHOICE          Ssc  DAgger from W020 S_r8, only if the shortcut teacher is >= 0.15 s faster than the outer one
#   R       residual SAC on the faster chosen student (its route) -> RCHOICE
#   TWO     2-car sets at node limit 8 for the final outer model, on the fitted plants (report only)
# Rules: overlay mzK_w024.pick (fixed before any result). Lab WSL only. Needs exported: RUN PY SRC MZK_W OUTF WK, env_pkg.sh sourced. Judge seeds 3099xx are not used.
set -u
OUTF=${OUTF:?OUTF required}; WK=${WK:-4}; NR=${NR:-8}; NE=${NE:-80}; SACH=${SACH:-0.75}; BUDGET=${BUDGET:-12600}; T0=$(date +%s)
OM=FinalIsland_20261216_out; SM=FinalIsland_20261216_sc; D=$RUN/out/w024; LOG=$RUN/logs/w024.log; mkdir -p "$D/teach" "$D/teach_sc" "$D/sac" "$OUTF/models" "$RUN/logs"; cd "$SRC" || exit 2
IN=$RUN/src/final_k9map; R21_PT=$IN/rl/w024/R21_S_r5.pt; R21_TS=$IN/deploy/models/final_out_R21_Oc5_S_r5.ts; TPL=$SRC/../../.local/hj/disposable/261207/99d/sac/A7/cfg.json
P20=$HOME/projects/final_k9map_runs/W020/out/dagger/dSs; P20_PT=$P20/students/S_r8.pt; P20_TS=$P20/ts/S_r8.ts
GF=$("$PY" -c "import torch; print(round(min(0.9, 2.4e9 / torch.cuda.get_device_properties(0).total_memory), 3))")
note() { echo "$(date '+%F %T') $*" | tee -a "$OUTF/w024_progress.txt" "$LOG"; }
keep() { cp "$D"/*.txt "$D"/cfg_*.json "$D"/sac_*.json "$OUTF/" 2>> "$LOG"; for f in "$D"/res_*.json; do [ -s "$f" ] && gzip -c "$f" > "$OUTF/$(basename "$f").gz"; done 2>> "$LOG"; }
fin() { keep; note "W024_END $*"; exit 0; }
left() { echo $(( BUDGET - $(date +%s) + T0 )); }
errs() { grep -o "errors [0-9]*" "$1" | awk '{print $2}' | tail -1; }
M() { "$PY" mzK_w024.py "$@"; }
ev() {      # ev FILETAG PICKTAG WALLS SEEDS NAME=SPEC ... : both motors -> res_FILETAG_{car,amp}.json, pick_FILETAG.txt; returns 1 when a run had an error
  local ft=$1 pt=$2 wl=$3 sd=$4 a bad=0; shift 4
  for a in car amp; do
    export W24_ACT=$a; M jobs "$D/jobs_${ft}_$a.json" "$wl" "$@" >> "$LOG" 2>&1 || bad=1
    M run "$D/res_${ft}_$a.json" "$WK" 3 "$sd" "$D/jobs_${ft}_$a.json" > "$D/run_${ft}_$a.txt" 2>&1; [ "$(errs "$D/run_${ft}_$a.txt")" = 0 ] || bad=1
  done; export W24_ACT=car
  M pick "$D/pick_$ft.txt" "$pt" "car=$D/res_${ft}_car.json" "amp=$D/res_${ft}_amp.json" >> "$LOG" 2>&1 || bad=1; return $bad
}
choice() { awk -v t="$2CHOICE" '$1==t{print $2}' "$1" 2>/dev/null; }                                  # choice FILE PICKTAG
score() { awk -v t="$2" -v n="$3" '$1==t && $2==n{print $5}' "$1" 2>/dev/null | head -1; }           # score FILE PICKTAG NAME
spec() { echo "$1" | tr ' ' '\n' | grep "^$2=" | cut -d= -f2-; }                                        # spec "NAME=SPEC ..." NAME
cfg() {      # cfg TEACHER.json INIT.pt INIT.ts SUB SEED_BASE MAPS_JSON OPP_JSON
  "$PY" - "$@" "$GF" "$NE" <<'PYEOF'
import json, sys
t, pt, ts, sub, sb, maps, opp, g, ne = sys.argv[1:10]
print(json.dumps({"combo": "K9", "upd": 5000, "lr": 0.0001, "bs": 256, "teacher_file": t, "tm_share": 0.0, "limits": [10.0], "laps": 3, "n_ep": int(ne), "n_workers": 4, "p_car": 0.5,
                  "recent_w": 2.0, "p_rand": 0.5, "beta": {"1": 1.0, "2": 0.3, "default": 0.0}, "init": "X9", "init_path": pt, "init_ts": ts, "rounds_used": None, "p_sd": 0.3, "sub": sub,
                  "lon_wide_p": 0.0, "seed_base": int(sb), "gpu_frac": float(g), "w_tc": 0.0, "devq_seeds": "301801", "min_free_gb": 20, "p_opp": 0.5, "opp_stop": "priv", "follow": {"lat_max": 1.2},
                  "opp_spec": json.loads(opp), "extra_dirs": [], "maps": json.loads(maps),
                  "plant_dr": {"Ku": [0.085, 0.14], "b": [-0.03, 0.02], "k": [1.07, 1.28], "loss": [0.96, 1.0], "p_delay": 0.6, "p_loss": 0.3, "s": [0.935, 0.985], "steer_tau": [0.03, 0.07]}}))
PYEOF
}
students() { local o="" t r; for t in $(ls -v "$MZK_W/$1/ts/"S_r*.ts 2>/dev/null); do r=$(basename "$t" .ts); r=${r#S_r}; [ "$r" -ge 3 ] && o="$o $2$r=$t"; done; echo "$o"; }      # students SUB PREFIX
train() {      # train SUB CFG_FILE : DAgger rounds 1..NR
  note "DAGGER $1 start ($(left) s left)"; M dagger 1 "$NR" "$(cat "$2")" > "$D/dagger_$1.log" 2>&1; note "DAGGER $1 end rc $? students $(ls "$MZK_W/$1/ts/" 2>/dev/null | wc -l)"
  cp "$MZK_W/$1/rounds.json" "$D/rounds_$1.json" 2>> "$LOG"; grep "\[mzK/$1\]" "$MZK_W/progress.log" > "$D/progress_$1.txt" 2>> "$LOG"; tail -5 "$D/dagger_$1.log" > "$D/dagger_$1_tail.txt"
}
note "W024 start wk $WK rounds $NR episodes $NE sac hours $SACH budget $BUDGET s gpu_frac $GF"
for f in "$R21_PT" "$R21_TS" "$TPL" "installation/maps/$OM/w024_F.npz"; do [ -s "$f" ] || fin "STOP missing input $f"; done
export MZK_MAP=$OM W24_ACT=car; M check > "$D/check_out.txt" 2>&1 || fin "STOP check failed (check_out.txt)"; MZK_MAP=$SM M check > "$D/check_sc.txt" 2>&1 || note "shortcut check failed (check_sc.txt): the shortcut stages are skipped"
note "CHECK $(tail -1 "$D/check_out.txt" | cut -c1-150)"

# ---- SMOKE: every code path once, a few minutes
TJ=$(M teachers "$D/teach") || fin "STOP teachers failed"
ev smoke T x 301961 "refR21=$R21_TS" "Tb11=$(spec "$TJ" Tb11)"; [ "$(errs "$D/run_smoke_car.txt")" = 0 ] && [ "$(errs "$D/run_smoke_amp.txt")" = 0 ] || fin "STOP smoke runs had errors (run_smoke_car.txt, run_smoke_amp.txt)"
note "SMOKE drive $(tr '\n' ';' < "$D/pick_smoke.txt" | cut -c1-420)"
SAC_OK=0
if M vprof "$D/teach/Tb11.json" "$D/sac/vprof_smoke.npz" > "$D/sac_smoke.txt" 2>&1 && M sac_cfg "$D/sac_smoke.json" "$TPL" "$R21_TS" "$D/teach/Tb11.json" "$D/sac/vprof_smoke.npz" 0.035 >> "$D/sac_smoke.txt" 2>&1; then
  M sac_train "$D/sac_smoke.json" "$D/sac/smoke" > "$D/sac_smoke_train.log" 2>&1; rc=$?; ne=$(grep -c '"ep"' "$D/sac/smoke/train_log.jsonl" 2>/dev/null); ne=${ne:-0}
  if [ $rc = 0 ] && [ "$ne" -ge 3 ] && M sac_export "$D/sac/smoke/ck_last.pt" "$D/sac/smoke.ts" smoke >> "$D/sac_smoke.txt" 2>&1; then
    M jobs "$D/jobs_smoke2.json" x "K=$D/sac/smoke.ts" >> "$LOG" 2>&1; M run "$D/res_smoke2.json" "$WK" 2 301961 "$D/jobs_smoke2.json" > "$D/run_smoke2.txt" 2>&1; [ "$(errs "$D/run_smoke2.txt")" = 0 ] && SAC_OK=1
  fi
  echo "rc $rc episodes $ne" >> "$D/sac_smoke.txt"; tail -6 "$D/sac_smoke_train.log" >> "$D/sac_smoke.txt"
fi
note "SMOKE sac ok $SAC_OK ($(tail -8 "$D/sac_smoke.txt" | head -2 | tr '\n' ' ' | cut -c1-200))"; keep

# ---- T: teacher sweeps
ev T T x,e 301961 $TJ; TC=$(choice "$D/pick_T.txt" T); TCS_=$(score "$D/pick_T.txt" T "$TC"); note "TEACHER outer $(tail -3 "$D/pick_T.txt" | tr '\n' ';') score ${TCS_:-} | $(head -3 "$D/pick_T.txt" | cut -c1-150 | tr '\n' ';')"; keep
[ -n "$TC" ] && [ "$TC" != none ] || fin "STOP no outer teacher completes every run"
SC_GO=0; TS_=""
if grep -q W024_CHECK "$D/check_sc.txt" && [ -s "$P20_PT" ] && [ -s "$P20_TS" ]; then
  export MZK_MAP=$SM; TJS=$(M teachers "$D/teach_sc") && { ev Tsc T n,e 301961 $TJS; TS_=$(choice "$D/pick_Tsc.txt" T); TSS_=$(score "$D/pick_Tsc.txt" T "$TS_")
    note "TEACHER shortcut $(tail -3 "$D/pick_Tsc.txt" | tr '\n' ';') score ${TSS_:-} | $(head -3 "$D/pick_Tsc.txt" | cut -c1-150 | tr '\n' ';')"
    [ -n "$TS_" ] && [ "$TS_" != none ] && ! grep -q "TCHOICE $TS_ RELAXED" "$D/pick_Tsc.txt" && SC_GO=$("$PY" -c "print(int(float('${TSS_:-99}') <= float('${TCS_:-0}') - 0.15))"); }
  export MZK_MAP=$OM; keep
else note "TEACHER shortcut skipped (check or W020 S_r8 missing)"; fi
note "ROUTES outer teacher $TC ${TCS_:-} | shortcut teacher ${TS_:-none} ${TSS_:-} | shortcut training $SC_GO (needs a passing shortcut teacher at least 0.15 s faster)"

# ---- S: DAgger on the outer route from R21
SO=""; SOS=99; DRO=""
cfg "$D/teach/$TC.json" "$R21_PT" "$R21_TS" dW 301940000 "{\"${OM}_n\": 0.25, \"${OM}_x\": 0.35, \"${OM}_e\": 0.25, \"$OM\": 0.15}" '{"lat_run": 0.35}' > "$D/cfg_dW.json"
train dW "$D/cfg_dW.json"; DRO=$(students dW S)
if [ -n "$DRO" ]; then
  ev S S x,e 301961,301962 "refR21=$R21_TS" $DRO; SO=$(choice "$D/pick_S.txt" S); [ "$SO" = none ] && SO=""; [ -n "$SO" ] && SOS=$(score "$D/pick_S.txt" S "$SO")
  note "STUDENT outer $(tail -3 "$D/pick_S.txt" | tr '\n' ';') score $SOS | $(grep -E "^S (refR21|${SO:-xx}) " "$D/pick_S.txt" | cut -c1-230 | tr '\n' ';')"
else note "STUDENT outer none (DAgger made no student from round 3 on; see dagger_dW_tail.txt)"; fi
keep

# ---- Ssc: DAgger on the shortcut from W020 S_r8
SS=""; SSS=99; DRS=""
if [ "$SC_GO" = 1 ] && [ "$(left)" -gt 4500 ]; then
  export MZK_MAP=$SM; cfg "$D/teach_sc/$TS_.json" "$P20_PT" "$P20_TS" dWs 301950000 "{\"$SM\": 0.4, \"${SM}_d\": 0.3, \"${SM}_e\": 0.3}" '{"lat_run": 0.35, "p_out": 0.35}' > "$D/cfg_dWs.json"
  train dWs "$D/cfg_dWs.json"; DRS=$(students dWs V)
  if [ -n "$DRS" ]; then
    ev Ssc S n,e 301961,301962 "refR20s=$P20_TS" $DRS; SS=$(choice "$D/pick_Ssc.txt" S); [ "$SS" = none ] && SS=""; [ -n "$SS" ] && SSS=$(score "$D/pick_Ssc.txt" S "$SS")
    note "STUDENT shortcut $(tail -3 "$D/pick_Ssc.txt" | tr '\n' ';') score $SSS | $(grep -E "^S (refR20s|${SS:-xx}) " "$D/pick_Ssc.txt" | cut -c1-230 | tr '\n' ';')"
  else note "STUDENT shortcut none (see dagger_dWs_tail.txt)"; fi
  export MZK_MAP=$OM; keep
else note "STUDENT shortcut skipped (shortcut training $SC_GO, $(left) s left)"; fi

# ---- R: residual SAC on the faster chosen student (R21 with the outer teacher when there is none)
RT=out; BN=${SO:-refR21}; BT=$R21_TS; [ -n "$SO" ] && BT=$(spec "$DRO" "$SO"); TT=$D/teach/$TC.json; RW=x,e
if [ -n "$SS" ] && [ "$("$PY" -c "print(int(float('$SSS') < float('$SOS')))")" = 1 ]; then RT=sc; BN=$SS; BT=$(spec "$DRS" "$SS"); TT=$D/teach_sc/$TS_.json; RW=n,e; fi
RC=""; DRR=""
if [ "$SAC_OK" = 1 ] && [ "$("$PY" -c "print(int($(left) > $SACH * 3600 + 1200))")" = 1 ]; then
  [ $RT = sc ] && export MZK_MAP=$SM
  M vprof "$TT" "$D/sac/vprof.npz" > "$D/sac_setup.txt" 2>&1; M sac_cfg "$D/sac_R.json" "$TPL" "$BT" "$TT" "$D/sac/vprof.npz" "$SACH" >> "$D/sac_setup.txt" 2>&1
  note "SAC start route $RT base $BN ($(tail -1 "$D/sac_setup.txt" | cut -c1-120))"; M sac_train "$D/sac_R.json" "$D/sac/R" > "$D/sac_train.log" 2>&1; note "SAC end rc $?"
  grep '"stat"' "$D/sac/R/train_log.jsonl" 2>/dev/null | "$PY" -c "
import json, sys
for l in sys.stdin:
    s = json.loads(l)['stat']; print(' '.join('%s %s' % (k, s.get(k)) for k in ('t', 'n_tr', 'n_up', 'R', 'v', 'lap', 'crash', 'alpha', 'gpu_mb')))" > "$D/sac_curve.txt" 2>> "$LOG"
  for CK in "$D/sac/R"/ck_[0-9]*m.pt "$D/sac/R/ck_last.pt"; do
    [ -f "$CK" ] || continue; n=$(basename "$CK" .pt); n=K${n#ck_}; n=${n//_/}; M sac_export "$CK" "$D/sac/$n.ts" "route $RT base $BN" >> "$LOG" 2>&1 && DRR="$DRR $n=$D/sac/$n.ts"
  done
  if [ -n "$DRR" ]; then
    ev R R "$RW" 301961,301962 "refBase=$BT" $DRR; RC=$(choice "$D/pick_R.txt" R); [ "$RC" = none ] && RC=""
    note "SAC $(tail -3 "$D/pick_R.txt" | tr '\n' ';') | $(grep -E "^R (refBase|${RC:-xx}) " "$D/pick_R.txt" | cut -c1-230 | tr '\n' ';')"
  else note "SAC no checkpoint exported (see sac_train.log tail in sac_tail.txt)"; fi
  tail -8 "$D/sac_train.log" > "$D/sac_tail.txt"; export MZK_MAP=$OM; keep
else note "SAC skipped (smoke ok $SAC_OK, $(left) s left)"; fi

# ---- TWO: 2-car sets at node speed limit 8 for the final model of each route (report only, not a rule)
if [ $RT = out ] && [ -n "$RC" ]; then F2="$RC=$(spec "$DRR" "$RC")"; elif [ -n "$SO" ]; then F2="$SO=$(spec "$DRO" "$SO")"; else F2=""; fi
if [ -n "$F2" ] && [ "$(left)" -gt 600 ]; then
  M two "$D/jobs_2.json" e "refR21=$R21_TS" "$F2" >> "$LOG" 2>&1 && M run2 "$D/res_2.json" "$WK" 3 301941,301942 "$D/jobs_2.json" > "$D/run_2.txt" 2>&1
  "$PY" - "$D/res_2.json" > "$D/two.txt" 2>> "$LOG" <<'PYEOF'
import json, sys
T = {}
for r in json.load(open(sys.argv[1]))['results']:
    pn, dn, sn = r['label'].split('|'); d = T.setdefault(dn, dict(n=0, bad=0, contact=0)); d['n'] += 1; d['bad'] += r['outcome'] != 'complete'; d['contact'] += bool(r.get('contact'))
for k, d in sorted(T.items()): print('TWO %s runs %d incomplete %d contact %d' % (k, d['n'], d['bad'], d['contact']))
PYEOF
  note "$(tr '\n' ';' < "$D/two.txt")"
fi

# ---- models: the chosen student of each route and the chosen SAC model (simulation only; none is a real-car candidate by this order)
[ -n "$SO" ] && cp "$(spec "$DRO" "$SO")" "$OUTF/models/w024_out_dagger_$SO.ts"; [ -n "$SS" ] && cp "$(spec "$DRS" "$SS")" "$OUTF/models/w024_sc_dagger_$SS.ts"; [ -n "$RC" ] && cp "$(spec "$DRR" "$RC")" "$OUTF/models/w024_${RT}_sac_$RC.ts"
(cd "$OUTF/models" && ls *.ts > /dev/null 2>&1 && sha256sum -- *.ts > SHA256SUMS)
{ for f in T Tsc S Ssc R; do [ -s "$D/pick_$f.txt" ] && { echo "== $f"; grep -E "BEST_|CHOICE" "$D/pick_$f.txt"; grep -E " (ref[A-Za-z0-9]*) " "$D/pick_$f.txt" | cut -c1-120; }; done; } > "$D/summary.txt"
fin "outer teacher $TC ${TCS_:-} student ${SO:-none} $SOS | shortcut teacher ${TS_:-none} ${TSS_:-} student ${SS:-none} $SSS | sac route $RT base $BN choice ${RC:-none} | elapsed $(( $(date +%s) - T0 )) s"
