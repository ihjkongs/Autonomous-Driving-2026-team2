import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'trial_tools'))
sys.path.insert(0, str(ROOT/'ros2_ws/src/external_racing_trial'))
