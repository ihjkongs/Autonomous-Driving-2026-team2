#!/usr/bin/env bash
set -euo pipefail
monitor_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
monitor_python="${F1_MONITOR_PYTHON:-python3}"
export PYTHONPATH="$monitor_root/src/f1tenth_ros/f1tenth_monitor${PYTHONPATH:+:$PYTHONPATH}"
mode="${1:-help}"
if (($#)); then shift; fi
case "$mode" in
  preview)
    exec "$monitor_python" -m f1tenth_monitor.preview \
      --map "$monitor_root/maps/qualifying_20261201/map.yaml" \
      --session "$monitor_root/reports/data/monitor_demo_20261204.json.gz" "$@"
    ;;
  map-only)
    exec "$monitor_python" -m f1tenth_monitor.preview \
      --map "$monitor_root/maps/qualifying_20261201/map.yaml" "$@"
    ;;
  *)
    echo 'Usage: bash tools/track_monitor.sh preview [--port 8765]'
    echo '       bash tools/track_monitor.sh map-only [--map /path/map.yaml]'
    echo 'Use the Python environment with NumPy, SciPy, Pillow and PyYAML activated.'
    ;;
esac
