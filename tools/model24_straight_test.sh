#!/usr/bin/env bash
# Model24-decel6 with gated small-steering damping; no neural retraining.
set -eo pipefail
TASK_SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if [[ ${1:-help} == help || ${1:-help} == --help || ${1:-help} == -h ]]; then
    cat <<'HELP'
bash tools/model24_straight_test.sh check 6
bash tools/model24_straight_test.sh drive 6
bash tools/model24_straight_test.sh record 6
bash tools/model24_straight_test.sh keyboard
Model24-decel6: small-steering damping in straight-like observations only.
Speed cap 6 is the next physical comparison; cap 8 is not validated here.
HELP
    exit 0
fi
exec bash "$TASK_SCRIPT_DIR/model24_test.sh" "$1" "${2:-6.0}" straight
