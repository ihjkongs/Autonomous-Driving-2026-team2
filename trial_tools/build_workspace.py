"""Use colcon's console entry point with this trial's Python interpreter."""
import sys
from colcon_core.command import main

if __name__ == '__main__':
    sys.argv[0] = 'colcon'
    raise SystemExit(main())
