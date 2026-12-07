#!/usr/bin/env bash
# Same Model24 network, stronger gated small-steering attenuation (20 -> 35%).
set -eo pipefail
TASK_SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if [[ ${1:-help} == help || ${1:-help} == --help || ${1:-help} == -h ]]; then
    cat <<'HELP'
bash tools/model24_straight35_test.sh check 6
bash tools/model24_straight35_test.sh drive 6
bash tools/model24_straight35_test.sh record 6
bash tools/model24_straight35_test.sh keyboard
Only small-steering attenuation changes from20% to35%; time constant remains40ms.
Wait for Policy ready and Waiting for keyboard, then press l once.
An inference/scan failure disarms drive; heartbeat alone cannot restart it.
HELP
    exit 0
fi
exec bash "$TASK_SCRIPT_DIR/model24_test.sh" "$1" "${2:-6.0}" straight35
