#!/usr/bin/env bash
# Qualifying map only: frozen Model24 + causal scan-template binary3/6 schedule.
set -eo pipefail
TASK_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
if [[ ${1:-help} == help || ${1:-} == --help || ${1:-} == -h ]]; then
    cat <<'HELP'
Known qualifying track only. Embedded Dec1 reference scans identify sections.
Development candidate: ten-lap simulation screen passed6/8 conditions; not promoted.
Acceleration bound: normal3 / upper and lower straights6; deceleration6 m/s^2.
Steering and pre-rate speed target are unchanged Model24; no map steering.

bash tools/model24_segment_test.sh check 8
bash tools/model24_segment_test.sh dry-run 8
bash tools/model24_segment_test.sh drive 8
bash tools/model24_segment_test.sh record 8
bash tools/model24_segment_test.sh keyboard    # separate SSH TTY; l=start,s=stop

ros2 topic echo /agent/acceleration_status
# section_id:0 normal,1 lower-left,2 lower-right,3 upper.
# acceleration_limit is exactly3 or6. Unknown patterns fall back to3.
HELP
    exit 0
fi
export MODEL24_SEGMENT_TEST=1
exec bash "$TASK_ROOT/tools/model24_exit_test.sh" "$@"
