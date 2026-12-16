#!/usr/bin/env bash
# W019: lead cars that drive BESIDE the centreline. R17f (W017 S_r5) and R17s (W018 S_r4) each get 4 more DAgger rounds in which the lead car
# keeps up to 0.35 m to the left / right of the centreline and the teacher follows any lead car within 1.2 m of its line (was 0.7 m).
# Written on the laptop 2026-12-16 18:4x KST for orders/W019_out_offset_lead_dagger.md; lab WSL only.
# Why: in the real two-car drive (12/16 17:51, R17f limit 4, other car limit 3-4) the other car ran about 0.4 m to the right of our line; from
# 2.5 m down to 0.75 m our model kept commanding 3.1-3.7 m/s (a car straight ahead at 1.0-1.5 m gets 2.05 m/s), passed it with about 1 cm and
# hit the wall. In the simulator the lead car always drives ON the centreline, so the student never saw this. review/field_20261216/R17F_2CAR.md
# Steps: A parents on two 2-car sets (dev2 as W018, off2 = new, lead car 0.3 m beside the centreline); then per branch (f = R17f with teacher
# T2, s = R17s with teacher T7): DAgger -> solo eval C1-C4 x limits 8/6/5 -> solo rule -> 2-car sets for at most two candidates -> pick -> copy.
# Rules are in the order (fixed before any W019 result). Judge seeds 3099xx are not used.
# Needs exported: RUN PY SRC MZK_W MZK_MAP OUTF WK, env_pkg.sh sourced.
set -u
OUTF=${OUTF:?OUTF required}; ROUNDS=${ROUNDS:-4}; WK=${WK:-4}; BRANCHES=${BRANCHES:-"f s"}
[ "${MZK_MAP:-}" = FinalIsland_20261216_out ] || { echo '[STOP] MZK_MAP must be FinalIsland_20261216_out'; exit 2; }
D=$RUN/out/w019; LOG=$RUN/logs/w019.log; mkdir -p "$D" "$OUTF/models"
W17=$HOME/projects/final_k9map_runs/W017; W18=$HOME/projects/final_k9map_runs/W018
F_PT=$W17/out/dagger/dM/students/S_r5.pt; F_TS=$W17/out/dagger/dM/ts/S_r5.ts; F_T=$W17/out/w017/teach/T2.json; F_DD=$W17/out/dagger/dM/data; F_RES=$W17/out/w017/res_e.json
S_PT=$W18/out/dagger/dP/students/S_r4.pt; S_TS=$W18/out/dagger/dP/ts/S_r4.ts; S_T=$W18/out/w018/teach/T7.json; S_DD=$W18/out/dagger/dP/data; S_RES=$W18/out/w018/res_e.json
F_SHA=4cc9f3752b9aab5dbe22b3a81ff6e3ebc0941c98472278e2d2e7ed68d21bf0ca; S_SHA=bf3f7ee627fcf14023ccfc136aed9db77ec6c19362bc9ab80f57e95663a87f28
SEEDS=301951,301952,301953; SEEDS2=301941,301942
cd "$SRC" || exit 2
GPUFRAC=${GPUFRAC:-$("$PY" -c "import torch; print(round(min(0.9, 2.4e9 / torch.cuda.get_device_properties(0).total_memory), 3))")}
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
note() { echo "$(date '+%F %T') $*" >> "$OUTF/w019_progress.txt"; say "$*"; }
keep() { cp "$D"/*.txt "$D"/*.json "$OUTF/" 2>> "$LOG"; }
fin() { keep; note "W019_END $*"; exit 0; }
two() {      # two NAME DRIVER=TS ... : 2-car sets dev2 and off2, close-range stop lidar, 3 laps x 2 seeds; gates in $D/NAME_{dev2,off2}_gate.{json,txt}
  local n=$1 st; shift
  for st in dev2 off2; do
    "$PY" mzK_opp.py jobs "$D/jobs_${n}_$st.json" "$st" K9 PF,TM "$@" STOP=lidar >> "$LOG" 2>&1
    "$PY" mzK_opp.py run "$D/${n}_$st.json" "$WK" 3 "$SEEDS2" "$D/jobs_${n}_$st.json" > "$D/${n}_${st}_run.txt" 2>&1
    "$PY" mzK_opp.py gate "$D/${n}_${st}_gate.json" "$D/${n}_$st.json" > "$D/${n}_${st}_gate.txt" 2>&1
  done
}
branch() {      # branch TAG PARENT_NAME PT TS TEACHER DATA SEED0 PARENT_RES PARENT_LABEL
  local b=$1 nm=$2 pt=$3 ts=$4 tj=$5 dd=$6 sb=$7 pres=$8 plab=$9; local SUB=dT$b DR CFG TWO PK sl sx
  DR=$("$PY" mzK_w017.py plant_dr "$D/plants.json")
  CFG=$("$PY" - "$tj" "$pt" "$ts" "$GPUFRAC" "$SUB" "$sb" "$DR" "$dd" <<'EOF'
import json, sys
t, pt, ts, g, sub, sb, dr, dd = sys.argv[1:9]
print(json.dumps({"combo": "K9", "upd": 5000, "lr": 0.0001, "bs": 256, "teacher_file": t, "tm_share": 0.1, "limits": [8.0], "laps": 3, "n_ep": 60,
                  "recent_w": 2.0, "p_rand": 0.5, "beta": {"1": 0.3, "default": 0.0}, "init": "X9", "init_path": pt, "init_ts": ts,
                  "rounds_used": None, "p_sd": 0.3, "sub": sub, "lon_wide_p": 0.5, "seed_base": int(sb), "workers": 3, "gpu_frac": float(g), "w_tc": 0.0,
                  "devq_seeds": "301801,301802", "min_free_gb": 20, "p_opp": 0.7, "opp_stop": "priv", "follow": {"lat_max": 1.2},
                  "opp_spec": {"lat_run": 0.35}, "extra_dirs": ["%s/r%d" % (dd, i) for i in range(1, 6)], "plant_dr": json.loads(dr)}))
EOF
)
  echo "$CFG" > "$D/cfg_$b.json"
  note "DAGGER $b start parent $nm teacher $(basename "$tj" .json) sub $SUB seed0 $sb"
  "$PY" mzK_dagger.py rounds 1 "$ROUNDS" "$CFG" > "$D/dagger_$b.log" 2>&1
  note "DAGGER $b end rc $?"
  cp "$MZK_W/$SUB/rounds.json" "$D/rounds_$b.json" 2>> "$LOG"; grep "\[mzK/$SUB\]" "$MZK_W/progress.log" > "$D/progress_$SUB.txt" 2>> "$LOG"
  "$PY" mzK_select.py cands "$MZK_W/$SUB/rounds.json" 4 > "$D/cands_$b.txt" 2>> "$LOG"
  if [ ! -s "$D/cands_$b.txt" ]; then echo "PICK_$b none (no round >= 3 with every quick check complete)" > "$D/pick_$b.txt"; note "PICK $b none (no_cands)"; keep; return 0; fi
  # solo: all four plants, limits 8 / 6 / 5 (C3/C4 decide, C1/C2 are reported)
  "$PY" mzK_calib.py jobs_eval "$D/jobs_e_$b.json" "$D/plants_all.json" 8.0,6.0,5.0 $(cat "$D/cands_$b.txt") >> "$LOG" 2>&1
  "$PY" mzK_w017.py run "$D/res_e_$b.json" "$WK" 5 "$SEEDS" "$D/jobs_e_$b.json" > "$D/run_e_$b.txt" 2>&1
  "$PY" mzK_w017.py table "$D/table_e_$b.txt" "$D/res_e_$b.json" >> "$LOG" 2>&1
  note "EVAL $b $(head -1 "$D/run_e_$b.txt")"
  "$PY" - "$D/res_e_$b.json" "$pres" "$plab" "$D/cands_$b.txt" "$D/solo_$b.txt" "$b" >> "$LOG" 2>&1 <<'EOF'
import json, sys
import mzK_calib as C, mzK_w017 as W
res, pres, plab, candf, outf, b = sys.argv[1:7]; G = ('C3', 'C4')
D = C._by(json.load(open(res))['results']); P = C._by(json.load(open(pres))['results']); pq = W._q(P, G, plab, W.PICK_CLR)
o = ['PARENT %s on C3/C4: %s' % (plab, 'lap %.2f minclr %.1f' % pq if pq else 'not qualified')]; ok = []
paths = dict(l.strip().split('=', 1) for l in open(candf) if '=' in l)
for n in sorted(paths):
    q = W._q(D, G, n + '@L8.0@none', W.PICK_CLR); good = bool(q and pq and q[0] <= pq[0] + 0.20)
    o.append('SOLO %s %s %s' % (n, 'qualified lap %.2f minclr %.1f' % q if q else 'not qualified', 'kept (lap within +0.20 s of the parent)' if good else 'dropped')); ok += [(q[0], n)] if good else []
o.append('TWO ' + ' '.join('R19%s_%s=%s' % (b, n, paths[n]) for _, n in sorted(ok)[:2]))
open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))
EOF
  TWO=$(awk '$1=="TWO"{$1=""; print}' "$D/solo_$b.txt")
  if [ -z "${TWO// /}" ]; then cp "$D/solo_$b.txt" "$D/pick_$b.txt"; echo "PICK_$b none (no candidate passes the solo rule)" >> "$D/pick_$b.txt"; note "PICK $b none (solo)"; keep; return 0; fi
  two "c$b" $TWO
  note "EVAL2 $b dev2: $(tail -1 "$D/c${b}_dev2_run.txt") off2: $(tail -1 "$D/c${b}_off2_run.txt")"
  if [ ! -s "$D/c${b}_dev2_gate.json" ] || [ ! -s "$D/c${b}_off2_gate.json" ]; then cp "$D/solo_$b.txt" "$D/pick_$b.txt"; echo "PICK_$b none (2-car gate missing, see c${b}_*_gate.txt)" >> "$D/pick_$b.txt"; note "PICK $b none (gate)"; keep; return 0; fi
  "$PY" - "$D/solo_$b.txt" "$D/p_dev2_gate.json" "$D/p_off2_gate.json" "$D/c${b}_dev2_gate.json" "$D/c${b}_off2_gate.json" "$D/pick_$b.txt" "$b" "$nm" >> "$LOG" 2>&1 <<'EOF'
import json, sys
solo, pd2, po2, cd2, co2, outf, b, pname = sys.argv[1:9]
g = lambda f: json.load(open(f))['drivers']
P2, PO, C2, CO = g(pd2), g(po2), g(cd2), g(co2); p, q = P2[pname], PO[pname]; o = open(solo).read().splitlines(); best = []
fmt = lambda n, d, e: '%s dev2 done %d/%d contact %d wall %d | off2 done %d/%d contact %d wall %d' % (n, d['done'], d['n'], d['contact'], d['wall'], e['done'], e['n'], e['contact'], e['wall'])
lap = {l.split()[1]: float(l.split(' lap ')[1].split()[0]) for l in o if l.startswith('SOLO') and ' qualified lap ' in l}
def gaps(f, n):      # report only: how close the cars came in the off2 runs and whether the ego went past the lead car
    try:
        R = [r for r in json.load(open(f.replace('_gate.json', '.json')))['results'] if r['label'].split('|')[1] == n and r.get('opp')]
        mg = sorted(float(r['mingap']) for r in R if r.get('mingap') is not None)
        ps = sum(1 for r in R if r.get('progress_m') is not None and r.get('gap0') is not None and float(r['progress_m']) - float(r.get('opp_prog') or 0.) > float(r['gap0']) + 1.)
        return 'GAP2 %s off2 lead-car runs %d: closest centre distance min %.2f median %.2f m, went past the lead car in %d, lead car hit a wall in %d' % (
            n, len(R), mg[0], mg[len(mg) // 2], ps, sum(bool(r.get('opp_dead')) for r in R))
    except Exception as e: return 'GAP2 %s report failed: %r' % (n, e)
o.append('PARENT2 ' + fmt(pname, p, q)); o.append(gaps(po2, pname))
for n in sorted(C2):
    d, e = C2[n], CO.get(n)
    if e is None: continue
    ok = e['done'] >= q['done'] and e['contact'] <= q['contact'] and d['done'] >= p['done'] and d['wall'] + e['wall'] <= p['wall'] + q['wall']
    gain = (d['done'] + e['done']) - (p['done'] + q['done'])
    o.append('CAND2 ' + fmt(n, d, e) + ' | %s, gain %+d runs' % ('eligible' if ok else 'not eligible', gain)); o.append(gaps(co2, n))
    if ok and gain > 0: best.append((-gain, d['contact'] + e['contact'], lap.get(n.split('_', 1)[1], 99.), n))
o.append('PICK_%s %s' % (b, min(best)[3] if best else 'none'))
open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))
EOF
  PK=$(awk -v k="PICK_$b" '$1==k{print $2}' "$D/pick_$b.txt")
  note "PICK $b ${PK:-?} | $(grep '^PARENT2' "$D/pick_$b.txt") | $(grep '^CAND2' "$D/pick_$b.txt" | tr '\n' ';')"
  if [ -n "$PK" ] && [ "$PK" != none ]; then
    sl=${PK#R19${b}_}; sx=$(awk -F= -v l="$sl" '$1==l{print $2}' "$D/cands_$b.txt")
    if [ -s "$sx" ]; then cp "$sx" "$OUTF/models/final_out_R19${b}_${sl}.ts"; (cd "$OUTF/models" && sha256sum -- *.ts > SHA256SUMS); note "MODEL final_out_R19${b}_${sl}.ts $(sha256sum "$sx" | awk '{print $1}') ($PK)"
    else note "MODEL $b missing $sx"; fi
  fi
  keep
}
note "W019 start rounds $ROUNDS branches [$BRANCHES] wk $WK gpu_frac $GPUFRAC map $MZK_MAP"
for f in "$F_PT" "$F_TS" "$F_T" "$F_RES" "$S_PT" "$S_TS" "$S_T" "$S_RES"; do [ -s "$f" ] || fin "STOP missing input $f"; done
for i in 1 2 3 4 5; do for d in "$F_DD" "$S_DD"; do [ -s "$d/r$i/episodes.json" ] || fin "STOP missing data $d/r$i/episodes.json"; done; done
[ "$(sha256sum "$F_TS" | awk '{print $1}')" = "$F_SHA" ] || fin "STOP sha256 of R17f differs"
[ "$(sha256sum "$S_TS" | awk '{print $1}')" = "$S_SHA" ] || fin "STOP sha256 of R17s differs"
echo '{"tag": "W019", "plants": ["C3", "C4"]}' > "$D/plants.json"
echo '{"tag": "W019_all", "plants": ["C1", "C2", "C3", "C4"]}' > "$D/plants_all.json"
# A: the two parents on both 2-car sets
two p "R17f=$F_TS" "R17s=$S_TS"
note "PARENT2 dev2: $(tail -1 "$D/p_dev2_run.txt") off2: $(tail -1 "$D/p_off2_run.txt")"
for st in dev2 off2; do grep -o '"driver": "[^"]*", "n": [0-9]*, "done": [0-9]*, "contact": [0-9]*, "wall": [0-9]*, "stalled": [0-9]*' "$D/p_${st}_gate.txt" | while read -r l; do note "PARENT2 $st $l"; done; done
[ -s "$D/p_dev2_gate.json" ] && [ -s "$D/p_off2_gate.json" ] || fin "STOP parent 2-car gate missing (see p_dev2_gate.txt / p_off2_gate.txt)"
keep
# B: one branch per parent
for b in $BRANCHES; do
  case $b in
    f) branch f R17f "$F_PT" "$F_TS" "$F_T" "$F_DD" 301850000 "$F_RES" S_r5@L8.0@none ;;
    s) branch s R17s "$S_PT" "$S_TS" "$S_T" "$S_DD" 301860000 "$S_RES" S_r4@L8.0@none ;;
  esac
done
PKS=""; for b in $BRANCHES; do PKS="$PKS PICK_$b $(awk -v k="PICK_$b" '$1==k{print $2}' "$D/pick_$b.txt" 2>/dev/null)"; done
fin "$PKS"
