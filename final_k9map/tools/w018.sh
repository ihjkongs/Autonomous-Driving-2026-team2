#!/usr/bin/env bash
# W018: corrected map, validated plants C3/C4. (1) a teacher that takes the fast corners slower (plan Ku 0.15: T1 T3 T5 T7 of W017) -> DAgger from
# R16 -> "SAFE" students; (2) W017's students ("FAST", teacher T2 plan Ku 0.12) judged by the same rule. Both picks are exported and run 2-car dev2.
# Written on the laptop 2026-12-16 16:0x KST for orders/W018_out_safe_corner_dagger.md; lab WSL only. Replaces the withdrawn W017b draft.
# Why: heading changes of the real car over 0.5 s windows match C3 (measured/predicted 0.96-1.17 by speed), C1 predicts 2-33 % too little turning,
# so W017's gate on C1/C2 was too strict and its plant choice (C4) was right. The limit 8 crash corner is taken at about 1.0 g (limit 5: 0.87 g).
# Rules are in the order (fixed before any W018 result). Judge seeds 3099xx are not used. Overlay code is W017's (commit 6091d85), nothing new.
# Needs exported: RUN PY SRC MZK_W MZK_MAP OUTF WK, env_pkg.sh sourced.
set -u
OUTF=${OUTF:?OUTF required}; ROUNDS=${ROUNDS:-5}; WK=${WK:-4}; SUB=dP; SEED0=${SEED0:-301840000}
[ "${MZK_MAP:-}" = FinalIsland_20261216_out ] || { echo '[STOP] MZK_MAP must be FinalIsland_20261216_out'; exit 2; }
D=$RUN/out/w018; LOG=$RUN/logs/w018.log; mkdir -p "$D/teach" "$OUTF"
W16=$HOME/projects/final_k9map_runs/W016; W17=$HOME/projects/final_k9map_runs/W017/out/w017
R16PT=$W16/out/dagger/dR/students/S_r6.pt; R16TS=$W16/out/dagger/dR/ts/S_r6.ts
FA=$W17/res_a.json; FE=$W17/res_e.json; FC=$W17/cands.txt
SEEDS=301951,301952,301953
cd "$SRC" || exit 2
GPUFRAC=${GPUFRAC:-$("$PY" -c "import torch; print(round(min(0.9, 2.4e9 / torch.cuda.get_device_properties(0).total_memory), 3))")}
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
note() { echo "$(date '+%F %T') $*" >> "$OUTF/w018_progress.txt"; say "$*"; }
fin() { cp "$D"/*.txt "$D"/*.json "$OUTF/" 2>> "$LOG"; note "W018_END $*"; exit 0; }
pick() {      # PICK_SAFE (this run's students) and PICK_FAST (W017's students): fastest setting with every run complete and >= 8 cm on C3 and C4
"$PY" - "$1" "$FE" "$FA" "$D/pick.txt" >> "$LOG" 2>&1 <<'EOF'
import json, os, sys
import mzK_calib as C, mzK_w017 as W
new, w17, fieldf, outf = sys.argv[1:5]; G = ('C3', 'C4'); F = C._by(json.load(open(fieldf))['results']); o = []
lp = [r['lap'] for r in (W._row(F.get(p, {}).get('R16@L5.0@none', [])) for p in G) if r['lap']]; ref = max(lp) if lp else None; o.append('REF R16@L5.0@none on C3/C4: lap %s' % ('%.2f' % ref if ref else '-'))
for fam, f in (('SAFE', new), ('FAST', w17)):
    c = []
    if os.path.isfile(f):
        D = C._by(json.load(open(f))['results'])
        for dn in sorted({d for p in D for d in D[p]}):
            q = W._q(D, G, dn, W.PICK_CLR); x = [W._row(D.get(p, {}).get(dn, [])) for p in ('C1', 'C2')]
            o.append('%s CAND %-18s %s | C1 %d/%d C2 %d/%d (report only)' % (fam, dn, 'qualified lap %.2f minclr %.1f' % q if q else 'not qualified', x[0]['ok'], x[0]['n'], x[1]['ok'], x[1]['n'])); c += [(q[0], dn)] if q and (ref is None or q[0] < ref) else []
    o.append('PICK_%s %s' % (fam, '%s %.2f' % (min(c)[1], min(c)[0]) if c else 'none'))
open(outf, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))
EOF
}
note "W018 start rounds $ROUNDS seed0 $SEED0 wk $WK gpu_frac $GPUFRAC map $MZK_MAP"
for f in "$R16PT" "$R16TS" "$FA" "$FE" "$FC" "$W17/line_new.npz" "$W17/teach/T1.json" "$W17/teach/T2.json" "$W17/teach/T3.json" "$W17/teach/T5.json" "$W17/teach/T7.json"; do [ -s "$f" ] || fin "STOP missing input $f"; done
# B: the four plan-Ku-0.15 teachers of W017 (and T2 for comparison) on C3 and C4, limit 8
echo '{"tag": "W018", "plants": ["C3", "C4"]}' > "$D/plants.json"
echo '{"tag": "W017_all", "plants": ["C1", "C2", "C3", "C4"]}' > "$D/plants_all.json"
TJ=""; for i in 1 2 3 5 7; do cp "$W17/teach/T$i.json" "$D/teach/T$i.json"; TJ="$TJ T$i=teacher:$D/teach/T$i.json"; done
"$PY" mzK_calib.py jobs_eval "$D/jobs_t.json" "$D/plants.json" 8.0 $TJ >> "$LOG" 2>&1
"$PY" mzK_w017.py run "$D/res_t.json" "$WK" 5 "$SEEDS" "$D/jobs_t.json" > "$D/run_t.txt" 2>&1
"$PY" mzK_w017.py table "$D/table_t.txt" "$D/res_t.json" >> "$LOG" 2>&1
"$PY" - "$D/res_t.json" "$D/tpick.txt" >> "$LOG" 2>&1 <<'EOF'
import json, sys
import mzK_calib as C, mzK_w017 as W
D = C._by(json.load(open(sys.argv[1]))['results']); o = []; c = []
for n in ('T1', 'T3', 'T5', 'T7', 'T2'):      # T2 (plan Ku 0.12, W017's teacher) is listed for comparison and cannot be chosen
    q = W._q(D, ('C3', 'C4'), n + '@L8.0@none', W.TEACH_CLR); o.append('%s %s' % (n, 'pass lap %.2f clr %.1f' % q if q else 'fail')); c += [(q[0], n)] if q and n != 'T2' else []
o.append('TCHOICE %s' % (min(c)[1] if c else 'none')); open(sys.argv[2], 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))
EOF
TCH=$(awk '$1=="TCHOICE"{print $2}' "$D/tpick.txt")
note "TEACHER $(head -1 "$D/run_t.txt") -> TCHOICE ${TCH:-?}"
cp "$D"/table_t.txt "$D"/tpick.txt "$OUTF/" 2>> "$LOG"
if [ -n "$TCH" ] && [ "$TCH" != none ] && [ -s "$D/teach/$TCH.json" ]; then
  # C: DAgger from R16 on the corrected map
  DR=$("$PY" mzK_w017.py plant_dr "$D/plants.json")
  CFG=$("$PY" - "$D/teach/$TCH.json" "$R16PT" "$R16TS" "$GPUFRAC" "$SUB" "$SEED0" "$DR" <<'EOF'
import json, sys
t, pt, ts, g, sub, sb, dr = sys.argv[1:8]
print(json.dumps({"combo": "K9", "upd": 5000, "lr": 0.0001, "bs": 256, "teacher_file": t, "tm_share": 0.1, "limits": [8.0], "laps": 3, "n_ep": 60,
                  "recent_w": 2.0, "p_rand": 0.5, "beta": {"1": 0.3, "default": 0.0}, "init": "X9", "init_path": pt, "init_ts": ts,
                  "rounds_used": None, "p_sd": 0.3, "sub": sub, "lon_wide_p": 0.5, "seed_base": int(sb), "workers": 3, "gpu_frac": float(g), "w_tc": 0.0,
                  "devq_seeds": "301801,301802", "min_free_gb": 20, "p_opp": 0.5, "opp_stop": "priv", "follow": {}, "extra_dirs": [],
                  "plant_dr": json.loads(dr)}))
EOF
)
  echo "$CFG" > "$D/cfg.json"
  note "DAGGER start teacher $TCH plant_dr $DR"
  "$PY" mzK_dagger.py rounds 1 "$ROUNDS" "$CFG" > "$D/dagger.log" 2>&1
  note "DAGGER end rc $?"
  cp "$MZK_W/$SUB/rounds.json" "$D/rounds.json" 2>> "$LOG"; grep "\[mzK/$SUB\]" "$MZK_W/progress.log" > "$D/progress_$SUB.txt" 2>> "$LOG"
  # D: candidates on all four plants, limits 8 / 6 / 5 (C3/C4 decide, C1/C2 are reported)
  "$PY" mzK_select.py cands "$MZK_W/$SUB/rounds.json" 4 > "$D/cands.txt" 2>> "$LOG"
  if [ -s "$D/cands.txt" ]; then
    "$PY" mzK_calib.py jobs_eval "$D/jobs_e.json" "$D/plants_all.json" 8.0,6.0,5.0 $(cat "$D/cands.txt") >> "$LOG" 2>&1
    "$PY" mzK_w017.py run "$D/res_e.json" "$WK" 5 "$SEEDS" "$D/jobs_e.json" > "$D/run_e.txt" 2>&1
    "$PY" mzK_w017.py table "$D/table_e.txt" "$D/res_e.json" >> "$LOG" 2>&1
    note "EVAL $(head -1 "$D/run_e.txt")"
  else note "EVAL skipped: no_cands (no round >= 3 with every quick check complete)"; fi
else note "DAGGER skipped: no_teacher"; fi
pick "$D/res_e.json"
PS=$(awk '$1=="PICK_SAFE"{print $2}' "$D/pick.txt"); PF=$(awk '$1=="PICK_FAST"{print $2}' "$D/pick.txt")
note "PICK $(grep '^REF' "$D/pick.txt"); PICK_SAFE ${PS:-?} PICK_FAST ${PF:-?}"
# E: model copies + 2-car dev2 against R16 (report only)
mkdir -p "$OUTF/models"
exp() {      # exp TAG PICK CANDS_FILE
  [ -n "$2" ] && [ "$2" != none ] || return 0
  local sl=${2%%@*}; local sx; sx=$(awk -F= -v l="$sl" '$1==l{print $2}' "$3"); [ -s "$sx" ] || { note "MODEL $1 missing $sx"; return 0; }
  cp "$sx" "$OUTF/models/final_out_R17$1_${sl}.ts"; (cd "$OUTF/models" && sha256sum -- *.ts > SHA256SUMS)
  note "MODEL final_out_R17$1_${sl}.ts $(sha256sum "$sx" | awk '{print $1}') ($2)"
  "$PY" mzK_opp.py jobs "$D/jobs_dev2_$1.json" dev2 K9 PF,TM "R17$1_$sl=$sx" "REF=$R16TS" STOP=lidar >> "$LOG" 2>&1
  "$PY" mzK_opp.py run "$D/dev2_$1.json" "$WK" 3 301941,301942 "$D/jobs_dev2_$1.json" > "$D/dev2_run_$1.txt" 2>&1
  "$PY" mzK_opp.py gate "$D/dev2_gate_$1.json" "$D/dev2_$1.json" > "$D/dev2_gate_$1.txt" 2>&1
}
exp s "$PS" "$D/cands.txt"; exp f "$PF" "$FC"
cp "$D"/*.txt "$OUTF/" 2>> "$LOG"
fin "PICK_SAFE ${PS:-none} PICK_FAST ${PF:-none}"
