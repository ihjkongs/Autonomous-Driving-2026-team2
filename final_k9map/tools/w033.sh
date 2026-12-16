#!/usr/bin/env bash
# W033: the node speed limit 8.9 at the car's present ramp (acceleration 4, deceleration 7) on all four wall sets, for the residual-SAC models of W028b that W032 drove
# (the models that met the "better than A8" rule).  W028b measures limit 8.9 at ramp 12/9 only and W031 measures ramp 4/7 for A8 S6 A5 B8 only, so without this job the
# best SAC model has no number for "limit 8.9 at the car's ramp".  Same simulator setting as W031 (mzK_w026, v_max 12, the car's motor), A8 and R21 in the same runs.
# If W032 drove no model (no W028b model met the rule), nothing is driven and the job ends at once.
# Evaluation only: no training, no deploy change, no model registered.  Lab WSL only.  Runs after W032.
# User 2026-12-17 04:1x KST: "푸는거까지 다 봐야지. 나 이제 자리 비울거야 8시까지. 알아서자동으로 잘 돌아가게 해줘."
# Rule (fixed before any result): orders/W033_sac_cap89_ramp47.md.  Needs exported: RUN PY SRC MZK_MAP MZK_W OUTF WK, env_pkg.sh sourced.  Judge seeds 3099xx are not used.
set -u
RUN=${RUN:?RUN required}; PY=${PY:?PY required}; SRC=${SRC:?SRC required}; OUTF=${OUTF:?OUTF required}; WK=${WK:-4}; NMAX=${NMAX:-3}; BUDGET=${BUDGET:-1200}; WAIT=${WAIT:-21600}
D=$RUN/out/w033; LOG=$RUN/logs/w033.log; mkdir -p "$D" "$RUN/logs" "$OUTF"; cd "$SRC" || exit 2
LR=${LR:-$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports}; W2=$LR/W032_files
IN=$RUN/src/final_k9map; R21_TS=$IN/deploy/models/final_out_R21_Oc5_S_r5.ts; A8_TS=$IN/lab/reports/W030_files/models/w030_cap8_ramp4-7_A8_sim_only.ts
export W24_ACT=car; CAP=8; RAMP=4,7; T0=$(date +%s)
note() { echo "$(date '+%F %T') $*" | tee -a "$OUTF/w033_progress.txt" "$LOG"; }
keep() { cp "$D"/*.txt "$OUTF/" 2>> "$LOG"; for f in "$D"/res_*.json; do [ -s "$f" ] && gzip -c "$f" > "$OUTF/$(basename "$f").gz"; done 2>> "$LOG"; }
fin() { keep; note "W033_END $*"; exit 0; }
left() { echo $(( BUDGET - $(date +%s) + T0 )); }
errs() { grep -o "errors [0-9]*" "$1" | awk '{print $2}' | tail -1; }
sha() { sha256sum "$1" 2> /dev/null | cut -c1-64; }
M() { W26_VMAX=12 W24_CAP=$CAP W24_RAMP=$RAMP "$PY" mzK_w026.py "$@"; }
ev() {      # ev TAG CAP NAME=SPEC ... : ramp 4/7, the car's motor, v_max 12, walls x e n d, seeds 301989 301990 -> res_TAG.json run_TAG.txt pick_TAG.txt and a PEAK line
  local t=$1; CAP=$2; shift 2
  M jobs "$D/jobs_$t.json" x,e,n,d "$@" >> "$LOG" 2>&1 || { note "jobs failed for $t"; return 1; }
  M run "$D/res_$t.json" "$WK" 3 301989,301990 "$D/jobs_$t.json" > "$D/run_$t.txt" 2>&1; [ "$(errs "$D/run_$t.txt")" = 0 ] || note "ERRORS in $t (run_$t.txt)"
  M pick "$D/pick_$t.txt" S "car=$D/res_$t.json" >> "$LOG" 2>&1
  "$PY" - "$D/res_$t.json" "$t" >> "$D/peak_speed.txt" 2>> "$LOG" <<'PY'
import json, sys
import numpy as np
p = np.array([r['peak_speed'] for r in json.load(open(sys.argv[1]))['results'] if r.get('peak_speed') is not None])
print('PEAK %s runs %d peak ground speed min %.2f median %.2f max %.2f share above 7.70 %.2f' % (sys.argv[2], len(p), p.min(), np.median(p), p.max(), (p > 7.70).mean()))
PY
}

# ---- wait for the job ahead (one job at a time on the lab machine; W032 itself waits for W028b and W031).  An empty file $RUN/logs/GO ends the wait at once.
AHEAD=${AHEAD:-"W032"}
ended() {
  local j f; [ -e "$RUN/logs/GO" ] && return 0
  for j in $AHEAD; do
    case " ${SKIP:-} " in *" $j "*) continue;; esac
    f=$LR/${j}_files/$(echo "$j" | tr 'A-Z' 'a-z')_progress.txt; grep -q "${j}_END" "$f" 2> /dev/null || return 1
  done
}
note "W033 waiting for the END lines of $AHEAD (skip: ${SKIP:-none}; at most $WAIT s)"
while ! ended; do [ $(( $(date +%s) - T0 )) -gt "$WAIT" ] && fin "STOP waited $WAIT s, a job ahead has not ended"; sleep 20; done
sleep "${SETTLE:-30}"; T0=$(date +%s); note "W033 start wk $WK at most $NMAX models budget $BUDGET s"

# ---- the models W032 drove (its drivers.txt: NAME SHA256 FILE).  No such file or no line = no W028b model met the rule: nothing to drive.
[ -s "$W2/drivers.txt" ] || fin "no model in W032 drivers.txt (no W028b model met the rule, or W032 stopped before it): nothing driven"
[ "$(sha "$R21_TS")" = 583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344 ] || fin "STOP R21 model SHA256 differs"
[ "$(sha "$A8_TS")" = c20313727372f25384b56bfb3069ec1243aef15e947ebfe1fb7e33902be7e7fd ] || fin "STOP A8 model SHA256 differs"
DRV=""; : > "$D/drivers.txt"
while read -r n s f _; do
  [ -n "${n:-}" ] || continue; [ "$(wc -l < "$D/drivers.txt")" -lt "$NMAX" ] || break
  case "$n" in ref*) continue;; esac
  if [ -n "${f:-}" ] && [ -s "$f" ] && [ "$(sha "$f")" = "$s" ]; then DRV="$DRV $n=$f"; echo "$n $s $f" >> "$D/drivers.txt"; else note "MODELS: file of $n not found or changed, left out"; fi
done < "$W2/drivers.txt"
[ -s "$D/drivers.txt" ] || fin "STOP no model file found for the models of W032 drivers.txt"
CAP=8.9; M check > "$D/check_out.txt" 2>&1 && grep -q "request of 3: 3.00 (package 0.00) | cap 8.9" "$D/check_out.txt" || fin "STOP check failed (check_out.txt)"
note "MODELS $(awk '{printf "%s ", $1}' "$D/drivers.txt")refA8 refR21"; : > "$D/peak_speed.txt"

# ---- alone at node limit 8 and 8.9, ramp 4/7, the four wall sets (3 plants x 4 wall sets x 2 seeds = 24 runs per model and limit)
for c in 8 8.9; do
  t=c${c/./}_r4-7
  [ "$(left)" -gt 300 ] || { note "ALONE limit $c skipped ($(left) s left)"; continue; }
  ev "$t" "$c" "refR21=$R21_TS" "refA8=$A8_TS" $DRV; note "ALONE limit $c ramp 4/7: $(awk '$1=="S"{printf "%s %s %s %s %s cm;", $2, $3, $9, $11, $13}' "$D/pick_$t.txt" 2> /dev/null) | $(grep "PEAK $t " "$D/peak_speed.txt" | cut -c1-110)"; keep
done

# ---- gain of the higher limit per model, and one UNLOCK5 line per SAC model
"$PY" - "$D" > "$D/gain.txt" 2>> "$LOG" <<'PY'
import os, sys
D = sys.argv[1]
def rd(t):
    o = {}; f = os.path.join(D, 'pick_%s.txt' % t)
    if os.path.isfile(f):
        for l in open(f):
            w = l.split()
            if len(w) > 13 and w[0] == 'S': o[w[1]] = dict(st=w[2], lap=float(w[8]), n=w[10], clr=float(w[12]))
    return o
a, b = rd('c8_r4-7'), rd('c89_r4-7')
if not a or not b: print('GAIN5 not run'); print('UNLOCK5CHOICE not_run'); sys.exit(0)
ok = []
for k in sorted(b, key=lambda k: (b[k]['st'] != 'pass', b[k]['lap'])):
    x, y = a.get(k), b[k]; g = round(x['lap'] - y['lap'], 2) if x else None
    print('GAIN5 %-9s | limit 8: %s lap %5.2f complete %s clearance %4.1f cm | limit 8.9: %s lap %5.2f complete %s clearance %4.1f cm | gain %s' % (
        k, x['st'] if x else '-', x['lap'] if x else 99., x['n'] if x else '-', x['clr'] if x else 0., y['st'], y['lap'], y['n'], y['clr'], '%+.2f s' % (g + 0.) if g is not None else 'missing'))
    if k.startswith('ref'): continue
    yes = bool(x) and x['st'] == 'pass' and y['st'] == 'pass' and g >= .10
    print('UNLOCK5 %s %s | limit 8 %s, limit 8.9 %s, gain %s (YES = passes at both limits and the gain is at least 0.10 s)' % (
        k, 'YES' if yes else 'NO', x['st'] if x else '-', y['st'], '%+.2f s' % (g + 0.) if g is not None else 'missing'))
    if yes: ok.append((y['lap'], k))
ra = b.get('refA8')
print('UNLOCK5CHOICE %s' % ('%s lap %.2f (refA8 at limit 8.9: %s)' % (min(ok)[1], min(ok)[0], '%s lap %.2f' % (ra['st'], ra['lap']) if ra else 'missing') if ok else 'none'))
PY
note "GAIN $(grep "^UNLOCK5" "$D/gain.txt" | cut -c1-70 | tr '\n' ';')"; keep
fin "$(grep "^UNLOCK5CHOICE" "$D/gain.txt" | cut -c1-80) | elapsed $(( $(date +%s) - T0 )) s"
