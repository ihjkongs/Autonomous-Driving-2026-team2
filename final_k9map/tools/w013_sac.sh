#!/usr/bin/env bash
# W013 R1: single-car residual SAC (K9 99d recipe, hj_sac99da unchanged) on top of the ladder's last passed model, then the SAME dev/judge
# steps and pass rule as one W011 ladder level (tools/ladder.py devpick + stage). Written on the laptop 2026-12-16 for orders/W013; lab WSL only.
#   train  : hj_sac99da.py train $RUN/out/sac/R1.json $RUN/out/sac/R1   (cfg from W013 step 2; checkpoints ck_0020m, ck_0040m, ck_last)
#   export : each checkpoint -> TS labelled S_r<minutes> (ck_0020m -> S_r20; ck_last -> minutes since cfg.json was written, skipped when it
#            repeats a checkpoint label), so ladder.py and the rank_used code take them unchanged
#   dev    : D1 (cands + REF + PREV=base) -> choose -> rank_used (osc fallback 2.5 x X9) -> dev2 (top 2 + REF + PREV) -> ladder.py devpick
#   judge  : contract -> single judge D1,D2,TM6 -> judge2 (stop lidar) -> gate2 -> ladder.py stage (state copied from the ladder; PREV = base)
#   pass   -> $OUTF/stage_R1/models/final_out_R1_<S_rN>.ts + SHA256SUMS; fail -> the ladder model stays
# Needs exported: RUN PY SRC MZK_MAP W5C RTS OUTF (W013 step 2) with env_pkg.sh sourced; $RUN/out/base.json and $RUN/out/sac/R1.json.
set -u
TOOLS=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
WK=${WK:-4}
NAME=R1
D=$RUN/out/r1
LOG=$RUN/logs/r1.log
ST=$RUN/out/state.json
S=$RUN/out/sac/R1
mkdir -p "$D" "$OUTF" "$RUN/out/sac/ts"
cd "$SRC" || exit 2
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
note() { echo "$(date '+%F %T') $*" >> "$OUTF/r1_progress.txt"; say "$*"; }
read -r PLAB PTS PPT PLEV <<< "$("$PY" -c "import json; p=json.load(open('$ST'))['prev']; print(p['label'], p['ts'], p['pt'], p['level'])")"
note "R1 start base $PLAB ($PTS) train $(date +%H:%M)"
"$PY" hj_sac99da.py train "$RUN/out/sac/R1.json" "$S" > "$RUN/logs/sac_train.log" 2>&1
say "R1 train end rc $?"
: > "$D/cands.txt"
for CK in "$S"/ck_[0-9]*m.pt "$S/ck_last.pt"; do
  [ -f "$CK" ] || continue
  if [ "$(basename "$CK")" = ck_last.pt ]; then
    M=$("$PY" -c "import os; print(int(round((os.path.getmtime('$CK') - os.path.getmtime('$S/cfg.json')) / 60.)))")
  else
    M=$(basename "$CK" | sed 's/^ck_0*\([0-9]*\)m\.pt$/\1/')
  fi
  L=S_r$M
  grep -q "^$L=" "$D/cands.txt" && continue
  if "$PY" hj_sac99da.py export "$CK" "$RUN/out/sac/ts/$L.ts" "W013 R1 $(basename "$CK")" >> "$LOG" 2>&1; then
    echo "$L=$RUN/out/sac/ts/$L.ts" >> "$D/cands.txt"
  fi
done
note "R1 exported $(tr '\n' ' ' < "$D/cands.txt")"
if [ ! -s "$D/cands.txt" ]; then
  note "STAGE_FAIL R1 no_export (no checkpoint exported)"; "$PY" "$TOOLS/ladder.py" final "$ST" > "$RUN/logs/deploy.txt" 2>&1; cp "$ST" "$RUN/logs/deploy.txt" "$OUTF/"; note "R1_END $(tail -1 "$RUN/logs/deploy.txt")"; exit 0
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
  "$PY" "$TOOLS/ladder.py" stage "$ST" R1 none - - "$D/none" "$D/none" >> "$LOG" 2>&1
  note "STAGE_FAIL R1 no_d1_candidate ($(tail -1 "$D/rank_used.txt"))"
