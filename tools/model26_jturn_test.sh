#!/usr/bin/env bash
# Only the upper-long-straight J-turn receives additional clearance steering.
set -eo pipefail
TASK_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
if [[ ${1:-help} == help || ${1:-} == --help || ${1:-} == -h ]]; then
    cat <<'HELP'
Model26 J-turn-only clearance trial; the reference Model26 is preserved.
bash tools/model26_jturn_test.sh check [8] [auto|cpu|cuda:0]    # model/timing/USB; no motor command
bash tools/model26_jturn_test.sh dry-run [8] [auto|cpu|cuda:0]  # predictions only
bash tools/model26_jturn_test.sh drive [8] [auto|cpu|cuda:0]    # waits for keyboard l
bash tools/model26_jturn_test.sh record [8] [auto|cpu|cuda:0]   # bag + actual device/settings
bash tools/model26_jturn_test.sh keyboard     # separate SSH terminal; l=start, s=stop
bash tools/model26_jturn_test.sh list         # list J-turn trial bags/settings
Rollback: bash tools/model26_test.sh drive 8 (stop the current launch first).
Use the same device for check, drive and record. Explicit CPU trials add _cpu to the bag label.
HELP
    exit 0
fi
if [[ $1 == list ]]; then
    shopt -s nullglob
    TASK_BAGS=("$HOME"/drive_model26_jturn*_limit*_[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]_[0-9][0-9][0-9][0-9][0-9][0-9])
    if [[ ${#TASK_BAGS[@]} == 0 ]]; then printf 'No J-turn trial recordings yet.\n'; exit 0; fi
    for ((i=${#TASK_BAGS[@]}-1; i>=0; i--)); do
        printf '%s\n  settings: %s_settings\n' "${TASK_BAGS[i]}" "${TASK_BAGS[i]}"
    done
    exit 0
fi
exec env DRIVING_MODEL_NUMBER= MODEL24_SEGMENT_TEST=0 MODEL26_JTURN_TEST=1 \
    bash "$TASK_ROOT/tools/model24_exit_test.sh" "$1" "${2:-8}" "${3:-auto}" "${4:-torchscript}"
