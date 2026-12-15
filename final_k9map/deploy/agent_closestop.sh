#!/usr/bin/env bash
# Launch prefix for the agent node with the close-range stop: same interpreter as K9 (torch210), unchanged node code.
set -euo pipefail
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exec "$HOME/venv/torch210/bin/python" "$HERE/agent_closestop.py" "$@"