else
  "$PY" mzK_opp.py jobs "$D/jobs_dev2.json" dev2 K9 PF,TM $DRV "REF=$RTS" $PREVARG STOP=lidar >> "$LOG" 2>&1
  "$PY" mzK_opp.py run "$D/dev2.json" "$WK" 3 301941,301942 "$D/jobs_dev2.json" > "$D/dev2.log" 2>&1
  "$PY" mzK_opp.py gate "$D/dev2_gate.json" "$D/dev2.json" "$D/rank_used.json" > "$D/dev2_gate.txt" 2>&1
  "$PY" "$TOOLS/ladder.py" devpick "$D/rank_used.json" "$D/dev2_gate.json" "$D/cands.txt" > "$D/pick.txt" 2>&1
  SL=$(awk '$1=="SPICK" && $2!="none"{print $2}' "$D/pick.txt"); SX=$(awk '$1=="SPICK" && $2!="none"{print $3}' "$D/pick.txt")
  if [ -z "$SX" ]; then
    "$PY" "$TOOLS/ladder.py" stage "$ST" R1 none - - "$D/none" "$D/none" >> "$LOG" 2>&1
    note "STAGE_FAIL R1 no_dev_pick ($(grep -c '^CAND' "$D/pick.txt") candidates, none with dev2 wall 0, done >= REF and D1 faster than $PLAB)"
  else
    mkdir -p "$D/judge"
    sha256sum "$SX" > "$D/judge/target_sha256.txt"
    env -u MZK_MAP "$PY" hj_contract99da.py "$D/judge/contract.json" K9 "$SX" > "$D/contract.txt" 2>&1
    if "$PY" -c "import json, sys; R=json.load(open('$D/judge/contract.json')); sys.exit(0 if R and all(r.get('ok') for r in R) else 1)" 2>> "$LOG"; then
      say "R1 judge $NAME=$SL start"
      "$PY" mzK_dev.py judge run "$D/judge/judge.jsonl" "$WK" K9 D1,D2,TM6 "$NAME=$SX" > "$D/judge.log" 2>&1
      "$PY" mzK_select.py judge "$D/judge/judge.json" "$W5C/out/dev/osc_limit.json" "$D/judge/judge.jsonl" > "$D/judge.txt" 2>&1
      "$PY" mzK_opp.py jobs "$D/jobs_j2.json" judge2 K9 PF,TM "$NAME=$SX" STOP=lidar >> "$LOG" 2>&1
      "$PY" mzK_opp.py run "$D/j2.json" "$WK" 3 309941,309942 "$D/jobs_j2.json" > "$D/judge2.log" 2>&1
      "$PY" mzK_opp.py gate2 "$D/g2.json" "$D/j2.json" > "$D/gate2.txt" 2>&1
    else
      echo CONTRACT_FAIL >> "$D/contract.txt"
    fi
    "$PY" "$TOOLS/ladder.py" stage "$ST" R1 "$NAME" "$SX" - "$D/judge/judge.json" "$D/g2.json" > "$D/stage.txt" 2>&1
    O=$OUTF/stage_$NAME; mkdir -p "$O"
    cp "$D/cands.txt" "$D/rank_d1.txt" "$D/rank_used.txt" "$D/dev2_gate.txt" "$D/pick.txt" "$D/stage.txt" "$D/contract.txt" "$O/" 2>> "$LOG"
    cp "$D/judge.txt" "$D/gate2.txt" "$D/judge/judge.json" "$D/g2.json" "$D/judge/target_sha256.txt" "$O/" 2>> "$LOG"
    if grep -q '^STAGE_PASS' "$D/stage.txt"; then
      mkdir -p "$O/models"; cp "$SX" "$O/models/final_out_${NAME}_${SL}.ts"
      (cd "$O/models" && sha256sum -- *.ts > SHA256SUMS)
      note "STAGE_PASS R1 $NAME $SL $(awk '{print $1}' "$O/models/SHA256SUMS" | head -1) $(grep -o '"d1_lap": [0-9.]*' "$D/stage.txt" | head -1) base $PLAB"
    else
      note "STAGE_FAIL R1 $NAME $SL $(grep -o '"why": \[[^]]*\]' "$D/stage.txt" | head -1)"
    fi
  fi
fi
"$PY" "$TOOLS/ladder.py" final "$ST" > "$RUN/logs/deploy.txt" 2>&1
cp "$ST" "$RUN/logs/deploy.txt" "$OUTF/" 2>> "$LOG"
note "R1_END $(tail -1 "$RUN/logs/deploy.txt")"
