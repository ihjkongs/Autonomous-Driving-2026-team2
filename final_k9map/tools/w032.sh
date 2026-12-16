#!/usr/bin/env bash
# W032: the residual-SAC models of W028b that meet the "better than A8" rule of the W028b order (alone at node limit 8 on both ramps: pass and at least 0.05 s faster than refA8;
# with another car: OK) are measured at the lower limits of a real-car test.  W028b evaluates at limit 8 only; a real-car test starts at limit 5 and 6.
# Alone, the car's present ramp (acceleration 4, deceleration 7), node limits 6, 5 and 8, four wall sets, the car's motor, with A8 and R21 in the same runs.
# If no W028b model meets the rule, nothing is driven and the job ends at once.  Evaluation only: no training, no deploy change, no model registered.  Lab WSL only.
# User 2026-12-17 03:5x KST: "일단 다 해봐 s3 랑 k0019이거 섞은것도 해본다고 했던거같은데"; 04:1x: "푸는거까지 다 봐야지. ... 알아서자동으로 잘 돌아가게 해줘."
# Rule (fixed before any result): orders/W032_sac_low_limits.md.  Needs exported: RUN PY SRC MZK_MAP MZK_W OUTF WK, env_pkg.sh sourced.  Judge seeds 3099xx are not used.
set -u
RUN=${RUN:?RUN required}; PY=${PY:?PY required}; SRC=${SRC:?SRC required}; OUTF=${OUTF:?OUTF required}; WK=${WK:-4}; NMAX=${NMAX:-3}; BUDGET=${BUDGET:-1500}; WAIT=${WAIT:-21600}
D=$RUN/out/w032; LOG=$RUN/logs/w032.log; mkdir -p "$D" "$RUN/logs" "$OUTF/models"; cd "$SRC" || exit 2
LR=${LR:-$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports}; W8=$LR/W028b_files
IN=$RUN/src/final_k9map; R21_TS=$IN/deploy/models/final_out_R21_Oc5_S_r5.ts; A8_TS=$IN/lab/reports/W030_files/models/w030_cap8_ramp4-7_A8_sim_only.ts
export W24_ACT=car; CAP=8; RAMP=4,7; T0=$(date +%s)
note() { echo "$(date '+%F %T') $*" | tee -a "$OUTF/w032_progress.txt" "$LOG"; }
keep() { cp "$D"/*.txt "$OUTF/" 2>> "$LOG"; for f in "$D"/res_*.json; do [ -s "$f" ] && gzip -c "$f" > "$OUTF/$(basename "$f").gz"; done 2>> "$LOG"; }
fin() { keep; note "W032_END $*"; exit 0; }
left() { echo $(( BUDGET - $(date +%s) + T0 )); }
errs() { grep -o "errors [0-9]*" "$1" | awk '{print $2}' | tail -1; }
sha() { sha256sum "$1" 2> /dev/null | cut -c1-64; }
M() { W24_CAP=$CAP W24_RAMP=$RAMP "$PY" mzK_w024.py "$@"; }
spec() { echo "$DRV" | tr ' ' '\n' | grep "^$1=" | cut -d= -f2-; }
ev() {      # ev TAG CAP : ramp 4/7, walls x e n d, seeds 301987 301988, plants FN FE FC -> res_TAG.json run_TAG.txt pick_TAG.txt
  local t=$1; CAP=$2; RAMP=4,7
  M jobs "$D/jobs_$t.json" x,e,n,d "refR21=$R21_TS" "refA8=$A8_TS" $DRV >> "$LOG" 2>&1 || { note "jobs failed for $t"; return 1; }
  M run "$D/res_$t.json" "$WK" 3 301987,301988 "$D/jobs_$t.json" > "$D/run_$t.txt" 2>&1; [ "$(errs "$D/run_$t.txt")" = 0 ] || note "ERRORS in $t (run_$t.txt)"
  M pick "$D/pick_$t.txt" S "car=$D/res_$t.json" >> "$LOG" 2>&1
}

# ---- wait for the jobs ahead (one job at a time on the lab machine).  SKIP="W031" leaves a job out; an empty file $RUN/logs/GO ends the wait at once.
AHEAD=${AHEAD:-"W028b W031"}
ended() {
  local j f; [ -e "$RUN/logs/GO" ] && return 0
  for j in $AHEAD; do
    case " ${SKIP:-} " in *" $j "*) continue;; esac
    f=$LR/${j}_files/$(echo "$j" | tr 'A-Z' 'a-z')_progress.txt; grep -q "${j}_END" "$f" 2> /dev/null || return 1
  done
}
note "W032 waiting for the END lines of $AHEAD (skip: ${SKIP:-none}; at most $WAIT s)"
while ! ended; do [ $(( $(date +%s) - T0 )) -gt "$WAIT" ] && fin "STOP waited $WAIT s, a job ahead has not ended"; sleep 20; done
sleep "${SETTLE:-30}"; T0=$(date +%s); note "W032 start wk $WK at most $NMAX models budget $BUDGET s"

# ---- which W028b models meet the rule of the W028b order (read from its result files only)
"$PY" - "$W8" > "$D/qualify.txt" 2>> "$LOG" <<'PY'
import os, sys
W = sys.argv[1]
def solo(t):
    o = {}; f = os.path.join(W, 'pick_%s.txt' % t)
    if os.path.isfile(f):
        for l in open(f):
            w = l.split()
            if len(w) > 13 and w[0] == 'S': o[w[1]] = dict(st=w[2], lap=float(w[8]), n=w[10], clr=float(w[12]))
    return o
def two(t):
    o = {}; f = os.path.join(W, 'pick2_%s.txt' % t)
    if os.path.isfile(f):
        for l in open(f):
            if l.startswith('TWO2 '): o[l.split()[1]] = l.rsplit('|', 1)[1].strip()
    return o
a, b, ta, tb = solo('c8a'), solo('c8b'), two('c8a'), two('c8b'); Q = []
miss = [n for n, d in (('pick_c8a.txt', a), ('pick_c8b.txt', b)) if not d] + ([] if ta or tb else ['pick2_c8a.txt and pick2_c8b.txt'])
for k in sorted(set(a) | set(b)):
    if k.startswith('ref'): continue
    x, y, ra, rb = a.get(k), b.get(k), a.get('refA8'), b.get('refA8')
    ga = round(ra['lap'] - x['lap'], 2) if x and ra else None; gb = round(rb['lap'] - y['lap'], 2) if y and rb else None
    alone = bool(x and y and x['st'] == 'pass' and y['st'] == 'pass'); fast = ga is not None and gb is not None and ga >= .05 and gb >= .05
    v = [d[k] for d in (ta, tb) if k in d]; car = bool(v) and all(q == 'OK' for q in v); ok = alone and fast and car
    f = lambda z, g: '%s lap %5.2f complete %s clearance %4.1f cm (refA8 %s)' % (z['st'], z['lap'], z['n'], z['clr'], '%+.2f s' % (0. - g) if g is not None else 'missing') if z else 'not run'
    print('QUAL %-6s | limit 8 ramp 12/9: %s | ramp 4/7: %s | with a car: %s | %s' % (k, f(x, ga), f(y, gb), ' '.join(v) if v else 'not run', 'YES' if ok else 'no'))
    if ok: Q.append((y['lap'], k))
if miss: print('QUALMISSING %s' % ' '.join(miss))
print('QUALIFY %s' % (' '.join(k for _, k in sorted(Q)) if Q else 'none'))
PY
QN=$(awk '$1=="QUALIFY"{$1=""; print}' "$D/qualify.txt" | xargs); note "QUALIFY ${QN:-none} | $(grep -c "^QUAL " "$D/qualify.txt") models read$(grep "^QUALMISSING" "$D/qualify.txt" | sed 's/^QUALMISSING/ | missing:/')"
{ [ -z "$QN" ] || [ "$QN" = none ]; } && fin "no W028b model meets the rule (alone on both ramps at limit 8: pass and 0.05 s faster than refA8; with a car: OK): A8 stays"

# ---- inputs
[ "$(sha "$R21_TS")" = 583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344 ] || fin "STOP R21 model SHA256 differs"
[ "$(sha "$A8_TS")" = c20313727372f25384b56bfb3069ec1243aef15e947ebfe1fb7e33902be7e7fd ] || fin "STOP A8 model SHA256 differs"
CAP=6; M check > "$D/check_out.txt" 2>&1 && grep -q "cap 6 ramp 4/7 act car" "$D/check_out.txt" || fin "STOP check failed (check_out.txt)"
DRV=""; : > "$D/drivers.txt"
for n in $(echo "$QN" | tr ' ' '\n' | head -"$NMAX"); do      # the model files of W028b, checked against the SHA256 W028b recorded
  s=$(awk -v n="$n" '$1==n{print $2}' "$W8/drivers.txt" 2> /dev/null | head -1); f=$(awk -v n="$n" '$1==n{print $3}' "$W8/drivers.txt" 2> /dev/null | head -1)
  if [ -n "$f" ] && [ -s "$f" ] && [ "$(sha "$f")" = "$s" ]; then DRV="$DRV $n=$f"; echo "$n $s $f" >> "$D/drivers.txt"; else note "MODELS: file of $n not found or changed, left out"; fi
done
[ -s "$D/drivers.txt" ] || fin "STOP no model file found for: $QN"
note "MODELS $(awk '{printf "%s ", $1}' "$D/drivers.txt")refA8 refR21"

# ---- alone at ramp 4/7, node speed limit 6, then 5, then 8 (3 plants x 4 wall sets x 2 seeds = 24 runs per model and limit)
for c in 6 5 8; do
  [ "$(left)" -gt 300 ] || { note "ALONE limit $c skipped ($(left) s left)"; continue; }
  ev "L$c" "$c"; note "ALONE limit $c ramp 4/7: $(awk '$1=="S"{printf "%s %s %s %s %s cm;", $2, $3, $9, $11, $13}' "$D/pick_L$c.txt" 2> /dev/null)"; keep
done

# ---- table and the choice
"$PY" - "$D" > "$D/low_table.txt" 2>> "$LOG" <<'PY'
import os, sys
D = sys.argv[1]
def rd(t):
    o = {}; f = os.path.join(D, 'pick_%s.txt' % t)
    if os.path.isfile(f):
        for l in open(f):
            w = l.split()
            if len(w) > 13 and w[0] == 'S': o[w[1]] = dict(st=w[2], lap=float(w[8]), n=w[10], clr=float(w[12]))
    return o
P = {c: rd('L%d' % c) for c in (8, 6, 5)}; ok = []
f = lambda z: '%s lap %5.2f complete %s clearance %4.1f cm' % (z['st'], z['lap'], z['n'], z['clr']) if z else 'not run'
for k in sorted(set().union(*[set(p) for p in P.values()]), key=lambda k: (not k.startswith('ref'), k)):
    r = [P[c].get(k) for c in (8, 6, 5)]; a6 = P[6].get('refA8'); g = round(a6['lap'] - r[1]['lap'], 2) if a6 and r[1] else None
    low = all(z and z['st'] == 'pass' for z in r); v = 'ref' if k.startswith('ref') else ('LOW_OK' if low else 'no')
    print('LOW %-7s | limit 8: %s | limit 6: %s | limit 5: %s | at limit 6 against refA8: %s | %s' % (k, f(r[0]), f(r[1]), f(r[2]), '%+.2f s' % (0. - g) if g is not None else 'missing', v))
    if v == 'LOW_OK' and g is not None and g >= .05: ok.append((r[1]['lap'], k))
print('SACCAR %s' % (min(ok)[1] if ok else 'none'))
PY
keep
for n in $(awk '$1=="LOW" && $NF=="LOW_OK"{print $2}' "$D/low_table.txt"); do f=$(spec "$n"); [ -n "$f" ] && [ -s "$f" ] && cp "$f" "$OUTF/models/w032_ramp4-7_${n}_sim_only.ts"; done
(cd "$OUTF/models" && ls ./*.ts > /dev/null 2>&1 && sha256sum -- *.ts > SHA256SUMS)
fin "$(grep "^SACCAR" "$D/low_table.txt") | $(grep -c "LOW_OK$" "$D/low_table.txt") LOW_OK | elapsed $(( $(date +%s) - T0 )) s"
