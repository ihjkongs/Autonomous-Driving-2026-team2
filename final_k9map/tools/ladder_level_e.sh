#!/usr/bin/env bash
# Ladder runner with lead-car spec override (copy of tools/ladder_level.sh SHA256 8373b0ec…0722a8, written on the laptop 2026-12-16
# 09:0x KST for orders/W011e; lab WSL only). Identical to ladder_level.sh except one more env override:
#   OPP_SPEC     JSON for the DAgger lead-car sampler mzK_opp.sample_opp (cfg opp_spec), default {"p_wait": 0.5} = ladder_level.sh
# ladder_level.sh header:
# Ladder runner with overrides (copy of tools/w011_ladder.sh, written on the laptop 2026-12-16 06:46 KST for orders/W011c; lab WSL only).
# Identical to w011_ladder.sh except these env overrides (defaults = W011 behaviour):
#   LADDER_JSON  teacher ladder (default $RUN/out/teach/lad/ladder.json); TEACH_DIR teacher files T_<var>.json (default $RUN/out/teach/lad)
#   SEED0        seed_base = SEED0 + 10000 * level index (default 301400000)
#   TM_SHARE TM_W  DAgger tm_share and TM-episode training weight tm_w (default 0.5 and 1.0)
#   INIT0_PT INIT0_TS INIT0_LABEL  first level only: DAgger init student instead of the state's prev (PREV for the pass rule stays the state's prev)
#   EXTRA0       first level only: JSON list of extra data dirs (same teacher labels), default []
#   OUTF         required (no W011 default)
# Original header:
# W011 teacher-speed ladder (written on the laptop 2026-12-16 for orders/W011; run on the lab WSL only, in the background from W011 step 5).
# Rules are in orders/W011 and tools/ladder.py (fixed before any W011 result). Per level (vmax 6.5 -> 7.0 -> 7.5 -> 8.0):
#   teacher = first passed gate variant of the level whose dev2 2-car check has wall <= 2 (of 36) and stall 0
#   DAgger ROUNDS rounds from the previous passed model (REF at the first level), new teacher labels only, W010 lead-car settings
#   dev: cands -> D1 (cands + REF + PREV) -> choose -> rank_used -> dev2 (top 2 + REF + PREV) -> ladder.py devpick
#   judge: contract -> single judge D1,D2,TM6 -> judge2 (stop lidar) -> gate2 -> ladder.py stage
#   pass -> copy the level to $OUTF/stage_D<v>/ and go up; fail -> stop (the previous passed model stays)
# Needs exported: RUN PY SRC MZK_W MZK_MAP W5C RTS RNAME (W011 step 2) with env_pkg.sh sourced.
set -u
TOOLS=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
OUTF=${OUTF:?OUTF required}
LADDER_JSON=${LADDER_JSON:-$RUN/out/teach/lad/ladder.json}
TEACH_DIR=${TEACH_DIR:-$RUN/out/teach/lad}
SEED0=${SEED0:-301400000}
TM_SHARE=${TM_SHARE:-0.5}
TM_W=${TM_W:-1.0}
INIT0_PT=${INIT0_PT:-}
INIT0_TS=${INIT0_TS:-}
INIT0_LABEL=${INIT0_LABEL:-init0}
EXTRA0=${EXTRA0:-[]}
OPP_SPEC=${OPP_SPEC:-'{"p_wait": 0.5}'}
STOP_AFTER=${STOP_AFTER:-1015}
ROUNDS=${ROUNDS:-6}
WK=${WK:-4}
LD=$RUN/out/ladder
LOG=$RUN/logs/ladder.log
ST=$LD/state.json
mkdir -p "$LD" "$OUTF"
cd "$SRC" || exit 2
GPUFRAC=${GPUFRAC:-$("$PY" -c "import torch; print(round(min(0.9, 2.4e9 / torch.cuda.get_device_properties(0).total_memory), 3))")}
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
note() { echo "$(date '+%F %T') $*" >> "$OUTF/ladder_progress.txt"; say "$*"; }
[ -f "$ST" ] || "$PY" "$TOOLS/ladder.py" init "$ST" "$RUN/out/ref.json" >> "$LOG" 2>&1
LEVELS=$("$PY" -c "import json; print(' '.join(str(l['vmax']) for l in json.load(open('$LADDER_JSON'))['levels']))")
say "LADDER start levels [$LEVELS] rounds $ROUNDS stop_after $STOP_AFTER gpu_frac $GPUFRAC seed0 $SEED0 tm_share $TM_SHARE tm_w $TM_W opp_spec $OPP_SPEC init0 ${INIT0_TS:-state} extra0 $EXTRA0"
k=0
for LV in $LEVELS; do
  k=$((k + 1)); TV_=$(echo "$LV" | tr -d .); NAME=D$TV_; D=$LD/L$TV_; mkdir -p "$D"
  NOW=$(date +%H%M)
  if [ "$((10#$NOW))" -gt "$((10#$STOP_AFTER))" ] || [ -e "$LD/STOP" ]; then note "LADDER_STOP before level $LV (time $NOW or STOP flag)"; break; fi
  TCH=""
  for TV in $("$PY" -c "import json; print(' '.join([l['teachers'] for l in json.load(open('$LADDER_JSON'))['levels'] if abs(l['vmax'] - $LV) < 1e-6][0]))"); do
    "$PY" mzK_opp.py jobs "$D/jobs_t_$TV.json" dev2 K9 PF,TM "T=teacher:$TEACH_DIR/T_$TV.json" STOP=lidar >> "$LOG" 2>&1
    "$PY" mzK_opp.py run "$D/t_$TV.json" "$WK" 3 301941,301942 "$D/jobs_t_$TV.json" > "$D/t_$TV.log" 2>&1
    "$PY" mzK_opp.py gate "$D/t_gate_$TV.json" "$D/t_$TV.json" > "$D/t_gate_$TV.txt" 2>&1
    if "$PY" "$TOOLS/ladder.py" tcheck "$D/t_gate_$TV.json" >> "$LOG" 2>&1; then TCH=$TV; break; fi
  done
  if [ -z "$TCH" ]; then
    "$PY" "$TOOLS/ladder.py" stage "$ST" "$LV" none - - "$D/none" "$D/none" >> "$LOG" 2>&1
    note "STAGE_FAIL $LV no_teacher (no passed gate variant with dev2 wall <= 2 and stall 0)"; break
  fi
  read -r PLAB PTS PPT PLEV <<< "$("$PY" -c "import json; p=json.load(open('$ST'))['prev']; print(p['label'], p['ts'], p['pt'], p['level'])")"
  IPT=$PPT; ITS=$PTS; EXD='[]'; ILAB=$PLAB
  if [ "$k" = 1 ] && [ -n "$INIT0_PT" ]; then IPT=$INIT0_PT; ITS=$INIT0_TS; ILAB=$INIT0_LABEL; fi
  if [ "$k" = 1 ]; then EXD=$EXTRA0; fi
  SUB=dL$TV_
  CFG=$("$PY" - "$TEACH_DIR/T_$TCH.json" "$IPT" "$ITS" "$GPUFRAC" "$SUB" "$((SEED0 + 10000 * k))" "$TM_SHARE" "$TM_W" "$EXD" "$OPP_SPEC" <<'EOF'
import json, sys
t, pt, ts, g, sub, sb, tms, tmw, exd, osp = sys.argv[1:11]
print(json.dumps({"combo": "K9", "upd": 5000, "lr": 0.0001, "bs": 256, "teacher_file": t, "tm_share": float(tms), "tm_w": float(tmw), "limits": [8.0], "laps": 3, "n_ep": 60,
                  "recent_w": 2.0, "p_rand": 0.5, "beta": {"1": 0.5, "2": 0.3, "default": 0.0}, "init": "X9", "init_path": pt, "init_ts": ts,
                  "rounds_used": None, "p_sd": 0.3, "sub": sub, "lon_wide_p": 0.5, "seed_base": int(sb), "workers": 3, "gpu_frac": float(g), "w_tc": 0.0,
                  "devq_seeds": "301801,301802", "min_free_gb": 20, "p_opp": 0.6, "opp_stop": "priv", "follow": {}, "opp_spec": json.loads(osp),
                  "extra_dirs": json.loads(exd)}))
EOF
)
  echo "$CFG" > "$D/cfg.json"
  note "LEVEL $LV teacher $TCH init $ILAB dagger start ($ROUNDS rounds, seed_base $((SEED0 + 10000 * k)), tm_share $TM_SHARE tm_w $TM_W, extra $("$PY" -c "import json, sys; print(len(json.loads(sys.argv[1])))" "$EXD") dirs)"
  "$PY" mzK_dagger.py rounds 1 "$ROUNDS" "$CFG" > "$D/dagger.log" 2>&1
  say "LEVEL $LV dagger end rc $?"
  "$PY" mzK_select.py cands "$MZK_W/$SUB/rounds.json" 4 > "$D/cands.txt" 2>> "$LOG"
  if [ ! -s "$D/cands.txt" ]; then
    "$PY" "$TOOLS/ladder.py" stage "$ST" "$LV" none - - "$D/none" "$D/none" >> "$LOG" 2>&1
    note "STAGE_FAIL $LV no_cands (no round >= 3 completed every quick check: student does not follow $TCH)"; break
  fi
  PREVARG=""; [ "$PLEV" != "None" ] && PREVARG="PREV=$PTS"
  "$PY" mzK_dev.py dev run "$D/d1.jsonl" "$WK" K9 D1 $(cat "$D/cands.txt") "REF=$RTS" $PREVARG > "$D/dev_d1.log" 2>&1
  "$PY" mzK_select.py choose "$D/rank_d1.json" "$W5C/out/dev/osc_limit.json" "$D/d1.jsonl" > "$D/rank_d1.txt" 2>&1
  "$PY" - "$D/rank_d1.json" "$D/rank_used.json" <<'EOF' > "$D/rank_used.txt" 2>&1
