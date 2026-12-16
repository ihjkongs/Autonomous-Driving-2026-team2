#!/usr/bin/env bash
# W028: "the mix" - the residual SAC of W024 (it gave K0019m on R21) on the DAgger student S3 of W024, with the car's motor only (30 A).  Lab WSL only.
# User 2026-12-17 03:5x KST: "일단 다 해봐 s3 랑 k0019이거 섞은것도 해본다고 했던거같은데".  Simulation only: no deploy change, no real-car candidate by this order.
# Tool = overlay mzK_w028.py (mzK_w024 unchanged; every SAC episode on the car's motor; residual range from the config).
# Runs: P = the recipe of W024 (speed-up up to +2 m/s), Q = the same with the speed-up limited to +0.5 m/s (K0019m touched the other car because it adds speed behind it).
# Stages: wait for the jobs ahead -> SAC P -> SAC Q -> alone at the trained setting (cap 10, ramp 12/9) -> alone at node speed limit 8 (ramp 12/9 and 4/7) -> 2-car sets at limit 8.
# Rule (fixed before any result): orders/W028_s3_residual_sac.md.  Needs exported: RUN PY SRC MZK_MAP MZK_W OUTF WK, env_pkg.sh sourced.  Judge seeds 3099xx are not used.
set -u
RUN=${RUN:?RUN required}; PY=${PY:?PY required}; SRC=${SRC:?SRC required}; OUTF=${OUTF:?OUTF required}; WK=${WK:-4}; SACH=${SACH:-0.34}; CKS=${CKS:-400}; BUDGET=${BUDGET:-6000}; WAIT=${WAIT:-21600}
D=$RUN/out/w028; LOG=$RUN/logs/w028.log; mkdir -p "$D/teach" "$D/sac" "$RUN/logs" "$OUTF/models"; cd "$SRC" || exit 2
P4=${P4:-$HOME/projects/final_k9map_runs/W024}; LR=${LR:-$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports}
IN=$RUN/src/final_k9map; R21_TS=$IN/deploy/models/final_out_R21_Oc5_S_r5.ts; K19_TS=$IN/lab/reports/W024_files/models/w024_out_sac_K0019m.ts; TPL=$SRC/../../.local/hj/disposable/261207/99d/sac/A7/cfg.json
S3_TS=${S3_TS:-$(find "$P4/out" -path "*/dW/ts/S_r3.ts" 2> /dev/null | sort | head -1)}; TEACH=Ta02
export W24_ACT=car; CAP=10; RAMP=12,9; T0=$(date +%s)
note() { echo "$(date '+%F %T') $*" | tee -a "$OUTF/w028_progress.txt" "$LOG"; }
keep() { cp "$D"/*.txt "$D"/sac_*.json "$OUTF/" 2>> "$LOG"; for f in "$D"/res_*.json; do [ -s "$f" ] && gzip -c "$f" > "$OUTF/$(basename "$f").gz"; done 2>> "$LOG"; }
fin() { keep; note "W028_END $*"; exit 0; }
left() { echo $(( BUDGET - $(date +%s) + T0 )); }
errs() { grep -o "errors [0-9]*" "$1" | awk '{print $2}' | tail -1; }
M() { W24_CAP=$CAP W24_RAMP=$RAMP "$PY" mzK_w028.py "$@"; }
choice() { awk '$1=="SCHOICE"{print $2}' "$1" 2> /dev/null; }
spec() { echo "$DRV" | tr ' ' '\n' | grep "^$1=" | cut -d= -f2-; }
top() { awk -v p="^$2" '$1=="S" && $3=="pass" && $2~p {print $9, $2}' "$1" 2> /dev/null | sort -n | head -"$3" | awk '{print $2}'; }      # top PICKFILE RUNTAG N : the fastest passing models of a run
ev() {      # ev TAG CAP RAMP WALLS SEEDS NAME=SPEC ... : the car's motor only -> res_TAG.json run_TAG.txt pick_TAG.txt
  local t=$1 w=$4 s=$5; CAP=$2; RAMP=$3; shift 5
  M jobs "$D/jobs_$t.json" "$w" "$@" >> "$LOG" 2>&1 || { note "jobs failed for $t"; return 1; }
  M run "$D/res_$t.json" "$WK" 3 "$s" "$D/jobs_$t.json" > "$D/run_$t.txt" 2>&1; [ "$(errs "$D/run_$t.txt")" = 0 ] || note "ERRORS in $t (run_$t.txt)"
  M pick "$D/pick_$t.txt" S "car=$D/res_$t.json" >> "$LOG" 2>&1
}

# ---- wait for the jobs ahead (one job at a time on the lab machine).  SKIP="W026 W027" leaves jobs out; an empty file $RUN/logs/GO ends the wait at once.
AHEAD="W024L W025 W026 W027"
ended() {
  local j f; [ -e "$RUN/logs/GO" ] && return 0
  for j in $AHEAD; do
    case " ${SKIP:-} " in *" $j "*) continue;; esac
    f=$LR/${j}_files/$(echo "$j" | tr 'A-Z' 'a-z')_progress.txt; grep -q "${j}_END" "$f" 2> /dev/null || return 1
  done
}
note "W028 waiting for the END lines of $AHEAD (skip: ${SKIP:-none}; at most $WAIT s)"
while ! ended; do [ $(( $(date +%s) - T0 )) -gt "$WAIT" ] && fin "STOP waited $WAIT s, a job ahead has not ended"; sleep 20; done
sleep "${SETTLE:-30}"; T0=$(date +%s); note "W028 start wk $WK sac hours $SACH x 2 checkpoint $CKS s budget $BUDGET s"

# ---- inputs
[ "$(sha256sum "$R21_TS" | cut -c1-64)" = 583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344 ] || fin "STOP R21 model SHA256 differs"
[ "$(sha256sum "$K19_TS" | cut -c1-64)" = d5fa9bce0593e56a0a9fde3eb5401daf0a237f2c8f726946111fd345022a84a8 ] || fin "STOP K0019m model SHA256 differs"
[ -n "$S3_TS" ] && [ "$(sha256sum "$S3_TS" | cut -c1-64)" = 676b0a307fbadfec13c28cc7b58d7690b838327d99bb1893188482b30b3f4ce9 ] || fin "STOP S3 not found under $P4/out or its SHA256 differs"
[ -s "$TPL" ] || fin "STOP SAC template missing ($TPL)"
M check > "$D/check_out.txt" 2>&1 && grep -q "all below 3.61 = True" "$D/check_out.txt" || fin "STOP check failed (check_out.txt)"
M teachers "$D/teach" >> "$LOG" 2>&1; [ -s "$D/teach/$TEACH.json" ] || fin "STOP teacher $TEACH not made"
M vprof "$D/teach/$TEACH.json" "$D/sac/vprof.npz" > "$D/sac_setup.txt" 2>&1 || fin "STOP vprof failed (sac_setup.txt)"
DRV=""; : > "$D/drivers.txt"

# ---- SAC runs
sac() {      # sac RUNTAG OVER_JSON : train SACH hours on S3, export every checkpoint as RUNTAG + minutes
  local t=$1 ck n k=0
  M cfg "$D/sac_$t.json" "$TPL" "$S3_TS" "$D/teach/$TEACH.json" "$D/sac/vprof.npz" "$SACH" "$2" >> "$D/sac_setup.txt" 2>&1 || { note "SAC $t: config failed (sac_setup.txt)"; return 1; }
  note "SAC $t start ($(left) s left) $(tail -1 "$D/sac_setup.txt" | cut -c1-170)"; M train "$D/sac_$t.json" "$D/sac/$t" > "$D/sac_train_$t.log" 2>&1; note "SAC $t end rc $?"
  grep '"stat"' "$D/sac/$t/train_log.jsonl" 2> /dev/null | "$PY" -c "
import json, sys
for l in sys.stdin:
    s = json.loads(l)['stat']; print(' '.join('%s %s' % (k, s.get(k)) for k in ('t', 'n_tr', 'n_up', 'R', 'v', 'lap', 'crash', 'alpha', 'gpu_mb')))" > "$D/sac_curve_$t.txt" 2>> "$LOG"
  tail -8 "$D/sac_train_$t.log" > "$D/sac_tail_$t.txt"
  for ck in "$D/sac/$t"/ck_[0-9]*m.pt "$D/sac/$t/ck_last.pt"; do
    [ -f "$ck" ] || continue; n=$(basename "$ck" .pt); n=${n#ck_}; n=${n%m}; n=$t${n#00}
    M export "$ck" "$D/sac/$n.ts" "run $t" >> "$LOG" 2>&1 && [ -s "$D/sac/$n.ts" ] && { DRV="$DRV $n=$D/sac/$n.ts"; echo "$n $(sha256sum "$D/sac/$n.ts" | cut -c1-64) $D/sac/$n.ts" >> "$D/drivers.txt"; k=$((k + 1)); }
  done
  note "SAC $t exported $k models ($(tail -1 "$D/sac_curve_$t.txt" 2> /dev/null | cut -c1-110))"; keep
}
sac P "{\"ck_s\": $CKS}"
if [ "$("$PY" -c "print(int($(left) > $SACH * 3600 + 1500))")" = 1 ]; then sac Q "{\"ck_s\": $CKS, \"r_vp\": 0.5}"; else note "SAC Q skipped ($(left) s left)"; fi
[ -n "$DRV" ] || fin "STOP no SAC model exported (sac_tail_P.txt sac_tail_Q.txt)"

# ---- 1: alone at the trained setting (walls of the night x and of the evening e, plants FN FE FC)
REFS="refS3=$S3_TS refK19=$K19_TS refR21=$R21_TS"
ev M 10 12,9 x,e 301975,301976 $REFS $DRV; CM=$(choice "$D/pick_M.txt")
note "ALONE cap 10 ramp 12/9: SCHOICE ${CM:-none} | $(grep -E "^S (refS3|refK19|refR21|${CM:-xx}) " "$D/pick_M.txt" | cut -c1-100 | tr '\n' ';')"; keep

# ---- 2: alone at the node limits the car has now (new seeds)
ev A8 8 12,9 x,e 301977,301978 $REFS $DRV; CA=$(choice "$D/pick_A8.txt")
note "ALONE cap 8 ramp 12/9: SCHOICE ${CA:-none} | $(grep -E "^S (refS3|refK19|refR21|${CA:-xx}) " "$D/pick_A8.txt" | cut -c1-100 | tr '\n' ';')"; keep
if [ "$(left)" -gt 900 ]; then ev B8 8 4,7 x,e 301977,301978 $REFS $DRV; CB=$(choice "$D/pick_B8.txt")
  note "ALONE cap 8 ramp 4/7: SCHOICE ${CB:-none} | $(grep -E "^S (refS3|refK19|refR21|${CB:-xx}) " "$D/pick_B8.txt" | cut -c1-100 | tr '\n' ';')"; keep
else note "ALONE cap 8 ramp 4/7 skipped ($(left) s left)"; fi

# ---- 3: 2-car sets at node speed limit 8 (the sets and seeds of W024 / W025 / W027), wall e
two() {      # two TAG RAMP PICKFILE N : the N fastest passing models of each run + the references -> res_2TAG.json pick2_TAG.txt
  local t=$1 p=$3 n dr=""; CAP=8; RAMP=$2
  for n in $(top "$p" P "$4") $(top "$p" Q "$4"); do dr="$dr $n=$(spec "$n")"; done
  [ -n "$dr" ] || note "TWO $t: no model of this job passes alone ($(basename "$p")): only the references are run"
  M two "$D/jobs_2$t.json" e $REFS $dr >> "$LOG" 2>&1 || { note "TWO $t: jobs failed"; return 1; }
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
if [ "$(left)" -gt 420 ]; then two A8 12,9 "$D/pick_A8.txt" 2; T2A=$(awk '$1=="TWOCHOICE"{print $2}' "$D/pick2_A8.txt" 2> /dev/null); note "TWO cap 8 ramp 12/9: TWOCHOICE ${T2A:-none} | $(grep -v TWOCHOICE "$D/pick2_A8.txt" 2> /dev/null | cut -c1-150 | tr '\n' ';')"; keep
else note "TWO cap 8 ramp 12/9 skipped ($(left) s left)"; fi
if [ -s "$D/pick_B8.txt" ] && [ "$(left)" -gt 420 ]; then two B8 4,7 "$D/pick_B8.txt" 1; T2B=$(awk '$1=="TWOCHOICE"{print $2}' "$D/pick2_B8.txt" 2> /dev/null); note "TWO cap 8 ramp 4/7: TWOCHOICE ${T2B:-none} | $(grep -v TWOCHOICE "$D/pick2_B8.txt" 2> /dev/null | cut -c1-150 | tr '\n' ';')"; keep
else note "TWO cap 8 ramp 4/7 skipped ($(left) s left)"; fi

# ---- models kept in the repository (simulation only; none is a real-car candidate by this order): the choices alone and with another car
for n in $(echo "${CM:-} ${CA:-} ${CB:-} ${T2A:-} ${T2B:-}" | tr ' ' '\n' | grep -v -x -e none -e '' | sort -u); do f=$(spec "$n"); [ -n "$f" ] && [ -s "$f" ] && cp "$f" "$OUTF/models/w028_S3_sac_${n}_sim_only.ts"; done
(cd "$OUTF/models" && ls ./*.ts > /dev/null 2>&1 && sha256sum -- *.ts > SHA256SUMS)
fin "alone cap 10 ${CM:-none} | cap 8 ramp 12/9 ${CA:-none} | cap 8 ramp 4/7 ${CB:-none} | with a car ramp 12/9 ${T2A:-none} ramp 4/7 ${T2B:-none} | elapsed $(( $(date +%s) - T0 )) s"
