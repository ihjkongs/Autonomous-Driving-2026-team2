#!/usr/bin/env bash
# Shared entry point for the canonical reference and its separately numbered trial.
set -eo pipefail
TASK_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
TASK_MODEL=${1:-}
case "$TASK_MODEL" in 26|27) ;; *) printf 'Expected registered model26 or27.\n' >&2; exit 2;; esac
shift
TASK_ACTION=${1:-help}
if [[ "$TASK_ACTION" == help || "$TASK_ACTION" == --help || "$TASK_ACTION" == -h ]]; then
    cat <<HELP
Model26 = frozen reference from Dec8 physical cap8 run (one contact reported).
Model27 = new binary segment acceleration trial; simulation completed6/8 conditions.
Both default to cap8, internal deceleration6; exact vehicle snapshot is preserved.
No new neural training; canonical identities have the same controls as their sources.

bash tools/model${TASK_MODEL}_test.sh check [8] [auto|cpu|cuda:0]    # checks; no motor commands
bash tools/model${TASK_MODEL}_test.sh dry-run [8] [auto|cpu|cuda:0]
bash tools/model${TASK_MODEL}_test.sh drive [8] [auto|cpu|cuda:0]    # waits for l
bash tools/model${TASK_MODEL}_test.sh record [8] [auto|cpu|cuda:0]   # before l
bash tools/model${TASK_MODEL}_test.sh keyboard     # separate SSH TTY; l=start,s=stop

Guide: docs/model26_model27_field_guide.txt
HELP
    exit 0
fi
case "$TASK_ACTION" in check|dry-run|drive|record|keyboard) ;; *) printf 'Unknown action: %s\n' "$TASK_ACTION" >&2; exit 2;; esac
export DRIVING_MODEL_NUMBER="$TASK_MODEL"
unset MODEL24_SEGMENT_TEST
exec bash "$TASK_ROOT/tools/model24_exit_test.sh" "$TASK_ACTION" "${2:-8}" "${3:-auto}" "${4:-torchscript}"
