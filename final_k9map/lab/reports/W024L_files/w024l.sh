#!/usr/bin/env bash
# W024L: continue DAgger from W024 student S3 with the car's motor only (30 A, 3.3 m/s2). User 2026-12-17 02:5x KST: "S3에서 30A 조건으로 이어서 학습시키자". Plan and rule: lab/reports/W024L_plan.md (fixed before any result).
# Tool = overlay mzK_w024.py at commit 9738380, unchanged; only the config differs from W024 dW: teacher, start weights, p_car 1.0, seed_base. Evaluation with W24_ACT=car only. Lab WSL only.
# Needs exported: RUN PY SRC MZK_MAP MZK_W OUTF WK, env_pkg.sh sourced. Judge seeds 3099xx are not used.
set -u
NR=8; NE=80; D=$RUN/out/w024l; LOG=$RUN/logs/w024l.log; mkdir -p "$D/teach" "$OUTF/models"; cd "$SRC" || exit 2
P=$HOME/projects/final_k9map_runs/W024; PPID_=$(cat "$P/logs/w024.pid"); PT=$P/out/dagger/dW/students/S_r3.pt; TS=$P/out/dagger/dW/ts/S_r3.ts; R21_TS=$RUN/src/final_k9map/deploy/models/final_out_R21_Oc5_S_r5.ts
export W24_ACT=car
note() { echo "$(date '+%F %T') $*" | tee -a "$OUTF/w024l_progress.txt" "$LOG"; }
keep() { cp "$D"/*.txt "$D"/cfg_*.json "$OUTF/" 2>> "$LOG"; for f in "$D"/res_*.json; do [ -s "$f" ] && gzip -c "$f" > "$OUTF/$(basename "$f").gz"; done 2>> "$LOG"; }
fin() { keep; note "W024L_END $*"; exit 0; }
M() { "$PY" mzK_w024.py "$@"; }
errs() { grep -o "errors [0-9]*" "$1" | awk '{print $2}' | tail -1; }
note "W024L waiting for W024 (pid $PPID_)"; while kill -0 "$PPID_" 2> /dev/null; do sleep 5; done
T0=$(date +%s); note "W024L start"
[ "$(sha256sum "$PT" | cut -c1-64)" = 3104c21bc6fe04e1316212edf26a4828a2daeade53cae6ceb0f18caa28ecdd63 ] && [ "$(sha256sum "$TS" | cut -c1-64)" = 676b0a307fbadfec13c28cc7b58d7690b838327d99bb1893188482b30b3f4ce9 ] && [ "$(sha256sum "$R21_TS" | cut -c1-64)" = 583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344 ] || fin "STOP sha256 of an input differs"
M check > "$D/check_out.txt" 2>&1 || fin "STOP check failed"; M teachers "$D/teach" > "$D/teachers.txt" 2>> "$LOG" || fin "STOP teachers failed"
GF=$("$PY" -c "import torch; print(round(min(0.9, 2.4e9 / torch.cuda.get_device_properties(0).total_memory), 3))")

ev() {      # ev TAG WALLS SEEDS NAME=SPEC ... : the car's motor only -> res_TAG.json pick_TAG.txt
  local t=$1 w=$2 s=$3; shift 3; M jobs "$D/jobs_$t.json" "$w" "$@" >> "$LOG" 2>&1 || return 1
  M run "$D/res_$t.json" "$WK" 3 "$s" "$D/jobs_$t.json" > "$D/run_$t.txt" 2>&1; [ "$(errs "$D/run_$t.txt")" = 0 ] || note "ERRORS in $t (run_$t.txt)"; M pick "$D/pick_$t.txt" S "car=$D/res_$t.json" >> "$LOG" 2>&1
}
branch() {      # branch SUB PREFIX TEACHER SEED_BASE : W024 cfg_dW with the changes of the plan
  local sub=$1 px=$2 t=$3 sb=$4 o="" f r
  "$PY" - "$P/out/w024/cfg_dW.json" "$D/teach/$t.json" "$PT" "$TS" "$sub" "$sb" "$GF" "$NE" > "$D/cfg_$sub.json" <<'PY' || return 1
import json, sys
c = json.load(open(sys.argv[1])); t, pt, ts, sub, sb, g, ne = sys.argv[2:9]
c.update(teacher_file=t, init_path=pt, init_ts=ts, sub=sub, seed_base=int(sb), gpu_frac=float(g), n_ep=int(ne), p_car=1.0); print(json.dumps(c))
PY
  note "DAGGER $sub teacher $t start"; M dagger 1 "$NR" "$(cat "$D/cfg_$sub.json")" > "$D/dagger_$sub.log" 2>&1; note "DAGGER $sub end rc $? students $(ls "$MZK_W/$sub/ts/" 2> /dev/null | wc -l)"
  grep "\[mzK/$sub\]" "$MZK_W/progress.log" > "$D/progress_$sub.txt" 2>> "$LOG"; tail -5 "$D/dagger_$sub.log" > "$D/dagger_${sub}_tail.txt"
  for f in $(ls -v "$MZK_W/$sub/ts/"S_r*.ts 2> /dev/null); do r=$(basename "$f" .ts); r=${r#S_r}; [ "$r" -ge 2 ] && o="$o $px$r=$f"; done; DRV="$DRV$o"
  [ -n "$o" ] || { note "STUDENT $sub none"; return 1; }
  ev "$sub" x,e 301961,301962 "refR21=$R21_TS" "refS3=$TS" $o; note "STUDENT $sub $(tail -2 "$D/pick_$sub.txt" | tr '\n' ';') | $(grep -v -E 'ref|BEST|CHOICE' "$D/pick_$sub.txt" | head -2 | cut -c1-190 | tr '\n' ';')"; keep
}
DRV=""
branch dA A Ta01 301970000      # 30 A teacher with the wider wall margin (W024: 10.10 s, 11.1 cm)
branch dB B Ta02 301980000      # fastest 30 A teacher (W024: 10.02 s, 6.7 cm)
"$PY" - "$D/res_all.json" "$D/res_dA.json" "$D/res_dB.json" <<'PY' || fin "STOP merge failed"
import json, os, sys
seen, R = set(), []
for f in sys.argv[2:]:
    if not os.path.isfile(f): continue
    for r in json.load(open(f))['results']:
        k = (r['label'], r['seed'])
        if k not in seen: seen.add(k); R.append(r)
json.dump(dict(results=R), open(sys.argv[1], 'w'), default=str)
PY
M pick "$D/pick_all.txt" S "car=$D/res_all.json" >> "$LOG" 2>&1; C=$(awk '$1=="SCHOICE"{print $2}' "$D/pick_all.txt"); note "PICK $(tail -1 "$D/pick_all.txt")"; keep
[ -n "$C" ] && [ "$C" != none ] || fin "choice none | elapsed $(( $(date +%s) - T0 )) s"
CT=$(echo "$DRV" | tr ' ' '\n' | grep "^$C=" | cut -d= -f2-); cp "$CT" "$OUTF/models/w024l_out_30A_${C}_sim_only.ts"; (cd "$OUTF/models" && sha256sum -- *.ts > SHA256SUMS)
ev confirm x,e,n,d 301963,301964 "refR21=$R21_TS" "refS3=$TS" "$C=$CT"; note "CONFIRM $(grep -E "^S ($C|refS3) " "$D/pick_confirm.txt" | cut -c1-190 | tr '\n' ';')"; keep      # seeds and walls not used for the choice; report only
M two "$D/jobs_2.json" e "refR21=$R21_TS" "$C=$CT" >> "$LOG" 2>&1 && M run2 "$D/res_2.json" "$WK" 3 301941,301942 "$D/jobs_2.json" > "$D/run_2.txt" 2>&1
"$PY" - "$D/res_2.json" > "$D/two.txt" 2>> "$LOG" <<'PY'
import json, sys
T = {}
for r in json.load(open(sys.argv[1]))['results']:
    pn, dn, sn = r['label'].split('|'); d = T.setdefault(dn, dict(n=0, bad=0, contact=0)); d['n'] += 1; d['bad'] += r['outcome'] != 'complete'; d['contact'] += bool(r.get('contact'))
for k, d in sorted(T.items()): print('TWO %s runs %d incomplete %d contact %d' % (k, d['n'], d['bad'], d['contact']))
PY
note "$(tr '\n' ';' < "$D/two.txt")"; fin "$(tail -1 "$D/pick_all.txt") | elapsed $(( $(date +%s) - T0 )) s"
