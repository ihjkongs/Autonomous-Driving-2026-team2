#!/usr/bin/env bash
# W021 branch c (laptop): same pace as branch a, more room at the hairpin exit (s 41-45), where branch a's students pass within 3-6 cm. Starts from Oa8 after w021.sh has ended.
# Teacher Tc: line F, planning Ku 0.12, bend (s 6-13) 0.135, S (19-28) 0.15, hairpin (35-40.5) 0.1275, hairpin exit (40.5-45) 0.17. Rules: mzK_w021 solo / pick, unchanged.
set -u
O=$RUN/out/w021; P=$O/progress.txt; WK=${WK:-12}; NR=${NR:-6}; say() { echo "$(date '+%F %T') $*" | tee -a "$P"; }
until grep -q W021_END "$P"; do sleep 5; done
"$PY" mzK_w021.py teachers "$O/teach" "Tc=$O/lines/F.npz,2,1.667,.12,7.5,z6:13:.135,z19:28:.15,z35:40.5:.1275,z40.5:45:.17" > "$O/teacher_c.txt" || exit 2
CFG=$("$PY" - "$O/cfg_a.json" "$O/teach/Tc.json" "$MZK_W/dOa/students/S_r8.pt" "$MZK_W/dOa/ts/S_r8.ts" <<'PYEOF'
import json, sys
c = json.load(open(sys.argv[1])); c.update(teacher_file=sys.argv[2], init_path=sys.argv[3], init_ts=sys.argv[4], sub='dOc', seed_base=301920000, beta={"1": 0.2, "default": 0.0}); print(json.dumps(c))
PYEOF
)
echo "$CFG" > "$O/cfg_c.json"; say "DAGGER c start (teacher Tc, $NR rounds from Oa8)"; "$PY" mzK_w021.py dagger 1 "$NR" "$CFG" > "$O/dagger_c.log" 2>&1; say "DAGGER c end rc $?"
D=""; for t in $(ls -v "$MZK_W/dOc/ts/"S_r*.ts); do r=$(basename "$t" .ts); r=${r#S_r}; [ "$r" -ge 2 ] && D="$D Oc$r=$t"; done; B="R19s=$O/R19s.ts Oa8=$MZK_W/dOa/ts/S_r8.ts"
"$PY" mzK_w021.py jobs "$O/jobs_sc.json" 8.0 C3,C4,C3r,C4r,M1r,M2r n,d,e $B $D > /dev/null; "$PY" mzK_w021.py run "$O/res_sc.json" "$WK" 3 301951,301952,301953 "$O/jobs_sc.json" > "$O/run_sc.txt" 2>&1; "$PY" mzK_w021.py solo "$O/solo_c.txt" "$O/res_sc.json" 3 > /dev/null; say "SOLO c $(cut -c1-34 "$O/solo_c.txt" | tr '\n' ';')"
T2=""; for n in $(awk '$1=="TWO"{$1=""; print}' "$O/solo_c.txt"); do T2="$T2 $(echo $B $D | tr ' ' '\n' | grep "^$n=")"; done; [ -n "${T2// /}" ] || { say "PICK c none"; say W021C_END; exit 0; }
"$PY" mzK_w021.py two "$O/jobs_2c.json" e R19s=$O/R19s.ts $T2 > /dev/null; "$PY" mzK_w021.py run2 "$O/res_2c.json" "$WK" 3 301941,301942 "$O/jobs_2c.json" > "$O/run_2c.txt" 2>&1; "$PY" mzK_w021.py pick "$O/pick_c.txt" "$O/res_sc.json" "$O/res_2c.json" > /dev/null; say "$(tail -1 "$O/pick_c.txt")"; say W021C_END
