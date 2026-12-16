#!/usr/bin/env bash
# W031: the node speed limit 8.9 at the car's present ramp (acceleration 4, deceleration 7) on all four wall sets.  W029 measured this ramp on two wall sets only (x e), and three
# times a choice made on two wall sets failed on four (S3, B4, U2).  Drivers: the three models W030 marked CAR_OK (A8 = the proposed real-car test model, S6, A5), B8 (the
# UNLOCKCHOICE of W029 at ramp 4/7) and R21 as the reference.  Simulator without its own 8 m/s limit (mzK_w026, v_max 12), the car's motor only.
# Evaluation only: no training, no deploy change, no model registered.  Lab WSL only.  Runs after W028b.
# User 2026-12-17 04:1x KST: "푸는거까지 다 봐야지. 나 이제 자리 비울거야 8시까지. 알아서자동으로 잘 돌아가게 해줘."
# Rule (fixed before any result): orders/W031_cap89_ramp47_four_walls.md.  Needs exported: RUN PY SRC MZK_MAP MZK_W OUTF WK, env_pkg.sh sourced.  Judge seeds 3099xx are not used.
set -u
RUN=${RUN:?RUN required}; PY=${PY:?PY required}; SRC=${SRC:?SRC required}; OUTF=${OUTF:?OUTF required}; WK=${WK:-4}; BUDGET=${BUDGET:-1200}; WAIT=${WAIT:-21600}
D=$RUN/out/w031; LOG=$RUN/logs/w031.log; mkdir -p "$D" "$RUN/logs" "$OUTF"; cd "$SRC" || exit 2
LR=${LR:-$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports}; W5=$LR/W025_files
IN=$RUN/src/final_k9map; R21_TS=$IN/deploy/models/final_out_R21_Oc5_S_r5.ts; M3=$IN/lab/reports/W030_files/models
export W24_ACT=car; CAP=8; RAMP=4,7; T0=$(date +%s)
note() { echo "$(date '+%F %T') $*" | tee -a "$OUTF/w031_progress.txt" "$LOG"; }
keep() { cp "$D"/*.txt "$OUTF/" 2>> "$LOG"; for f in "$D"/res_*.json; do [ -s "$f" ] && gzip -c "$f" > "$OUTF/$(basename "$f").gz"; done 2>> "$LOG"; }
fin() { keep; note "W031_END $*"; exit 0; }
left() { echo $(( BUDGET - $(date +%s) + T0 )); }
errs() { grep -o "errors [0-9]*" "$1" | awk '{print $2}' | tail -1; }
M() { W26_VMAX=12 W24_CAP=$CAP W24_RAMP=$RAMP "$PY" mzK_w026.py "$@"; }
ev() {      # ev TAG CAP WALLS NAME=SPEC ... : ramp 4/7, the car's motor, v_max 12, seeds 301985 301986 -> res_TAG.json run_TAG.txt pick_TAG.txt and a PEAK line
  local t=$1 w=$3; CAP=$2; shift 3
  M jobs "$D/jobs_$t.json" "$w" "$@" >> "$LOG" 2>&1 || { note "jobs failed for $t"; return 1; }
  M run "$D/res_$t.json" "$WK" 3 301985,301986 "$D/jobs_$t.json" > "$D/run_$t.txt" 2>&1; [ "$(errs "$D/run_$t.txt")" = 0 ] || note "ERRORS in $t (run_$t.txt)"
  M pick "$D/pick_$t.txt" S "car=$D/res_$t.json" >> "$LOG" 2>&1
  "$PY" - "$D/res_$t.json" "$t" >> "$D/peak_speed.txt" 2>> "$LOG" <<'PY'
import json, sys
import numpy as np
p = np.array([r['peak_speed'] for r in json.load(open(sys.argv[1]))['results'] if r.get('peak_speed') is not None])
print('PEAK %s runs %d peak ground speed min %.2f median %.2f max %.2f share above 7.70 %.2f' % (sys.argv[2], len(p), p.min(), np.median(p), p.max(), (p > 7.70).mean()))
PY
}

# ---- wait for the job ahead (one job at a time on the lab machine).  An empty file $RUN/logs/GO ends the wait at once.
AHEAD=${AHEAD:-"W028b"}
ended() {
  local j f; [ -e "$RUN/logs/GO" ] && return 0
  for j in $AHEAD; do
    case " ${SKIP:-} " in *" $j "*) continue;; esac
    f=$LR/${j}_files/$(echo "$j" | tr 'A-Z' 'a-z')_progress.txt; grep -q "${j}_END" "$f" 2> /dev/null || return 1
  done
}
note "W031 waiting for the END lines of $AHEAD (skip: ${SKIP:-none}; at most $WAIT s)"
while ! ended; do [ $(( $(date +%s) - T0 )) -gt "$WAIT" ] && fin "STOP waited $WAIT s, a job ahead has not ended"; sleep 20; done
sleep "${SETTLE:-30}"; T0=$(date +%s); note "W031 start wk $WK budget $BUDGET s"

# ---- inputs
sha() { sha256sum "$1" 2> /dev/null | cut -c1-64; }
[ "$(sha "$R21_TS")" = 583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344 ] || fin "STOP R21 model SHA256 differs"
[ "$(sha "$M3/w030_cap8_ramp4-7_A8_sim_only.ts")" = c20313727372f25384b56bfb3069ec1243aef15e947ebfe1fb7e33902be7e7fd ] || fin "STOP A8 model SHA256 differs"
[ "$(sha "$M3/w030_cap8_ramp4-7_S6_sim_only.ts")" = 3621a0b04d4241ac308e9f3d4724cf93e9782061aa4e4f03fa1c3add02973a97 ] || fin "STOP S6 model SHA256 differs"
[ "$(sha "$M3/w030_cap8_ramp4-7_A5_sim_only.ts")" = 3a8929aacbc55ed3f7cbdd3233ca49ac11c998bb302e832b35df6bb3b7764b39 ] || fin "STOP A5 model SHA256 differs"
CAP=8.9; M check > "$D/check_out.txt" 2>&1 && grep -q "request of 3: 3.00 (package 0.00) | cap 8.9" "$D/check_out.txt" || fin "STOP check failed (check_out.txt)"
DRV="A8=$M3/w030_cap8_ramp4-7_A8_sim_only.ts S6=$M3/w030_cap8_ramp4-7_S6_sim_only.ts A5=$M3/w030_cap8_ramp4-7_A5_sim_only.ts"
B8_TS=$(awk '$1=="B8"{print $3}' "$W5/drivers.txt" 2> /dev/null | head -1)      # B8 is kept in the lab run folder of W024L only
if [ -n "$B8_TS" ] && [ "$(sha "$B8_TS")" = 45ce0a791f34f144524134e7b8acc2bc7bccd8b8fc0ccb34e451bdf83f431685 ]; then DRV="$DRV B8=$B8_TS"; else note "DRIVERS B8 not found or changed, left out"; fi
note "DRIVERS $(echo "$DRV" | tr ' ' '\n' | cut -d= -f1 | tr '\n' ' ')refR21"; : > "$D/peak_speed.txt"

# ---- alone at node limit 8 and 8.9, ramp 4/7, the four wall sets (3 plants x 4 wall sets x 2 seeds = 24 runs per model and limit)
for c in "8 x,e,n,d" "8.9 x,e,n,d"; do
  set -- $c; t=c${1/./}_r4-7
  [ "$(left)" -gt 300 ] || { note "ALONE limit $1 skipped ($(left) s left)"; continue; }
  ev "$t" "$1" "$2" "refR21=$R21_TS" $DRV; note "ALONE limit $1 ramp 4/7: $(awk '$1=="S"{printf "%s %s %s %s %s cm;", $2, $3, $9, $11, $13}' "$D/pick_$t.txt" 2> /dev/null) | $(grep "PEAK $t " "$D/peak_speed.txt" | cut -c1-110)"; keep
done

# ---- gain of the higher limit per model, and the rule for the proposed model A8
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
if not a or not b: print('GAIN4 not run'); print('UNLOCK4 A8 NOT_RUN'); sys.exit(0)
for k in sorted(b, key=lambda k: (b[k]['st'] != 'pass', b[k]['lap'])):
    x, y = a.get(k), b[k]
    print('GAIN4 %-9s | limit 8: %s lap %5.2f complete %s clearance %4.1f cm | limit 8.9: %s lap %5.2f complete %s clearance %4.1f cm | gain %+.2f s' % (
        k, x['st'] if x else '-', x['lap'] if x else 99., x['n'] if x else '-', x['clr'] if x else 0., y['st'], y['lap'], y['n'], y['clr'], (x['lap'] - y['lap']) if x else 0.))
x, y = a.get('A8'), b.get('A8'); g = round(x['lap'] - y['lap'], 2) if x and y else 0.
print('UNLOCK4 A8 %s | limit 8 %s, limit 8.9 %s, gain %+.2f s (YES = passes at both limits and the gain is at least 0.10 s)' % (
    'YES' if x and y and x['st'] == 'pass' and y['st'] == 'pass' and g >= .10 else 'NO', x['st'] if x else '-', y['st'] if y else '-', g))
p9 = [(v['lap'], k) for k, v in b.items() if v['st'] == 'pass' and not k.startswith('ref')]
print('UNLOCK4CHOICE %s' % ('%s lap %.2f' % min(p9)[::-1] if p9 else 'none'))
PY
note "GAIN $(grep "^UNLOCK4" "$D/gain.txt" | tr '\n' ';')"; keep
fin "$(grep "^UNLOCK4" "$D/gain.txt" | cut -c1-60 | tr '\n' ';') elapsed $(( $(date +%s) - T0 )) s"
