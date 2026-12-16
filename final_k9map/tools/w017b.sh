#!/usr/bin/env bash
# W017b: W017 from the teacher stage on, with the measured plant (C1/C2, Ku 0.148) planning and randomising, and teachers that must pass on all of C1-C4.
# Written on the laptop 2026-12-16 15:5x KST for orders/W017b_out_measured_plant_dagger.md; lab WSL only, after W017 has ended.
# Why: on the corrected map C1/C2 fail the two clean field runs at hairpin pinch points by 1-2 cm (the map reads 3-10 cm tighter than the car's own
# LiDAR there), so W017 fell back to C4, which turns 7-23 % better than the real car at 4-5.5 m/s - the speed of the limit 8 crash corner.
# Rules are in the order (fixed before any W017b result). Judge seeds 3099xx are not used. Overlay code is W017's (commit 6091d85), nothing new.
# Needs exported: RUN PY SRC MZK_W MZK_MAP OUTF WK, env_pkg.sh sourced.
set -u
OUTF=${OUTF:?OUTF required}; ROUNDS=${ROUNDS:-7}; WK=${WK:-4}; SUB=dN; SEED0=${SEED0:-301830000}
[ "${MZK_MAP:-}" = FinalIsland_20261216_out ] || { echo '[STOP] MZK_MAP must be FinalIsland_20261216_out'; exit 2; }
D=$RUN/out/w017b; LOG=$RUN/logs/w017b.log; mkdir -p "$D/teach" "$OUTF"
W16=$HOME/projects/final_k9map_runs/W016; W17=$HOME/projects/final_k9map_runs/W017/out/w017
R16PT=$W16/out/dagger/dR/students/S_r6.pt; R16TS=$W16/out/dagger/dR/ts/S_r6.ts
BASET=$W16/out/w016/teach/T_R1.json; NL=$W17/line_new.npz; FA=$W17/res_a.json
SEEDS=301951,301952,301953
cd "$SRC" || exit 2
GPUFRAC=${GPUFRAC:-$("$PY" -c "import torch; print(round(min(0.9, 2.4e9 / torch.cuda.get_device_properties(0).total_memory), 3))")}
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
note() { echo "$(date '+%F %T') $*" >> "$OUTF/w017b_progress.txt"; say "$*"; }
fin() { cp "$D"/*.txt "$D"/*.json "$OUTF/" 2>> "$LOG"; cp "$D/teach/"*.json "$OUTF/" 2>> "$LOG"; note "W017B_END $*"; exit 0; }
note "W017b start rounds $ROUNDS seed0 $SEED0 wk $WK gpu_frac $GPUFRAC map $MZK_MAP"
for f in "$R16PT" "$R16TS" "$BASET" "$NL" "$FA" "$W17/teach/T0.json" "$W17/teach/T2.json" "$W17/teach/T4.json" "$W17/teach/T6.json"; do [ -s "$f" ] || fin "STOP missing input $f"; done
# B: 8 teachers planned for the measured plant (T0-T7: old/new line x vmax 6/7 x plan Ku 0.148/0.178) + W017's four Ku 0.12 teachers (K0 K2 K4 K6), on C1-C4
echo '{"tag": "W017b", "plants": ["C1", "C2"]}' > "$D/plants.json"
echo '{"tag": "W017_all", "plants": ["C1", "C2", "C3", "C4"]}' > "$D/plants_all.json"
TJ=$("$PY" mzK_w017.py teachers "$D/teach" "$BASET" "$NL" "$D/plants.json" 2> "$D/teachers.txt") || fin "STOP teachers failed"
for i in 0 2 4 6; do cp "$W17/teach/T$i.json" "$D/teach/K$i.json"; TJ="$TJ K$i=teacher:$D/teach/K$i.json"; done
"$PY" mzK_calib.py jobs_eval "$D/jobs_t.json" "$D/plants_all.json" 8.0 $TJ >> "$LOG" 2>&1
"$PY" mzK_w017.py run "$D/res_t.json" "$WK" 5 "$SEEDS" "$D/jobs_t.json" > "$D/run_t.txt" 2>&1
"$PY" mzK_w017.py table "$D/table_t.txt" "$D/res_t.json" >> "$LOG" 2>&1
"$PY" - "$D/res_t.json" "$D/tpick.txt" >> "$LOG" 2>&1 <<'EOF'
import json, sys
import mzK_calib as C, mzK_w017 as W
D = C._by(json.load(open(sys.argv[1]))['results']); names = sorted({d for p in D for d in D[p]}); o = []; ch = None
for rule, pl in (('all', W.ALL), ('c1c2', ('C1', 'C2'))):      # fastest teacher that passes on all four plants; none -> on the measured plant only
    c = []
    for dn in names:
        q = W._q(D, pl, dn, W.TEACH_CLR); o.append('%-4s %-14s %s' % (rule, dn, 'pass lap %.2f clr %.1f' % q if q else 'fail')); c += [(q[0], dn.split('@')[0])] if q else []
    if c and ch is None: ch = (min(c)[1], rule)
o.append('TCHOICE %s %s' % (ch or ('none', '-'))); open(sys.argv[2], 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))
EOF
TCH=$(awk '$1=="TCHOICE"{print $2}' "$D/tpick.txt")
note "TEACHER $(head -1 "$D/run_t.txt") -> $(grep '^TCHOICE' "$D/tpick.txt")"
cp "$D"/table_t.txt "$D"/tpick.txt "$D"/teachers.txt "$OUTF/" 2>> "$LOG"
[ -n "$TCH" ] && [ "$TCH" != none ] && [ -s "$D/teach/$TCH.json" ] || fin "STOP no_teacher"
# C: DAgger from R16 on the corrected map, vehicle randomisation about the measured plant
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
# D: candidates on all four plants, limits 8 / 6 / 5
"$PY" mzK_select.py cands "$MZK_W/$SUB/rounds.json" 4 > "$D/cands.txt" 2>> "$LOG"
[ -s "$D/cands.txt" ] || fin "STOP no_cands (no round >= 3 with every quick check complete)"
"$PY" mzK_calib.py jobs_eval "$D/jobs_e.json" "$D/plants_all.json" 8.0,6.0,5.0 $(cat "$D/cands.txt") >> "$LOG" 2>&1
"$PY" mzK_w017.py run "$D/res_e.json" "$WK" 5 "$SEEDS" "$D/jobs_e.json" > "$D/run_e.txt" 2>&1
"$PY" mzK_w017.py table "$D/table_e.txt" "$D/res_e.json" >> "$LOG" 2>&1
"$PY" mzK_w017.py pick "$D/pick.txt" "$D/res_e.json" "$FA" >> "$LOG" 2>&1
PK=$(awk '$1=="PICK"{print $2}' "$D/pick.txt")
note "EVAL $(head -1 "$D/run_e.txt") -> $(grep '^REF' "$D/pick.txt" | tr '\n' ';') PICK ${PK:-?}"
[ -n "$PK" ] && [ "$PK" != none ] || fin "PICK none"
# E: model copy + 2-car dev2 against R16 (report only)
SL=${PK%%@*}; SX=$(awk -F= -v l="$SL" '$1==l{print $2}' "$D/cands.txt")
mkdir -p "$OUTF/models"; cp "$SX" "$OUTF/models/final_out_R17b_${SL}.ts"; (cd "$OUTF/models" && sha256sum -- *.ts > SHA256SUMS)
cp "$D"/*.txt "$OUTF/" 2>> "$LOG"; note "MODEL final_out_R17b_${SL}.ts $(awk '{print $1}' "$OUTF/models/SHA256SUMS" | head -1) (dev2 follows)"
"$PY" mzK_opp.py jobs "$D/jobs_dev2.json" dev2 K9 PF,TM "R17b_$SL=$SX" "REF=$R16TS" STOP=lidar >> "$LOG" 2>&1
"$PY" mzK_opp.py run "$D/dev2.json" "$WK" 3 301941,301942 "$D/jobs_dev2.json" > "$D/dev2_run.txt" 2>&1
"$PY" mzK_opp.py gate "$D/dev2_gate.json" "$D/dev2.json" > "$D/dev2_gate.txt" 2>&1
fin "PICK $PK $(awk '{print $1}' "$OUTF/models/SHA256SUMS" | head -1)"
