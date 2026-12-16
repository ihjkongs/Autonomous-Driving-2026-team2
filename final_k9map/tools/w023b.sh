#!/usr/bin/env bash
# W023b: node acceleration / deceleration combinations and the ERPM gain for R19s, solo simulation only (orders/W023b_accel_decel_gain.md). No training. Lab WSL only.
# Needs exported: RUN PY SRC MZK_MAP OUTF WK, env_pkg.sh sourced.
set -u
OUTF=${OUTF:?OUTF required}; WK=${WK:-4}; [ "${MZK_MAP:-}" = FinalIsland_20261216_out ] || { echo '[STOP] MZK_MAP must be FinalIsland_20261216_out'; exit 2; }
D=$RUN/out/w023b; mkdir -p "$D" "$OUTF"; cd "$SRC" || exit 2
TS=$RUN/src/final_k9map/deploy/models/final_out_R19s_S_r4.ts; SHA=dda54ffa516d2b121661db08ce0bcdae666283a63b6d636c076adeea85a66455
note() { echo "$(date '+%F %T') $*" | tee -a "$OUTF/w023b_progress.txt"; }
fin() { cp "$D"/*.txt "$D"/*.json "$OUTF/" 2> /dev/null; note "W023b_END $*"; exit 0; }
[ "$(sha256sum "$TS" | awk '{print $1}')" = "$SHA" ] || fin "STOP sha256 of R19s differs"
note "W023b start wk $WK"; "$PY" mzK_w023b.py jobs "$D/jobs.json" "$RUN/src/final_k9map/tools/w023b_cond.json" "R19s=$TS" > "$D/jobs.txt" 2>&1 || fin "STOP jobs failed"
"$PY" - "$D/jobs.json" "$D/jobs_t.json" <<'P'
import json, sys
J = json.load(open(sys.argv[1])); json.dump([j for j in J if j['act'] == 'car' and j['acc'] == 4 and j['dec'] == 7 and j['erpm'] == 3350 and j['wall'] == 'e' or j['acc'] == 5 and j['dec'] == 7 and j['erpm'] in (4000, 4400) and j['wall'] == 'e'], open(sys.argv[2], 'w'))      # 9 runs first: an error stops here, not after ten minutes
P
"$PY" mzK_w023b.py run "$D/res_t.json" "$WK" 3 301991 "$D/jobs_t.json" > "$D/run_t.txt" 2>&1; grep -q "errors 0" "$D/run_t.txt" || fin "STOP first runs had errors (see run_t.txt)"
note "FIRST $(tail -1 "$D/run_t.txt")"; "$PY" mzK_w023b.py run "$D/res.json" "$WK" 3 301991,301992 "$D/jobs.json" > "$D/run.txt" 2>&1; note "GRID $(grep -m1 '^done' "$D/run.txt")"
"$PY" mzK_w023b.py table "$D/table.txt" "$D/res.json" > /dev/null 2>> "$D/run.txt"; fin "$(grep FASTEST_SAFE "$D/table.txt" | tr '\n' ';')"
