"""Use the system interpreter for colcon and ROS Python entry points."""
import sys
from colcon_core.command import main

if __name__ == '__main__':
    sys.argv[0] = 'colcon'
    raise SystemExit(main())
