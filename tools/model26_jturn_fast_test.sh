#!/usr/bin/env bash
# Same frozen J-turn trial: neural targets on CUDA, controller/place/predictor on CPU.
set -eo pipefail
TASK_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
if [[ ${1:-help} == help || ${1:-} == --help || ${1:-} == -h ]]; then
    cat <<'HELP'
Model26 J-turn trial with split execution (neural CUDA + CPU control).
This is the same policy file; Jetson timing must pass before driving.
bash tools/model26_jturn_fast_test.sh check [8]   # same25ms budget, including active J-turn predictor
bash tools/model26_jturn_fast_test.sh dry-run [8]
bash tools/model26_jturn_fast_test.sh drive [8]   # waits for keyboard l
bash tools/model26_jturn_fast_test.sh record [8]  # same backend/device verified in actual parameters
bash tools/model26_jturn_fast_test.sh keyboard   # l=start, s=stop
bash tools/model26_jturn_fast_test.sh list       # trial bags, including split execution
HELP
    exit 0
fi
exec bash "$TASK_ROOT/tools/model26_jturn_test.sh" "$1" "${2:-8}" cuda:0 split