import json, sys
r = json.load(open(sys.argv[1])); cap = round(2.5 * r['osc']['x9_hp_rms'], 5)
L = [l for l in r['d1_ranking'] if l.startswith('S_r')]; mode = 'strict'
if not L:
    x = [w for w in r['rows'] if w['label'].startswith('S_r') and w.get('d1_why') and all(s.startswith('hp ') for s in w['d1_why']) and w.get('hp_rms') is not None and w['hp_rms'] <= cap]
    L = [w['label'] for w in sorted(x, key=lambda w: (w['d1_lap'], -int(w['label'].split('_r')[-1])))]
    mode = 'osc_fallback' if L else 'none'
json.dump(dict(r, d1_ranking=L + [l for l in r['d1_ranking'] if not l.startswith('S_r')], mode=mode, hp_fallback_cap=cap), open(sys.argv[2], 'w'), indent=1, ensure_ascii=False)
print('RANK_MODE', mode, 'hp_fallback_cap', cap, L)
EOF
  DRV=$("$PY" -c "import json; r=json.load(open('$D/rank_used.json')); c=dict(l.strip().split('=',1) for l in open('$D/cands.txt') if '=' in l); L=[l for l in r['d1_ranking'] if l.startswith('S_r') and l in c][:2]; print(' '.join(l+'='+c[l] for l in L))")
  if [ -z "$DRV" ]; then
    "$PY" "$TOOLS/ladder.py" stage "$ST" "$LV" none - - "$D/none" "$D/none" >> "$LOG" 2>&1
    note "STAGE_FAIL $LV no_d1_candidate ($(cat "$D/rank_used.txt" | tail -1))"; break
  fi
  "$PY" mzK_opp.py jobs "$D/jobs_dev2.json" dev2 K9 PF,TM $DRV "REF=$RTS" $PREVARG STOP=lidar >> "$LOG" 2>&1
  "$PY" mzK_opp.py run "$D/dev2.json" "$WK" 3 301941,301942 "$D/jobs_dev2.json" > "$D/dev2.log" 2>&1
  "$PY" mzK_opp.py gate "$D/dev2_gate.json" "$D/dev2.json" "$D/rank_used.json" > "$D/dev2_gate.txt" 2>&1
  "$PY" "$TOOLS/ladder.py" devpick "$D/rank_used.json" "$D/dev2_gate.json" "$D/cands.txt" > "$D/pick.txt" 2>&1
  SL=$(awk '$1=="SPICK" && $2!="none"{print $2}' "$D/pick.txt"); SX=$(awk '$1=="SPICK" && $2!="none"{print $3}' "$D/pick.txt")
  if [ -z "$SX" ]; then
    "$PY" "$TOOLS/ladder.py" stage "$ST" "$LV" none - - "$D/none" "$D/none" >> "$LOG" 2>&1
    note "STAGE_FAIL $LV no_dev_pick ($(grep -c '^CAND' "$D/pick.txt") candidates, none with dev2 wall 0, done >= REF and D1 faster than $PLAB)"; break
  fi
  SPT=$MZK_W/$SUB/students/${SL}.pt
  mkdir -p "$D/judge"
  sha256sum "$SX" > "$D/judge/target_sha256.txt"
  env -u MZK_MAP "$PY" hj_contract99da.py "$D/judge/contract.json" K9 "$SX" > "$D/contract.txt" 2>&1
  if "$PY" -c "import json, sys; R=json.load(open('$D/judge/contract.json')); sys.exit(0 if R and all(r.get('ok') for r in R) else 1)" 2>> "$LOG"; then
    say "LEVEL $LV judge $NAME=$SL start"
    "$PY" mzK_dev.py judge run "$D/judge/judge.jsonl" "$WK" K9 D1,D2,TM6 "$NAME=$SX" > "$D/judge.log" 2>&1
    "$PY" mzK_select.py judge "$D/judge/judge.json" "$W5C/out/dev/osc_limit.json" "$D/judge/judge.jsonl" > "$D/judge.txt" 2>&1
    "$PY" mzK_opp.py jobs "$D/jobs_j2.json" judge2 K9 PF,TM "$NAME=$SX" STOP=lidar >> "$LOG" 2>&1
    "$PY" mzK_opp.py run "$D/j2.json" "$WK" 3 309941,309942 "$D/jobs_j2.json" > "$D/judge2.log" 2>&1
    "$PY" mzK_opp.py gate2 "$D/g2.json" "$D/j2.json" > "$D/gate2.txt" 2>&1
  else
    echo CONTRACT_FAIL >> "$D/contract.txt"
  fi
  "$PY" "$TOOLS/ladder.py" stage "$ST" "$LV" "$NAME" "$SX" "$SPT" "$D/judge/judge.json" "$D/g2.json" > "$D/stage.txt" 2>&1
  S=$OUTF/stage_$NAME; mkdir -p "$S"
  cp "$D/cfg.json" "$D/cands.txt" "$D/rank_d1.txt" "$D/rank_used.txt" "$D/dev2_gate.txt" "$D/pick.txt" "$D/stage.txt" "$D/contract.txt" "$MZK_W/$SUB/rounds.json" "$S/" 2>> "$LOG"
  cp "$D"/t_gate_*.txt "$S/" 2>> "$LOG"
  cp "$D/judge.txt" "$D/gate2.txt" "$D/judge/judge.json" "$D/g2.json" "$D/judge/target_sha256.txt" "$S/" 2>> "$LOG"
  grep "\[mzK/$SUB\]" "$MZK_W/progress.log" > "$S/progress_$SUB.log" 2>> "$LOG"
  if grep -q '^STAGE_PASS' "$D/stage.txt"; then
    mkdir -p "$S/models"; cp "$SX" "$S/models/final_out_${NAME}_${SL}.ts"
    (cd "$S/models" && sha256sum -- *.ts > SHA256SUMS)
    note "STAGE_PASS $LV $NAME $SL $(awk '{print $1}' "$S/models/SHA256SUMS" | head -1) $(grep -o '"d1_lap": [0-9.]*' "$D/stage.txt" | head -1) teacher $TCH"
  else
    note "STAGE_FAIL $LV $NAME $SL $(grep -o '"why": \[[^]]*\]' "$D/stage.txt" | head -1)"; break
  fi
done
"$PY" "$TOOLS/ladder.py" final "$ST" > "$RUN/logs/deploy.txt" 2>&1
cp "$ST" "$RUN/logs/deploy.txt" "$OUTF/" 2>> "$LOG"
note "LADDER_END $(tail -1 "$RUN/logs/deploy.txt")"
