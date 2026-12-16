#!/usr/bin/env bash
# W028b (replaces W028 before it started): the residual SAC of W024 (it gave K0019m on R21) on the DAgger students, with the car's motor only (30 A).  Lab WSL only.
# User 2026-12-17 03:5x KST: "일단 다 해봐 s3 랑 k0019이거 섞은것도 해본다고 했던거같은데"; 04:1x: "푸는거까지 다 봐야지. ... 알아서자동으로 잘 돌아가게 해줘."
# Why changed: W024L (04:22) showed that S3 does not hold on two of the four wall sets (15 of 24 runs complete) while its continuation A8 does (24 of 24, 6.7 cm) and is as
# clean with another car as R21 (12 of 60); and its student B2 is the only model below 10 s (9.93 s) but 1.8 cm short of the wall clearance rule.  All four wall sets are driven here.
# Runs (20 min each, in this order; a run is left out when the time is short):
#   Q = A8 + SAC, speed-up limited to +0.5 m/s (the base that holds) | R = B2 + SAC, +0.5 m/s (the fastest base; the SAC reward pays for wall clearance) | P = S3 + SAC as W024 (+2 m/s; the run the user named).
# Stages: wait for the jobs ahead -> SAC Q, R, P -> alone at the trained setting (limit 10, ramp 12/9) -> alone at node limit 8 (ramp 12/9 and 4/7) -> 2-car sets at limit 8
#   -> the choices in the simulator without its 8 m/s limit (mzK_w026, v_max 12) at node limit 8 and 8.9.
# Tool = overlay mzK_w028b.py (new; mzK_w028 and mzK_w024 unchanged).  Rule (fixed before any result): orders/W028b_student_residual_sac.md.
# Needs exported: RUN PY SRC MZK_MAP MZK_W OUTF WK, env_pkg.sh sourced.  Judge seeds 3099xx are not used.  Simulation only: no deploy change, no real-car candidate by this order.
set -u
RUN=${RUN:?RUN required}; PY=${PY:?PY required}; SRC=${SRC:?SRC required}; OUTF=${OUTF:?OUTF required}; WK=${WK:-4}; SACH=${SACH:-0.34}; CKS=${CKS:-400}; BUDGET=${BUDGET:-7500}; WAIT=${WAIT:-21600}
D=$RUN/out/w028b; LOG=$RUN/logs/w028b.log; mkdir -p "$D/teach" "$D/sac" "$RUN/logs" "$OUTF/models"; cd "$SRC" || exit 2
P4=${P4:-$HOME/projects/final_k9map_runs/W024}; PL=${PL:-$HOME/projects/final_k9map_runs/W024L}; LR=${LR:-$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports}
IN=$RUN/src/final_k9map; R21_TS=$IN/deploy/models/final_out_R21_Oc5_S_r5.ts; K19_TS=$IN/lab/reports/W024_files/models/w024_out_sac_K0019m.ts; A8_TS=$IN/lab/reports/W024L_files/models/w024l_out_30A_A8_sim_only.ts
TPL=$SRC/../../.local/hj/disposable/261207/99d/sac/A7/cfg.json; S3_TS=${S3_TS:-$(find "$P4/out" -path "*/dW/ts/S_r3.ts" 2> /dev/null | sort | head -1)}; B2_TS=${B2_TS:-$(find "$PL/out" -path "*/dB/ts/S_r2.ts" 2> /dev/null | sort | head -1)}
export W24_ACT=car; CAP=10; RAMP=12,9; T0=$(date +%s)
note() { echo "$(date '+%F %T') $*" | tee -a "$OUTF/w028b_progress.txt" "$LOG"; }
keep() { cp "$D"/*.txt "$D"/sac_*.json "$OUTF/" 2>> "$LOG"; for f in "$D"/res_*.json; do [ -s "$f" ] && gzip -c "$f" > "$OUTF/$(basename "$f").gz"; done 2>> "$LOG"; }
fin() { keep; note "W028b_END $*"; exit 0; }
left() { local n a; n=$(date +%s); a=$(( BUDGET - n + T0 )); [ "${END_AT:-0}" -gt 0 ] && [ $(( END_AT - n )) -lt "$a" ] && a=$(( END_AT - n )); echo "$a"; }      # seconds left: the budget, and the clock time END_AT (epoch s) if given
errs() { grep -o "errors [0-9]*" "$1" | awk '{print $2}' | tail -1; }
M() { W24_CAP=$CAP W24_RAMP=$RAMP "$PY" mzK_w028b.py "$@"; }
M6() { W26_VMAX=12 W24_CAP=$CAP W24_RAMP=$RAMP "$PY" mzK_w026.py "$@"; }      # the same simulator with the vehicle model's speed limit at 12 m/s instead of 8
choice() { awk '$1=="SCHOICE"{print $2}' "$1" 2> /dev/null; }
spec() { echo "$DRV" | tr ' ' '\n' | grep "^$1=" | cut -d= -f2-; }
top() { awk -v p="^$2" '$1=="S" && $2~p {print ($3=="pass" ? 0 : 1), $9, $2}' "$1" 2> /dev/null | sort -k1,1n -k2,2n | head -"$3" | awk '{print $3}'; }      # top PICKFILE RUNTAG N : passing first, then by lap
ev() {      # ev TAG CAP RAMP SEEDS NAME=SPEC ... : the car's motor, walls x e n d, plants FN FE FC -> res_TAG.json run_TAG.txt pick_TAG.txt
  local t=$1 s=$4; CAP=$2; RAMP=$3; shift 4
  M jobs "$D/jobs_$t.json" x,e,n,d "$@" >> "$LOG" 2>&1 || { note "jobs failed for $t"; return 1; }
  M run "$D/res_$t.json" "$WK" 3 "$s" "$D/jobs_$t.json" > "$D/run_$t.txt" 2>&1; [ "$(errs "$D/run_$t.txt")" = 0 ] || note "ERRORS in $t (run_$t.txt)"
  M pick "$D/pick_$t.txt" S "car=$D/res_$t.json" >> "$LOG" 2>&1
}
rows() { grep -E "^S ($2) " "$1" 2> /dev/null | cut -c1-78 | tr '\n' ';'; }      # rows PICKFILE NAME|NAME

# ---- wait for the jobs ahead (one job at a time on the lab machine).  SKIP="W026 W027" leaves jobs out; an empty file $RUN/logs/GO ends the wait at once.
# W029 (20 min of evaluation, the answer on the node limit 8.9) runs first.  AHEAD="W024L W025 W026 W027 W029 W028" if W028 had already started when this order arrived (then it is not stopped).
AHEAD=${AHEAD:-"W024L W025 W026 W027 W029"}
ended() {
  local j f; [ -e "$RUN/logs/GO" ] && return 0
  for j in $AHEAD; do
    case " ${SKIP:-} " in *" $j "*) continue;; esac
    f=$LR/${j}_files/$(echo "$j" | tr 'A-Z' 'a-z')_progress.txt; grep -q "${j}_END" "$f" 2> /dev/null || return 1
  done
}
note "W028b waiting for the END lines of $AHEAD (skip: ${SKIP:-none}; at most $WAIT s)"
while ! ended; do [ $(( $(date +%s) - T0 )) -gt "$WAIT" ] && fin "STOP waited $WAIT s, a job ahead has not ended"; sleep 20; done
sleep "${SETTLE:-30}"; T0=$(date +%s); note "W028b start wk $WK sac hours $SACH x 3 checkpoint $CKS s budget $BUDGET s, $(left) s left (END_AT ${END_AT:-0})"

# ---- inputs
[ "$(sha256sum "$R21_TS" | cut -c1-64)" = 583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344 ] || fin "STOP R21 model SHA256 differs"
[ "$(sha256sum "$K19_TS" | cut -c1-64)" = d5fa9bce0593e56a0a9fde3eb5401daf0a237f2c8f726946111fd345022a84a8 ] || fin "STOP K0019m model SHA256 differs"
[ "$(sha256sum "$A8_TS" | cut -c1-64)" = c20313727372f25384b56bfb3069ec1243aef15e947ebfe1fb7e33902be7e7fd ] || fin "STOP A8 model SHA256 differs"
[ -n "$S3_TS" ] && [ "$(sha256sum "$S3_TS" | cut -c1-64)" = 676b0a307fbadfec13c28cc7b58d7690b838327d99bb1893188482b30b3f4ce9 ] || fin "STOP S3 not found under $P4/out or its SHA256 differs"
[ -n "$B2_TS" ] && [ "$(sha256sum "$B2_TS" | cut -c1-64)" = ee1cd36215af903359b54ca8a3c393b6532ba92693d2d0f75e61741936f1b146 ] || fin "STOP B2 not found under $PL/out or its SHA256 differs"
[ -s "$TPL" ] || fin "STOP SAC template missing ($TPL)"
M check > "$D/check_out.txt" 2>&1 && grep -q "all below 3.61 = True" "$D/check_out.txt" || fin "STOP check failed (check_out.txt)"
M teachers "$D/teach" >> "$LOG" 2>&1; [ -s "$D/teach/Ta01.json" ] && [ -s "$D/teach/Ta02.json" ] || fin "STOP teachers Ta01 / Ta02 not made"
: > "$D/sac_setup.txt"; for t in Ta01 Ta02; do M vprof "$D/teach/$t.json" "$D/sac/vprof_$t.npz" >> "$D/sac_setup.txt" 2>&1 || fin "STOP vprof failed (sac_setup.txt)"; done
DRV=""; : > "$D/drivers.txt"

# ---- SAC runs
sac() {      # sac RUNTAG BASENAME BASE.ts TEACHER OVER_JSON : train SACH hours on the base, export every checkpoint as RUNTAG + minutes
  local t=$1 bn=$2 bt=$3 te=$4 ck n k=0
  M cfg "$D/sac_$t.json" "$TPL" "$bt" "$D/teach/$te.json" "$D/sac/vprof_$te.npz" "$SACH" "$5" >> "$D/sac_setup.txt" 2>&1 || { note "SAC $t: config failed (sac_setup.txt)"; return 1; }
  note "SAC $t start base $bn teacher $te ($(left) s left) $(tail -1 "$D/sac_setup.txt" | cut -c1-150)"; M train "$D/sac_$t.json" "$D/sac/$t" > "$D/sac_train_$t.log" 2>&1; note "SAC $t end rc $?"
  grep '"stat"' "$D/sac/$t/train_log.jsonl" 2> /dev/null | "$PY" -c "
import json, sys
for l in sys.stdin:
    s = json.loads(l)['stat']; print(' '.join('%s %s' % (k, s.get(k)) for k in ('t', 'n_tr', 'n_up', 'R', 'v', 'lap', 'crash', 'alpha', 'gpu_mb')))" > "$D/sac_curve_$t.txt" 2>> "$LOG"
  tail -8 "$D/sac_train_$t.log" > "$D/sac_tail_$t.txt"
  for ck in "$D/sac/$t"/ck_[0-9]*m.pt "$D/sac/$t/ck_last.pt"; do
    [ -f "$ck" ] || continue; n=$(basename "$ck" .pt); n=${n#ck_}; n=${n%m}; n=$t${n#00}
    M export "$ck" "$D/sac/$n.ts" "run $t base $bn" >> "$LOG" 2>&1 && [ -s "$D/sac/$n.ts" ] && { DRV="$DRV $n=$D/sac/$n.ts"; echo "$n $(sha256sum "$D/sac/$n.ts" | cut -c1-64) $D/sac/$n.ts $bn" >> "$D/drivers.txt"; k=$((k + 1)); }
  done
  note "SAC $t exported $k models ($(tail -1 "$D/sac_curve_$t.txt" 2> /dev/null | cut -c1-110))"; keep
}
room() { [ "$("$PY" -c "print(int($(left) > $SACH * 3600 + 1500))")" = 1 ]; }      # a run starts only if 25 min are left after it for the evaluation
sac Q A8 "$A8_TS" Ta01 "{\"ck_s\": $CKS, \"r_vp\": 0.5}"
if room; then sac R B2 "$B2_TS" Ta02 "{\"ck_s\": $CKS, \"r_vp\": 0.5}"; else note "SAC R skipped ($(left) s left)"; fi
if room; then sac P S3 "$S3_TS" Ta02 "{\"ck_s\": $CKS}"; else note "SAC P skipped ($(left) s left)"; fi
[ -n "$DRV" ] || fin "STOP no SAC model exported (sac_tail_Q.txt sac_tail_R.txt sac_tail_P.txt)"

# ---- 1: alone at the trained setting, all four wall sets (x night, e evening, n narrow, d day), plants FN FE FC, 24 runs per model
REFS="refS3=$S3_TS refA8=$A8_TS refB2=$B2_TS refK19=$K19_TS refR21=$R21_TS"; REFS2="refR21=$R21_TS"; RN='refS3|refA8|refB2|refK19|refR21'
ev c10 10 12,9 301975,301976 $REFS $DRV; CM=$(choice "$D/pick_c10.txt")
note "ALONE limit 10 ramp 12/9: SCHOICE ${CM:-none} | $(rows "$D/pick_c10.txt" "$RN|${CM:-xx}")"; keep

# ---- 2: alone at the node limit the car has now (new seeds): the two best of each run (passing first, then by lap) and the references
SEL=""; for r in Q R P; do for n in $(top "$D/pick_c10.txt" $r 2); do SEL="$SEL $n=$(spec "$n")"; done; done
ev c8a 8 12,9 301977,301978 $REFS $SEL; CA=$(choice "$D/pick_c8a.txt")
note "ALONE limit 8 ramp 12/9: SCHOICE ${CA:-none} | $(rows "$D/pick_c8a.txt" "$RN|${CA:-xx}")"; keep
if [ "$(left)" -gt 1200 ]; then ev c8b 8 4,7 301977,301978 $REFS $SEL; CB=$(choice "$D/pick_c8b.txt")
  note "ALONE limit 8 ramp 4/7: SCHOICE ${CB:-none} | $(rows "$D/pick_c8b.txt" "$RN|${CB:-xx}")"; keep
else note "ALONE limit 8 ramp 4/7 skipped ($(left) s left)"; fi

# ---- 3: 2-car sets at node speed limit 8 (the sets and seeds of W024 / W024L / W025 / W027, so A8 12 of 60 in W024L compares directly), wall e: the best passing model of each run and R21
two() {      # two TAG RAMP PICKFILE -> res_2TAG.json pick2_TAG.txt
  local t=$1 p=$3 r n dr=""; CAP=8; RAMP=$2
  for r in Q R P; do n=$(awk -v p="^$r" '$1=="S" && $3=="pass" && $2~p {print $9, $2}' "$p" 2> /dev/null | sort -n | head -1 | awk '{print $2}'); [ -n "$n" ] && dr="$dr $n=$(spec "$n")"; done
  [ -n "$dr" ] || note "TWO $t: no model of this job passes alone ($(basename "$p")): only the references are run"
  M two "$D/jobs_2$t.json" e $REFS2 $dr >> "$LOG" 2>&1 || { note "TWO $t: jobs failed"; return 1; }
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
T2A=""; T2B=""
if [ "$(left)" -gt 600 ]; then two c8a 12,9 "$D/pick_c8a.txt"; T2A=$(awk '$1=="TWOCHOICE"{print $2}' "$D/pick2_c8a.txt" 2> /dev/null); note "TWO limit 8 ramp 12/9: TWOCHOICE ${T2A:-none} | $(grep -v TWOCHOICE "$D/pick2_c8a.txt" 2> /dev/null | cut -c1-150 | tr '\n' ';')"; keep
else note "TWO limit 8 ramp 12/9 skipped ($(left) s left)"; fi
if [ -s "$D/pick_c8b.txt" ] && [ "$(left)" -gt 600 ]; then two c8b 4,7 "$D/pick_c8b.txt"; T2B=$(awk '$1=="TWOCHOICE"{print $2}' "$D/pick2_c8b.txt" 2> /dev/null); note "TWO limit 8 ramp 4/7: TWOCHOICE ${T2B:-none} | $(grep -v TWOCHOICE "$D/pick2_c8b.txt" 2> /dev/null | cut -c1-150 | tr '\n' ';')"; keep
else note "TWO limit 8 ramp 4/7 skipped ($(left) s left)"; fi

# ---- 4: the simulator without its 8 m/s limit (v_max 12): the choices at node limit 8 and at 8.9 (what the VESC driver config allows), ramp 12/9, the four wall sets and the seeds of W029 (24 runs per model, comparable with W029)
U8=""; U89=""; SEL4=""; for n in $(echo "${CA:-} ${CB:-} ${T2A:-} ${T2B:-} $(for r in Q R P; do top "$D/pick_c8a.txt" $r 1; done)" | tr ' ' '\n' | grep -v -x -e none -e '' | sort -u); do SEL4="$SEL4 $n=$(spec "$n")"; done
if [ -n "$SEL4" ] && [ "$(left)" -gt 300 ] && { CAP=8.9; RAMP=12,9; M6 check > "$D/check_u.txt" 2>&1; grep -q "request of 3: 3.00 (package 0.00) | cap 8.9" "$D/check_u.txt"; }; then
  for c in 8 8.9; do t=u${c/./}; CAP=$c; RAMP=12,9
    M6 jobs "$D/jobs_$t.json" x,e,n,d "refA8=$A8_TS" "refR21=$R21_TS" $SEL4 >> "$LOG" 2>&1 && M6 run "$D/res_$t.json" "$WK" 3 301981,301982 "$D/jobs_$t.json" > "$D/run_$t.txt" 2>&1 && M6 pick "$D/pick_$t.txt" S "car=$D/res_$t.json" >> "$LOG" 2>&1
  done
  U8=$(choice "$D/pick_u8.txt"); U89=$(choice "$D/pick_u89.txt")
  note "NO 8 M/S LIMIT ramp 12/9: limit 8 SCHOICE ${U8:-none} | limit 8.9 SCHOICE ${U89:-none} | $(rows "$D/pick_u89.txt" "refA8|refR21|${U89:-xx}")"; keep
else note "NO 8 M/S LIMIT stage skipped ($(left) s left, or check_u.txt differs, or no model)"; fi

# ---- models kept in the repository (simulation only; none is a real-car candidate by this order): the choices alone and with another car
for n in $(echo "${CM:-} ${CA:-} ${CB:-} ${T2A:-} ${T2B:-} ${U89:-}" | tr ' ' '\n' | grep -v -x -e none -e '' | sort -u); do f=$(spec "$n"); b=$(awk -v n="$n" '$1==n{print $4}' "$D/drivers.txt"); [ -n "$f" ] && [ -s "$f" ] && cp "$f" "$OUTF/models/w028b_${b}_sac_${n}_sim_only.ts"; done
(cd "$OUTF/models" && ls ./*.ts > /dev/null 2>&1 && sha256sum -- *.ts > SHA256SUMS)
fin "alone limit 10 ${CM:-none} | limit 8 ramp 12/9 ${CA:-none} | limit 8 ramp 4/7 ${CB:-none} | with a car ramp 12/9 ${T2A:-none} ramp 4/7 ${T2B:-none} | no 8 m/s limit: limit 8 ${U8:-none} limit 8.9 ${U89:-none} | elapsed $(( $(date +%s) - T0 )) s"
