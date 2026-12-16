#!/usr/bin/env bash
# W019 candidates on real scans (laptop, open loop, no driving sim).
#   1. opp_replay.py: the two-car bag (12/16 17:51) - speed commanded when a real car is ahead / beside, parents next to the candidates
#   2. two_model_real_scan.py: the solo limit-8 bag (12/16 17:32) - where a candidate commands something else than its parent with no car around
# usage: r19_check.sh OUT.txt PARENT=parent.ts NAME=cand.ts [NAME=cand.ts ...]      (TRACK = env, default the scratch track of the solo bag)
set -u
HERE=$(cd "$(dirname "$0")" && pwd); PY=${PY:-/home/jiwon/venv/torch210/bin/python3}; export PYTHONDONTWRITEBYTECODE=1
OUT=$1; shift; PAR=$1; shift
TRACK=${TRACK:-/tmp/claude-1000/s/723778740543/scratchpad/r17f_off.npz}
cd "$HERE" || exit 2
{ T0=373.0 T1=375.6 "$PY" opp_replay.py ../r17f_c4_carlabels.npz drive_final_R17f_cson_limit4_a4_d7_cpu_20261216_175109 4 "$PAR" "$@"
  for c in "$@"; do echo; echo "== solo bag, ${PAR%%=*} (A) against ${c%%=*} (B)"; "$PY" two_model_real_scan.py "${PAR#*=}" "${c#*=}" "$TRACK" drive_final_R17f_csoff_limit8_a4_d7_cpu_20261216_173228 0 51 2; done; } > "$OUT" 2>&1
tail -n +1 "$OUT" | cut -c1-400
