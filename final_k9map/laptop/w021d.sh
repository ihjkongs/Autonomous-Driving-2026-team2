#!/usr/bin/env bash
# W021 branch d (laptop, DRAFT: start only after the user's approval): R21 retrained for a command ramp limit of 8/8 instead of 4/7. Same line F, same zones, same rules (mzK_w021 solo / pick); starts from R21 (= dOc S_r5).
# Teachers: the R21 plan (acc 4, dec 5) and harder braking (dec 6, 7, 8); the fastest one that completes every run with >= 5 cm is used (rule fixed 2026-12-17 01:1x KST, before any result). None passes -> stop.
# usage: w021d.sh        (env.sh sourced, cwd = package src/f1tenth). No registration, no deploy change.
set -u
export W21_RAMP=${RAMP:-8,8}; O=$RUN/out/w021; D=$O/ramp88; P=$D/progress.txt; WK=${WK:-12}; NR=${NR:-6}; mkdir -p "$D"; say() { echo "$(date '+%F %T') $*" | tee -a "$P"; }
R21=$MZK_W/dOc/ts/S_r5.ts; R19=$O/R19s.ts; Z=.12,7.5,z6:13:.135,z19:28:.15,z35:40.5:.1275,z40.5:45:.17; L=$O/lines/F.npz; X="$PY mzK_ramp.py"
$X teachers "$D/teach" "Td5=$L,2,1.667,$Z" "Td6=$L,2,2,$Z" "Td7=$L,2,2.333,$Z" "Td8=$L,2,2.667,$Z" > "$D/teachers.txt" || exit 2
$X jobs "$D/jobs_T.json" 8.0 C3r,C4r,M1r,M2r n,d,e $(cat "$D/teachers.txt") > /dev/null || exit 2
[ "${DRY:-0}" = 1 ] && { echo "dry run: teachers and jobs written, nothing driven"; exit 0; }
say "W021d start ramp $W21_RAMP"; $X run "$D/res_T.json" "$WK" 3 301951 "$D/jobs_T.json" > "$D/run_T.txt" 2>&1; $X rank "$D/rank_T.txt" "$D/res_T.json" > /dev/null; say "TEACHERS $(tr '\n' ';' < "$D/rank_T.txt")"
T=$("$PY" - "$D/rank_T.txt" <<'PYEOF'
import re, sys
for l in open(sys.argv[1]):
    if l.split()[1] == 'ok' and min(map(float, re.findall(r'clr (-?[\d.]+)', l))) >= 5: print(l.split('@')[0]); break
PYEOF
)
[ -n "$T" ] || { say "PICK d none (no teacher passes)"; say W021D_END; exit 0; }
"$PY" - "$O/cfg_c.json" "$D/teach/$T.json" "$MZK_W/dOc/students/S_r5.pt" "$R21" > "$D/cfg_d.json" <<'PYEOF'
import json, sys
c = json.load(open(sys.argv[1])); c.update(teacher_file=sys.argv[2], init_path=sys.argv[3], init_ts=sys.argv[4], sub='dOd', seed_base=301930000, beta={"1": 0.3, "default": 0.0}); print(json.dumps(c))
PYEOF
say "DAGGER d start (teacher $T, $NR rounds from R21)"; $X dagger 1 "$NR" "$(cat "$D/cfg_d.json")" > "$D/dagger_d.log" 2>&1; say "DAGGER d end rc $?"
S=""; for t in $(ls -v "$MZK_W/dOd/ts/"S_r*.ts); do r=$(basename "$t" .ts); r=${r#S_r}; [ "$r" -ge 2 ] && S="$S Od$r=$t"; done; B="R19s=$R19 R21=$R21"
$X jobs "$D/jobs_s.json" 8.0 C3,C4,C3r,C4r,M1r,M2r n,d,e $B $S > /dev/null; $X run "$D/res_s.json" "$WK" 3 301951,301952,301953 "$D/jobs_s.json" > "$D/run_s.txt" 2>&1; $X solo "$D/solo.txt" "$D/res_s.json" 3 > /dev/null; say "SOLO d $(cut -c1-34 "$D/solo.txt" | tr '\n' ';')"
T2=""; for n in $(awk '$1=="TWO"{$1=""; print}' "$D/solo.txt"); do T2="$T2 $(echo $B $S | tr ' ' '\n' | grep "^$n=")"; done; [ -n "${T2// /}" ] || { say "PICK d none"; say W021D_END; exit 0; }
$X two "$D/jobs_2.json" e R19s=$R19 $T2 > /dev/null; $X run2 "$D/res_2.json" "$WK" 3 301941,301942 "$D/jobs_2.json" > "$D/run_2.txt" 2>&1; $X pick "$D/pick.txt" "$D/res_s.json" "$D/res_2.json" > /dev/null; say "$(tail -1 "$D/pick.txt")"
# the pick against R21 on the vehicle fitted to the car's drives (W023b condition), each at 4/7 and 8/8: lap, first-bend clearance, speed at s 6
N=$(awk '$1=="PICK"{print $2}' "$D/pick.txt"); [ -n "$N" ] && [ "$N" != none ] && { G=$(echo $S | tr ' ' '\n' | grep "^$N="); "$PY" mzK_w023b.py jobs "$D/jobs_f0.json" "$O/../../w023b_cond.json" R21=$R21 $G > /dev/null
  "$PY" -c "import json,sys; J=[j for j in json.load(open(sys.argv[1])) if j['act']=='car' or j['act']==3.3]; J=[j for j in J if j['erpm']==3350 and (j['acc'],j['dec']) in ((4.,7.),(8.,8.))]; json.dump(J,open(sys.argv[2],'w')); print(len(J))" "$D/jobs_f0.json" "$D/jobs_f.json"
  "$PY" mzK_w023b.py run "$D/res_f.json" "$WK" 3 301961,301962 "$D/jobs_f.json" > "$D/run_f.txt" 2>&1; "$PY" mzK_w023b.py table "$D/table_f.txt" "$D/res_f.json" > /dev/null; say "FIELD MODEL table $D/table_f.txt"; }
say W021D_END
