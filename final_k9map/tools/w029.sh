#!/usr/bin/env bash
# W029: what the car could run after the one-line launcher change (node speed limit 8 -> 8.9; the VESC driver config cuts the command at 30000 ERPM = 8.955 m/s).
# The fast models alone at node limit 8 and 8.9, in the simulator without its own 8 m/s limit (mzK_w026, v_max 12).  Evaluation only: no training, no deploy change.  Lab WSL only.
# User 2026-12-17 04:1x KST: "푸는거까지 다 봐야지. 나 이제 자리 비울거야 8시까지. 알아서자동으로 잘 돌아가게 해줘."
# Drivers: the fastest models that pass alone at limit 8 in W025, A8 (the choice of W024L, confirmed on four wall sets), every student of W026 (trained without the 8 m/s limit),
# R21 and K0019m as references.  Runs before W028b (its SAC models get the same two limits in W028b's last stage).
# Rule (fixed before any result): orders/W029_cap89_eval.md.  Needs exported: RUN PY SRC MZK_MAP MZK_W OUTF WK, env_pkg.sh sourced.  Judge seeds 3099xx are not used.
set -u
RUN=${RUN:?RUN required}; PY=${PY:?PY required}; SRC=${SRC:?SRC required}; OUTF=${OUTF:?OUTF required}; WK=${WK:-4}; NTOP=${NTOP:-5}; BUDGET=${BUDGET:-2700}; WAIT=${WAIT:-21600}
D=$RUN/out/w029; LOG=$RUN/logs/w029.log; mkdir -p "$D" "$RUN/logs" "$OUTF/models"; cd "$SRC" || exit 2
P6=${P6:-$HOME/projects/final_k9map_runs/W026}; LR=${LR:-$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports}; W5=$LR/W025_files
IN=$RUN/src/final_k9map; R21_TS=$IN/deploy/models/final_out_R21_Oc5_S_r5.ts; K19_TS=$IN/lab/reports/W024_files/models/w024_out_sac_K0019m.ts; A8_TS=$IN/lab/reports/W024L_files/models/w024l_out_30A_A8_sim_only.ts
export W24_ACT=car; CAP=8; RAMP=12,9; T0=$(date +%s)
note() { echo "$(date '+%F %T') $*" | tee -a "$OUTF/w029_progress.txt" "$LOG"; }
keep() { cp "$D"/*.txt "$OUTF/" 2>> "$LOG"; for f in "$D"/res_*.json; do [ -s "$f" ] && gzip -c "$f" > "$OUTF/$(basename "$f").gz"; done 2>> "$LOG"; }
fin() { keep; note "W029_END $*"; exit 0; }
left() { echo $(( BUDGET - $(date +%s) + T0 )); }
errs() { grep -o "errors [0-9]*" "$1" | awk '{print $2}' | tail -1; }
M() { W26_VMAX=12 W24_CAP=$CAP W24_RAMP=$RAMP "$PY" mzK_w026.py "$@"; }
spec() { echo "$DRV" | tr ' ' '\n' | grep "^$1=" | cut -d= -f2-; }
ev() {      # ev TAG CAP RAMP WALLS NAME=SPEC ... : the car's motor, v_max 12, seeds 301981 301982 -> res_TAG.json run_TAG.txt pick_TAG.txt and a PEAK line
  local t=$1 w=$4; CAP=$2; RAMP=$3; shift 4
  M jobs "$D/jobs_$t.json" "$w" "$@" >> "$LOG" 2>&1 || { note "jobs failed for $t"; return 1; }
  M run "$D/res_$t.json" "$WK" 3 301981,301982 "$D/jobs_$t.json" > "$D/run_$t.txt" 2>&1; [ "$(errs "$D/run_$t.txt")" = 0 ] || note "ERRORS in $t (run_$t.txt)"
  M pick "$D/pick_$t.txt" S "car=$D/res_$t.json" >> "$LOG" 2>&1
  "$PY" - "$D/res_$t.json" "$t" >> "$D/peak_speed.txt" 2>> "$LOG" <<'PY'
import json, sys
import numpy as np
p = np.array([r['peak_speed'] for r in json.load(open(sys.argv[1]))['results'] if r.get('peak_speed') is not None])
print('PEAK %s runs %d peak ground speed min %.2f median %.2f max %.2f share above 7.70 %.2f' % (sys.argv[2], len(p), p.min(), np.median(p), p.max(), (p > 7.70).mean()))
PY
}

# ---- wait for the jobs ahead (one job at a time on the lab machine).  SKIP="W027" leaves jobs out; an empty file $RUN/logs/GO ends the wait at once.
AHEAD=${AHEAD:-"W024L W025 W026 W027"}
ended() {
  local j f; [ -e "$RUN/logs/GO" ] && return 0
  for j in $AHEAD; do
    case " ${SKIP:-} " in *" $j "*) continue;; esac
    f=$LR/${j}_files/$(echo "$j" | tr 'A-Z' 'a-z')_progress.txt; grep -q "${j}_END" "$f" 2> /dev/null || return 1
  done
}
note "W029 waiting for the END lines of $AHEAD (skip: ${SKIP:-none}; at most $WAIT s)"
while ! ended; do [ $(( $(date +%s) - T0 )) -gt "$WAIT" ] && fin "STOP waited $WAIT s, a job ahead has not ended"; sleep 20; done
sleep "${SETTLE:-30}"; T0=$(date +%s); note "W029 start wk $WK top $NTOP budget $BUDGET s"

# ---- inputs
[ "$(sha256sum "$R21_TS" | cut -c1-64)" = 583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344 ] || fin "STOP R21 model SHA256 differs"
[ "$(sha256sum "$K19_TS" | cut -c1-64)" = d5fa9bce0593e56a0a9fde3eb5401daf0a237f2c8f726946111fd345022a84a8 ] || fin "STOP K0019m model SHA256 differs"
[ "$(sha256sum "$A8_TS" | cut -c1-64)" = c20313727372f25384b56bfb3069ec1243aef15e947ebfe1fb7e33902be7e7fd ] || fin "STOP A8 model SHA256 differs"
CAP=8.9; M check > "$D/check_out.txt" 2>&1 && grep -q "request of 3: 3.00 (package 0.00) | cap 8.9" "$D/check_out.txt" || fin "STOP check failed (check_out.txt)"
DRV=""; : > "$D/drivers.txt"
add() { case " $DRV " in *" $1="*) return 0;; esac; [ -n "$2" ] && [ -s "$2" ] && { DRV="$DRV $1=$2"; echo "$1 $(sha256sum "$2" | cut -c1-64) $2 $3" >> "$D/drivers.txt"; }; }      # add NAME FILE SOURCE
from() {      # from SOURCE PICKFILE DRIVERSFILE N NAMEREGEX : the N fastest models that pass alone in PICKFILE, files checked against the SHA256 recorded in DRIVERSFILE
  local n s f; [ -s "$2" ] && [ -s "$3" ] || { note "DRIVERS $1: $(basename "$2") or $(basename "$3") missing, left out"; return 0; }
  for n in $(awk -v p="$5" '$1=="S" && $3=="pass" && $2!~/^ref/ && $2~p {print $9, $2}' "$2" | sort -n | head -"$4" | awk '{print $2}'); do
    s=$(awk -v n="$n" '$1==n{print $2}' "$3" | head -1); f=$(awk -v n="$n" '$1==n{print $3}' "$3" | head -1)
    if [ -n "$f" ] && [ -s "$f" ] && [ "$(sha256sum "$f" | cut -c1-64)" = "$s" ]; then add "$n" "$f" "$1"; else note "DRIVERS $1: file of $n not found or changed, left out"; fi
  done
}
from W025 "$W5/pick_A.txt" "$W5/drivers.txt" "$NTOP" '.'; add A8 "$A8_TS" W024L
for f in $(ls -v "$P6/out/dagger/dU/ts/"S_r*.ts 2> /dev/null); do r=$(basename "$f" .ts); r=${r#S_r}; [ "$r" -ge 2 ] && add "U$r" "$f" W026; done
N=$(wc -l < "$D/drivers.txt"); note "DRIVERS $N: $(awk '{printf "%s(%s) ", $1, $4}' "$D/drivers.txt")"
[ "$N" -ge 1 ] || fin "STOP no model found (W025 pick_A, A8, W026 dU)"
REFS="refR21=$R21_TS refK19=$K19_TS"; : > "$D/peak_speed.txt"

# ---- alone at node limit 8 and 8.9 (same walls, plants and seeds within a ramp): ramp 12/9 on all four wall sets (24 runs per model), then ramp 4/7 on walls x e (12 runs)
for c in "8 12,9 x,e,n,d" "8.9 12,9 x,e,n,d" "8 4,7 x,e" "8.9 4,7 x,e"; do
  set -- $c; t=c${1/./}_r${2/,/-}
  [ "$(left)" -gt 420 ] || { note "ALONE limit $1 ramp ${2/,//} skipped ($(left) s left)"; continue; }
  ev "$t" "$1" "$2" "$3" $REFS $DRV; note "ALONE limit $1 ramp ${2/,//}: $(awk '$1=="SCHOICE"{print "SCHOICE", $2, $3}' "$D/pick_$t.txt" 2> /dev/null) | $(grep "PEAK $t " "$D/peak_speed.txt" | cut -c1-110)"; keep
done

# ---- gain of the higher limit per model and the choice at 8.9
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
for r in ('12-9', '4-7'):
    a, b = rd('c8_r' + r), rd('c89_r' + r)
    if not a or not b: print('GAIN ramp %s: not run' % r.replace('-', '/')); continue
    for k in sorted(b, key=lambda k: (b[k]['st'] != 'pass', b[k]['lap'])):
        x, y = a.get(k), b[k]
        print('GAIN ramp %s %-9s | limit 8: %s lap %5.2f complete %s clearance %4.1f cm | limit 8.9: %s lap %5.2f complete %s clearance %4.1f cm | gain %+.2f s' % (
            r.replace('-', '/'), k, x['st'] if x else '-', x['lap'] if x else 99., x['n'] if x else '-', x['clr'] if x else 0., y['st'], y['lap'], y['n'], y['clr'], (x['lap'] - y['lap']) if x else 0.))
    p8 = [(v['lap'], k) for k, v in a.items() if v['st'] == 'pass' and not k.startswith('ref')]; p9 = [(v['lap'], k) for k, v in b.items() if v['st'] == 'pass' and not k.startswith('ref')]
    print('UNLOCKCHOICE ramp %s %s | fastest passing at limit 8: %s' % (r.replace('-', '/'), '%s lap %.2f' % min(p9)[::-1] if p9 else 'none', '%s lap %.2f' % min(p8)[::-1] if p8 else 'none'))
PY
note "GAIN $(grep UNLOCKCHOICE "$D/gain.txt" | tr '\n' ';')"; keep
for n in $(awk '$1=="UNLOCKCHOICE" && $4!="none"{print $4}' "$D/gain.txt" | sort -u); do f=$(spec "$n"); [ -n "$f" ] && [ -s "$f" ] && cp "$f" "$OUTF/models/w029_limit8.9_${n}_sim_only.ts"; done
(cd "$OUTF/models" && ls ./*.ts > /dev/null 2>&1 && sha256sum -- *.ts > SHA256SUMS)
fin "$(grep UNLOCKCHOICE "$D/gain.txt" | tr '\n' ';') elapsed $(( $(date +%s) - T0 )) s"
