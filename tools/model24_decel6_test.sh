#!/usr/bin/env bash
# Model24 experiment: same trained network, embedded deceleration 6 instead of 4.
set -eo pipefail
TASK_SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if [[ ${1:-help} == help || ${1:-help} == --help || ${1:-help} == -h ]]; then
    cat <<'HELP'
bash tools/model24_decel6_test.sh check 6     # software and USB checks, no motion
bash tools/model24_decel6_test.sh drive 6     # waits for l; s requests stop
bash tools/model24_decel6_test.sh record 6    # bag + actual settings, unique decel6 name
bash tools/model24_decel6_test.sh keyboard    # separate SSH TTY, l/s
bash tools/model24_decel6_test.sh dry-run 6   # predictions only
Only the embedded deceleration bound changes (4 -> 6 m/s^2).
HELP
    exit 0
fi
exec bash "$TASK_SCRIPT_DIR/model24_test.sh" "$1" "${2:-6.0}" decel6
