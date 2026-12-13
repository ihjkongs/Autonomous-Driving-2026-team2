#!/usr/bin/env bash
set -euo pipefail
TASK_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TASK_RUN="$TASK_ROOT/runs/final_20261213_48h"
TASK_UNIT=team2-final-training-20261213
TASK_PY=/home/jiwon/venv/torch210/bin/python
case "${1:-status}" in
  start|resume)
    test -f "$TASK_RUN/config.json"
    "$TASK_PY" - "$TASK_RUN/config.json" <<'PY'
import json,sys,time
c=json.load(open(sys.argv[1]))
assert time.time()<c['deadline_unix']-300,'Authorized48h deadline has expired; new authorization is required.'
PY
    if test -f "$TASK_RUN/STOP"; then
      echo "STOP is present. Preserve it until you intentionally resume; remove that file first."
      exit 1
    fi
    TASK_REMAINING=$("$TASK_PY" - "$TASK_RUN/config.json" <<'PY'
import json,sys,time
print(max(1,int(json.load(open(sys.argv[1]))['deadline_unix']-time.time())))
PY
)
    if test "${USE_SYSTEMD_USER_SERVICE:-0}" = 1 && systemd-run --user --unit="$TASK_UNIT" --collect \
      --property=Type=exec --property=KillMode=control-group \
      --property=TimeoutStopSec=30 --property="RuntimeMaxSec=$TASK_REMAINING" \
      --property="WorkingDirectory=$TASK_ROOT/.." \
      --property="StandardOutput=append:$TASK_RUN/controller.log" \
      --property="StandardError=append:$TASK_RUN/controller.log" \
      /usr/bin/systemd-inhibit --what=sleep:idle --mode=block \
      --why='Team2 authorized48h simulation training, checkpoints and evaluation' \
      "$TASK_PY" "$TASK_ROOT/background.py" --run "$TASK_RUN"; then
      echo "Started systemd user service."
    else
      echo "Using a detached supervised process with the authorized deadline and sleep lock."
      "$TASK_PY" "$TASK_ROOT/background.py" --run "$TASK_RUN" --detach
    fi
    ;;
  status)
    if systemctl --user is-active --quiet "$TASK_UNIT"; then systemctl --user status "$TASK_UNIT" --no-pager; fi
    if test -f "$TASK_RUN/supervisor.json"; then cat "$TASK_RUN/supervisor.json"; fi
    if test -f "$TASK_RUN/STATUS.md"; then cat "$TASK_RUN/STATUS.md"; fi
    ;;
  log) tail -n 60 "$TASK_RUN/controller.log" ;;
  stop)
    touch "$TASK_RUN/STOP"
    echo "Stop requested. The controller retains checkpoints and writes an incomplete-result report."
    ;;
  *) echo "Usage: bash final_training/control.sh {start|resume|status|log|stop}";exit 2 ;;
esac
