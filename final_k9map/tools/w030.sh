#!/usr/bin/env bash
# W030: which fast W024-line model would be put on the car first, at the settings the car runs NOW (ramp 4/7, node speed limit stepped 5 -> 6 -> 8)?
# Evaluation only: no training, no deploy change, no registration.  Tool = overlay mzK_w024.py (unchanged), the car's motor only (W24_ACT=car, 30 A).  Lab WSL only.
# User 2026-12-17 04:1x KST: "푸는거까지 다 봐야지. 나 이제 자리 비울거야 8시까지. 알아서자동으로 잘 돌아가게 해줘."
# Why: W025 chose per condition on two wall sets; its choice at ramp 12/9 (B4) then lost its wall clearance on four wall sets (0.0 cm).  W025 measured the lower limits
# only for its two choices, and W027 drives the 2-car sets only for the five fastest of each condition.  Here the candidates get the same full set:
#   alone at limit 5, 6 and 8 on all four wall sets (24 runs each), and the 2-car sets at limit 8 (reused from W027 when W027 already drove that model at ramp 4/7).
# Candidates (fixed before any result, read from W025 condition B = limit 8, ramp 4/7): the choice of W025 B, and the NCAND fastest students that pass there with
# a wall clearance of at least MINCLR cm (the SAC exports K... are left out: W024 measured K0019m with another car, 41 of 60 runs not complete).  Reference R21.
# Rule: orders/W030_car_candidates.md.  Needs exported: RUN PY SRC MZK_MAP MZK_W OUTF WK, env_pkg.sh sourced.  Judge seeds 3099xx are not used.
set -u
RUN=${RUN:?RUN required}; PY=${PY:?PY required}; SRC=${SRC:?SRC required}; OUTF=${OUTF:?OUTF required}; WK=${WK:-4}; NCAND=${NCAND:-3}; MINCLR=${MINCLR:-10}; BUDGET=${BUDGET:-2400}; WAIT=${WAIT:-21600}
D=$RUN/out/w030; LOG=$RUN/logs/w030.log; mkdir -p "$D" "$RUN/logs" "$OUTF/models"; cd "$SRC" || exit 2
LR=${LR:-$HOME/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports}; W5=$LR/W025_files; W7=$LR/W027_files
IN=$RUN/src/final_k9map; R21_TS=$IN/deploy/models/final_out_R21_Oc5_S_r5.ts
export W24_ACT=car; CAP=8; RAMP=4,7; T0=$(date +%s)
note() { echo "$(date '+%F %T') $*" | tee -a "$OUTF/w030_progress.txt" "$LOG"; }
keep() { cp "$D"/*.txt "$OUTF/" 2>> "$LOG"; for f in "$D"/res_*.json; do [ -s "$f" ] && gzip -c "$f" > "$OUTF/$(basename "$f").gz"; done 2>> "$LOG"; }
fin() { keep; note "W030_END $*"; exit 0; }
left() { echo $(( BUDGET - $(date +%s) + T0 )); }
errs() { grep -o "errors [0-9]*" "$1" | awk '{print $2}' | tail -1; }
M() { W24_CAP=$CAP W24_RAMP=$RAMP "$PY" mzK_w024.py "$@"; }
spec() { echo "$DRV" | tr ' ' '\n' | grep "^$1=" | cut -d= -f2-; }
ev() {      # ev TAG CAP : ramp 4/7, walls x e n d, seeds 301983 301984, plants FN FE FC -> res_TAG.json run_TAG.txt pick_TAG.txt
  local t=$1; CAP=$2; RAMP=4,7
  M jobs "$D/jobs_$t.json" x,e,n,d "refR21=$R21_TS" $DRV >> "$LOG" 2>&1 || { note "jobs failed for $t"; return 1; }
  M run "$D/res_$t.json" "$WK" 3 301983,301984 "$D/jobs_$t.json" > "$D/run_$t.txt" 2>&1; [ "$(errs "$D/run_$t.txt")" = 0 ] || note "ERRORS in $t (run_$t.txt)"
  M pick "$D/pick_$t.txt" S "car=$D/res_$t.json" >> "$LOG" 2>&1
}
rows() { grep -E "^S " "$1" 2> /dev/null | cut -c1-78 | tr '\n' ';'; }

# ---- wait for the jobs ahead (one job at a time on the lab machine).  SKIP="W027" leaves jobs out; an empty file $RUN/logs/GO ends the wait at once.
AHEAD=${AHEAD:-"W024L W025 W026 W027"}
ended() {
  local j f; [ -e "$RUN/logs/GO" ] && return 0
  for j in $AHEAD; do
    case " ${SKIP:-} " in *" $j "*) continue;; esac
    f=$LR/${j}_files/$(echo "$j" | tr 'A-Z' 'a-z')_progress.txt; grep -q "${j}_END" "$f" 2> /dev/null || return 1
  done
}
note "W030 waiting for the END lines of $AHEAD (skip: ${SKIP:-none}; at most $WAIT s)"
while ! ended; do [ $(( $(date +%s) - T0 )) -gt "$WAIT" ] && fin "STOP waited $WAIT s, a job ahead has not ended"; sleep 20; done
sleep "${SETTLE:-30}"; T0=$(date +%s); note "W030 start wk $WK candidates $NCAND with at least $MINCLR cm budget $BUDGET s"

# ---- inputs and candidates
[ "$(sha256sum "$R21_TS" | cut -c1-64)" = 583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344 ] || fin "STOP R21 model SHA256 differs"
[ -s "$W5/drivers.txt" ] && [ -s "$W5/pick_B.txt" ] || fin "STOP W025 results missing ($W5: drivers.txt pick_B.txt)"
CAP=8; M check > "$D/check_out.txt" 2>&1 && grep -q "cap 8 ramp 4/7 act car" "$D/check_out.txt" || fin "STOP check failed (check_out.txt)"
DRV=""; : > "$D/drivers.txt"
add() {      # add NAME WHY : the model file W025 used, checked against the SHA256 W025 recorded
  local s f; case " $DRV " in *" $1="*) return 0;; esac
  s=$(awk -v n="$1" '$1==n{print $2}' "$W5/drivers.txt" | head -1); f=$(awk -v n="$1" '$1==n{print $3}' "$W5/drivers.txt" | head -1)
  if [ -n "$f" ] && [ -s "$f" ] && [ "$(sha256sum "$f" | cut -c1-64)" = "$s" ]; then DRV="$DRV $1=$f"; echo "$1 $s $f $2" >> "$D/drivers.txt"; else note "CANDIDATES: file of $1 not found or changed, left out"; fi
}
CB=$(awk '$1=="SCHOICE" && $2!="none"{print $2}' "$W5/pick_B.txt"); [ -n "$CB" ] && add "$CB" W025_choice
for n in $(awk -v c="$MINCLR" '$1=="S" && $3=="pass" && $2!~/^(ref|K)/ && $13+0>=c {print $9, $2}' "$W5/pick_B.txt" | sort -n | head -"$NCAND" | awk '{print $2}'); do add "$n" "W025_clearance_${MINCLR}cm"; done
N=$(wc -l < "$D/drivers.txt"); note "CANDIDATES $N: $(awk '{printf "%s(%s) ", $1, $4}' "$D/drivers.txt")"
[ "$N" -ge 1 ] || fin "STOP no candidate (W025 pick_B.txt)"

# ---- 1: alone at ramp 4/7, node speed limit 8, then 6 and 5 (the steps of a real-car test), four wall sets, new seeds
for c in 8 6 5; do
  [ "$(left)" -gt 300 ] || { note "ALONE limit $c skipped ($(left) s left)"; continue; }
  ev "L$c" "$c"; note "ALONE limit $c ramp 4/7: $(rows "$D/pick_L$c.txt")"; keep
done

# ---- 2: 2-car sets at node speed limit 8, ramp 4/7, wall e (the sets and seeds of W024 / W025 / W027): only the candidates W027 has not driven at ramp 4/7
: > "$D/two_src.txt"; dr=""
for n in $(awk '{print $1}' "$D/drivers.txt"); do
  if grep -q "^TWO2 $n " "$W7/pick2_B.txt" 2> /dev/null; then grep "^TWO2 $n " "$W7/pick2_B.txt" | head -1 | sed 's/$/ | from W027/' >> "$D/two_src.txt"; else dr="$dr $n=$(spec "$n")"; fi
done
grep "^TWO2 refR21 " "$W7/pick2_B.txt" 2> /dev/null | head -1 | sed 's/$/ | from W027/' | sed 's/^TWO2 refR21 /TWO2 refR21w27 /' >> "$D/two_src.txt"
if [ -n "$dr" ] && [ "$(left)" -gt 420 ]; then
  CAP=8; RAMP=4,7; M two "$D/jobs_2.json" e "refR21=$R21_TS" $dr >> "$LOG" 2>&1 && M run2 "$D/res_2.json" "$WK" 3 301943,301944 "$D/jobs_2.json" > "$D/run_2.txt" 2>&1
  "$PY" - "$D/res_2.json" >> "$D/two_src.txt" 2>> "$LOG" <<'PY'
import collections, json, re, sys
T = collections.defaultdict(lambda: dict(n=0, bad=0, fam=collections.defaultdict(lambda: [0, 0])))
for r in json.load(open(sys.argv[1]))['results']:
    pn, dn, sn = r['label'].split('|'); dn = dn.split('@')[0]; bad = r['outcome'] != 'complete'; f = re.match('[a-z]+', sn).group(0); f = {'o': 'offset', 'pp': 'online', 'sg': 'stopgo', 'w': 'standing'}.get(f, f)
    d = T[dn]; d['n'] += 1; d['bad'] += bad; d['fam'][f][0] += bad; d['fam'][f][1] += 1
for k, d in sorted(T.items()):
    print('TWO2 %-9s with a car: not complete %d/%d (%s) | from W030' % (k, d['bad'], d['n'], ' '.join('%s %d/%d' % (f, v[0], v[1]) for f, v in sorted(d['fam'].items()))))
PY
  note "TWO limit 8 ramp 4/7: $(cut -c1-120 "$D/two_src.txt" | tr '\n' ';')"; keep
elif [ -n "$dr" ]; then note "TWO skipped ($(left) s left): not driven:$dr" | cut -c1-300
else note "TWO: every candidate was driven by W027 (pick2_B.txt): $(cut -c1-120 "$D/two_src.txt" | tr '\n' ';')"; fi

# ---- table and choice
"$PY" - "$D" > "$D/car_table.txt" 2>> "$LOG" <<'PY'
import os, re, sys
D = sys.argv[1]
def rd(t):
    o = {}; f = os.path.join(D, 'pick_%s.txt' % t)
    if os.path.isfile(f):
        for l in open(f):
            w = l.split()
            if len(w) > 13 and w[0] == 'S': o[w[1]] = dict(st=w[2], lap=float(w[8]), n=w[10], clr=float(w[12]))
    return o
P = {c: rd('L%d' % c) for c in (5, 6, 8)}; two = {}
for l in open(os.path.join(D, 'two_src.txt')):
    m = re.match(r'TWO2 (\S+) .*not complete (\d+)/(\d+).*from (W0\d+)', l)
    if m: two[m.group(1)] = (int(m.group(2)), int(m.group(3)), m.group(4))
names = [l.split()[0] for l in open(os.path.join(D, 'drivers.txt'))]; ok = []
def ref_for(src): return two.get('refR21' if src == 'W030' else 'refR21w27')
for k in ['refR21'] + names:
    cells = []; solo = all(P[c] for c in (5, 6, 8))
    for c in (8, 6, 5):
        x = P[c].get(k)
        if x is None: cells.append('limit %d: not run' % c); solo = False
        else: cells.append('limit %d: %s lap %5.2f complete %s clearance %4.1f cm' % (c, x['st'], x['lap'], x['n'], x['clr'])); solo = solo and x['st'] == 'pass'
    t = two.get(k); r = ref_for(t[2]) if t else None
    if t is None: tw = 'with a car: not driven'; tok = False
    elif r is None: tw = 'with a car: not complete %d/%d (%s; no R21 line of that job)' % t; tok = False
    else: tok = t[0] <= r[0]; tw = 'with a car: not complete %d/%d (%s; R21 there %d/%d) %s' % (t + r[:2] + ('OK' if tok else 'NO',))
    v = 'ref' if k.startswith('ref') else ('CAR_OK' if solo and tok else ('alone_only' if solo else 'no'))
    if v == 'CAR_OK': ok.append((P[8][k]['lap'], -P[8][k]['clr'], k))
    print('CAR %-7s | %s | %s | %s' % (k, ' | '.join(cells), tw, v))
print('CARCHOICE %s' % (min(ok)[2] if ok else 'none'))
print('CARSAFE %s' % (min(ok, key=lambda x: x[1])[2] if ok else 'none'))
PY
note "TABLE $(grep -E '^CAR(CHOICE|SAFE) ' "$D/car_table.txt" | tr '\n' ';')"; keep

# ---- model files kept in the repository (simulation only; none is registered or a real-car candidate by this order): every candidate that is CAR_OK, and the choice
for n in $(awk '$1=="CAR" && $NF=="CAR_OK"{print $2}' "$D/car_table.txt"); do f=$(spec "$n"); [ -n "$f" ] && [ -s "$f" ] && cp "$f" "$OUTF/models/w030_cap8_ramp4-7_${n}_sim_only.ts"; done
(cd "$OUTF/models" && ls ./*.ts > /dev/null 2>&1 && sha256sum -- *.ts > SHA256SUMS)
fin "$(grep -E '^CAR(CHOICE|SAFE) ' "$D/car_table.txt" | tr '\n' ';') elapsed $(( $(date +%s) - T0 )) s"
