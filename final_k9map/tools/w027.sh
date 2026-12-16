#!/usr/bin/env bash
# W027: which fast W024-line model also drives cleanly with another car, at the node limits the car has NOW (speed limit 8)?  Evaluation only: no training, no deploy change.
# Why: W024's residual-SAC model K0019m is the fastest alone (10.29 s) but touches the other car in 41 of 60 two-car runs (R21: 12 of 60).  The race has another car on the track.
# Tool = overlay mzK_w024.py (unchanged).  Drivers = the five fastest models that PASS alone in W025 condition A (ramp 12/9) and B (ramp 4/7), plus R21 and R19s.
# Rule (fixed before any result): orders/W027_two_car_cap8.md.  Needs exported: RUN PY SRC MZK_MAP MZK_W OUTF WK, env_pkg.sh sourced.  Judge seeds 3099xx are not used.
set -u
RUN=${RUN:?RUN required}; PY=${PY:?PY required}; SRC=${SRC:?SRC required}; OUTF=${OUTF:?OUTF required}; WK=${WK:-4}; NTOP=${NTOP:-5}; BUDGET=${BUDGET:-3000}; WAIT=${WAIT:-18000}
D=$RUN/out/w027; LOG=$RUN/logs/w027.log; mkdir -p "$D" "$RUN/logs" "$OUTF/models"; cd "$SRC" || exit 2
LR=${LR:-$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports}; W5=$LR/W025_files; W6=$LR/W026_files
IN=$RUN/src/final_k9map; R21_TS=$IN/deploy/models/final_out_R21_Oc5_S_r5.ts; R19_TS=$IN/deploy/models/final_out_R19s_S_r4.ts
export W24_ACT=car; RAMP=12,9; T0=$(date +%s)
note() { echo "$(date '+%F %T') $*" | tee -a "$OUTF/w027_progress.txt" "$LOG"; }
keep() { cp "$D"/*.txt "$OUTF/" 2>> "$LOG"; for f in "$D"/res_*.json; do [ -s "$f" ] && gzip -c "$f" > "$OUTF/$(basename "$f").gz"; done 2>> "$LOG"; }
fin() { keep; note "W027_END $*"; exit 0; }
left() { echo $(( BUDGET - $(date +%s) + T0 )); }
late() { [ $(( $(date +%s) - T0 )) -gt "$WAIT" ]; }
M() { W24_CAP=8 W24_RAMP=$RAMP "$PY" mzK_w024.py "$@"; }

# ---- wait for W025 (its results are the input).  If the W026 script is already running or waiting, let it finish first: one job at a time on the lab machine.
note "W027 waiting for W025_END (at most $WAIT s)"
while ! grep -q "W025_END" "$W5/w025_progress.txt" 2> /dev/null; do late && fin "STOP waited $WAIT s, W025 has not ended"; sleep 20; done
sleep "${SETTLE:-60}"
if [ -s "$W6/w026_progress.txt" ] && ! grep -q "W026_END" "$W6/w026_progress.txt"; then
  note "W027 waiting for W026_END (the W026 script is already there)"; while ! grep -q "W026_END" "$W6/w026_progress.txt" 2> /dev/null; do late && fin "STOP waited $WAIT s, W026 has not ended"; sleep 20; done
fi
T0=$(date +%s); note "W027 start wk $WK top $NTOP budget $BUDGET s"
[ "$(sha256sum "$R21_TS" | cut -c1-64)" = 583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344 ] && [ "$(sha256sum "$R19_TS" | cut -c1-64)" = dda54ffa516d2b121661db08ce0bcdae666283a63b6d636c076adeea85a66455 ] || fin "STOP reference model SHA256 differs"
[ -s "$W5/drivers.txt" ] && [ -s "$W5/pick_A.txt" ] && [ -s "$W5/pick_B.txt" ] || fin "STOP W025 results missing ($W5: drivers.txt pick_A.txt pick_B.txt)"
M check > "$D/check_out.txt" 2>&1 || fin "STOP check failed (check_out.txt)"

top() { awk '$1=="S" && $3=="pass" && $2!~/^ref/ {print $9, $2}' "$1" | sort -n | head -"$NTOP" | awk '{print $2}'; }      # top PICKFILE : the fastest models that pass alone
file() {      # file NAME : the model file W025 used, checked against the SHA256 W025 recorded
  local s f; s=$(awk -v n="$1" '$1==n{print $2}' "$W5/drivers.txt" | head -1); f=$(awk -v n="$1" '$1==n{print $3}' "$W5/drivers.txt" | head -1)
  [ -n "$f" ] && [ -s "$f" ] && [ "$(sha256sum "$f" | cut -c1-64)" = "$s" ] && echo "$f"
}
two() {      # two TAG RAMP PICKFILE : 2-car sets at node speed limit 8 for the top models of that condition -> res_2TAG.json pick2_TAG.txt
  local t=$1 p=$3 n f dr=""; RAMP=$2
  for n in $(top "$p"); do f=$(file "$n"); [ -n "$f" ] && dr="$dr $n=$f" || note "model file of $n not found or changed: left out"; done
  [ -n "$dr" ] || { note "TWO $t: no model passes alone in W025 ($(basename "$p")): only the references are run"; }
  M two "$D/jobs_2$t.json" e "refR21=$R21_TS" "refR19s=$R19_TS" $dr >> "$LOG" 2>&1 || { note "TWO $t: jobs failed"; return 1; }
  M run2 "$D/res_2$t.json" "$WK" 3 301943,301944 "$D/jobs_2$t.json" > "$D/run_2$t.txt" 2>&1
  "$PY" - "$D/res_2$t.json" "$p" > "$D/pick2_$t.txt" 2>> "$LOG" <<'PY'
import collections, json, re, sys
lap = {}
for l in open(sys.argv[2]):
    w = l.split()
    if len(w) > 13 and w[0] == 'S': lap[w[1]] = (float(w[8]), float(w[12]), w[2])
T = collections.defaultdict(lambda: dict(n=0, bad=0, fam=collections.defaultdict(lambda: [0, 0])))
for r in json.load(open(sys.argv[1]))['results']:
    pn, dn, sn = r['label'].split('|'); dn = dn.split('@')[0]; bad = r['outcome'] != 'complete'; f = re.match('[a-z]+', sn).group(0); f = {'o': 'offset', 'pp': 'online', 'sg': 'stopgo', 'w': 'standing'}.get(f, f)
    d = T[dn]; d['n'] += 1; d['bad'] += bad; d['fam'][f][0] += bad; d['fam'][f][1] += 1
ref = T['refR21']['bad'] if 'refR21' in T else None; ok = []
for k, d in sorted(T.items(), key=lambda x: lap.get(x[0], (99.,))[0]):
    good = ref is not None and d['bad'] <= ref
    if good and not k.startswith('ref') and k in lap: ok.append((lap[k][0], k))
    print('TWO2 %-9s alone lap %5.2f clearance %4.1f cm | with a car: not complete %d/%d (%s) | %s' % (k, lap.get(k, (99., 0.))[0], lap.get(k, (99., 0.))[1], d['bad'], d['n'], ' '.join('%s %d/%d' % (f, v[0], v[1]) for f, v in sorted(d['fam'].items())), 'ref' if k.startswith('ref') else ('OK' if good else 'NO')))
print('TWOCHOICE %s' % (min(ok)[1] if ok else 'none'))
PY
}
C=""
two A 12,9 "$W5/pick_A.txt"; CA=$(awk '$1=="TWOCHOICE"{print $2}' "$D/pick2_A.txt" 2> /dev/null); note "TWO A cap 8 ramp 12/9: TWOCHOICE ${CA:-none} | $(cut -c1-150 "$D/pick2_A.txt" 2> /dev/null | grep -v TWOCHOICE | tr '\n' ';')"; keep
if [ "$(left)" -gt 600 ]; then two B 4,7 "$W5/pick_B.txt"; CB=$(awk '$1=="TWOCHOICE"{print $2}' "$D/pick2_B.txt" 2> /dev/null); note "TWO B cap 8 ramp 4/7: TWOCHOICE ${CB:-none} | $(cut -c1-150 "$D/pick2_B.txt" 2> /dev/null | grep -v TWOCHOICE | tr '\n' ';')"; keep
else CB=""; note "TWO B skipped ($(left) s left)"; fi
[ -n "${CA:-}" ] && [ "$CA" != none ] && cp "$(file "$CA")" "$OUTF/models/w027_cap8_ramp12-9_${CA}_sim_only.ts"
[ -n "${CB:-}" ] && [ "$CB" != none ] && cp "$(file "$CB")" "$OUTF/models/w027_cap8_ramp4-7_${CB}_sim_only.ts"
(cd "$OUTF/models" && ls ./*.ts > /dev/null 2>&1 && sha256sum -- *.ts > SHA256SUMS)
fin "A ${CA:-none} | B ${CB:-none} | elapsed $(( $(date +%s) - T0 )) s"
