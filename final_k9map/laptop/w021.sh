#!/usr/bin/env bash
# W021 (laptop, user order 2026-12-16 21:09 KST): fastest OUTER-route policy from R19s. Branch a = safe pace (bend and S planned at Ku 0.15, hairpins 0.135),
# branch b = full pace (bend 0.135, S 0.15, the rest 0.12) from branch a's last student. Rules: mzK_w021 solo / pick, fixed before any student result.
# usage: w021.sh   (needs env.sh of the laptop run folder sourced: RUN PY MZK_MAP MZK_W; cwd = package src/f1tenth). Judge seeds 3099xx are not used.
set -u
O=$RUN/out/w021; L=$O/lines; WK=${WK:-12}; RA=${RA:-8}; RB=${RB:-5}; NE=${NE:-96}; BR=${BR:-"a b"}; P=$O/progress.txt
say() { echo "$(date '+%F %T') $*" | tee -a "$P"; }
GF=$("$PY" -c "import torch; print(round(min(0.9, 2.6e9 / torch.cuda.get_device_properties(0).total_memory), 3))")
"$PY" mzK_w021.py teachers "$O/teach" "Ta=$L/F.npz,2,1.667,.12,7.5,z6:13:.15,z19:28:.15,z35:44:.135" "Tb=$L/F.npz,2,1.667,.12,7.5,z6:13:.135,z19:28:.15" > "$O/teachers.txt" || exit 2
"$PY" mzK_w021.py jobs "$O/jobs_T.json" 8.0 C3,C4,C3r,C4r,M1r,M2r n,d,e $(cat "$O/teachers.txt") > /dev/null; "$PY" mzK_w021.py run "$O/res_T.json" "$WK" 3 301951 "$O/jobs_T.json" > "$O/run_T.txt" 2>&1; "$PY" mzK_w021.py rank "$O/rank_T.txt" "$O/res_T.json" > /dev/null; say "TEACHERS $(tr '\n' ';' < "$O/rank_T.txt")"
branch() {      # branch NAME TEACHER INIT.pt INIT.ts ROUNDS BETA SEED0
  local b=$1 CFG; CFG=$("$PY" - "$O/teach/$2.json" "$3" "$4" "$GF" "dO$b" "$7" "$6" "$MZK_MAP" "$NE" "$WK" <<'PYEOF'
import json, sys
t, pt, ts, g, sub, sb, beta, m, ne, wk = sys.argv[1:11]
print(json.dumps({"combo": "K9", "upd": 5000, "lr": 0.0001, "bs": 256, "teacher_file": t, "tm_share": 0.1, "limits": [8.0], "laps": 3, "n_ep": int(ne), "n_workers": int(wk), "lon_real_p": 0.6,
                  "recent_w": 2.0, "p_rand": 0.5, "beta": json.loads(beta), "init": "X9", "init_path": pt, "init_ts": ts, "rounds_used": None, "p_sd": 0.3, "sub": sub,
                  "lon_wide_p": 0.5, "seed_base": int(sb), "gpu_frac": float(g), "w_tc": 0.0, "devq_seeds": "301801", "min_free_gb": 20, "p_opp": 0.6, "opp_stop": "priv", "follow": {"lat_max": 1.2},
                  "opp_spec": {"lat_run": 0.35}, "extra_dirs": [], "maps": {m + "_n": 0.4, m: 0.3, m + "_e": 0.3},
                  "plant_dr": {"Ku": [0.08, 0.15], "b": [-0.03, 0.02], "k": [1.11, 1.25], "loss": [0.94, 1.0], "p_delay": 0.3, "p_loss": 0.7, "s": [1.0, 1.07], "steer_tau": [0.03, 0.07]}}))
PYEOF
)
  echo "$CFG" > "$O/cfg_$b.json"; say "DAGGER $b start (teacher $2, $5 rounds x $NE episodes)"; "$PY" mzK_w021.py dagger 1 "$5" "$CFG" > "$O/dagger_$b.log" 2>&1; say "DAGGER $b end rc $?"
}
evalb() {      # evalb NAME MIN_ROUND : all students of the branch from MIN_ROUND on
  local b=$1 D="" t r; for t in $(ls -v "$MZK_W/dO$b/ts/"S_r*.ts); do r=$(basename "$t" .ts); r=${r#S_r}; [ "$r" -ge "$2" ] && D="$D O$b$r=$t"; done
  local R19=$RUN/out/w021/R19s.ts; "$PY" mzK_w021.py jobs "$O/jobs_s$b.json" 8.0 C3,C4,C3r,C4r,M1r,M2r n,d,e R19s=$R19 $D > /dev/null; "$PY" mzK_w021.py run "$O/res_s$b.json" "$WK" 3 301951,301952,301953 "$O/jobs_s$b.json" > "$O/run_s$b.txt" 2>&1
  "$PY" mzK_w021.py solo "$O/solo_$b.txt" "$O/res_s$b.json" 3 > /dev/null; say "SOLO $b $(cut -c1-40 "$O/solo_$b.txt" | tr '\n' ';')"
  local T2="" n; for n in $(awk '$1=="TWO"{$1=""; print}' "$O/solo_$b.txt"); do T2="$T2 $(echo $D | tr ' ' '\n' | grep "^$n=")"; done
  [ -n "${T2// /}" ] || { say "PICK $b none (nobody passes the solo rule)"; return 0; }
  "$PY" mzK_w021.py two "$O/jobs_2$b.json" e R19s=$R19 $T2 > /dev/null; "$PY" mzK_w021.py run2 "$O/res_2$b.json" "$WK" 3 301941,301942 "$O/jobs_2$b.json" > "$O/run_2$b.txt" 2>&1; "$PY" mzK_w021.py pick "$O/pick_$b.txt" "$O/res_s$b.json" "$O/res_2$b.json" > /dev/null; say "$(tail -1 "$O/pick_$b.txt")"
}
for b in $BR; do case $b in
  a) branch a Ta "$O/R19s_from_ts.pt" "$O/R19s.ts" "$RA" '{"1": 0.6, "2": 0.3, "default": 0.0}' 301890000; evalb a 3 & ;;
  b) l=$(ls -v "$MZK_W/dOa/students/"S_r*.pt | tail -1); branch b Tb "$l" "$MZK_W/dOa/ts/$(basename "$l" .pt).ts" "$RB" '{"1": 0.3, "default": 0.0}' 301900000; wait; evalb b 2 ;;
esac; done
wait; say "W021_END"
