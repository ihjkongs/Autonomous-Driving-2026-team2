"""Agent node with the close-range stop (final_k9map L-D). Started by bringup_launch through the agent_python prefix:
    agent_python:=<ROOT>/final_k9map/deploy/agent_closestop.sh
The launch then runs  agent_closestop.sh <installed agent_node console script> --ros-args ...  ; this file drops the console-script
path, imports the unchanged f1tenth_stack.agent_node (src/ is not modified), installs CloseStopAssist in the node's left-assist slot
after the node is constructed (left_turn_assist must stay false) and runs the unchanged main().
Since 2026-12-16 18:xx it also replaces getObs: a few rays below range_min (LiDAR error codes next to another car) are repaired
from their neighbours before the unchanged scan_to_observation, so that such a scan no longer disarms the drive.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from closestop_assist import CloseStopAssist, repair_ranges  # noqa: E402
import f1tenth_stack.agent_node as AN       # noqa: E402

_init = AN.AgentNode.__init__


def _init_with_closestop(self):
    _init(self)
    if self.left_assist is not None:
        raise RuntimeError('left_turn_assist must be false when the close-range stop is used')
    self.left_assist = CloseStopAssist(lambda: self.speed_limiter.speed)
    self.get_logger().info('Close-range stop enabled (final_k9map L-D): %s rule=%s' % (
        json.dumps(self.left_assist.params, sort_keys=True), self.left_assist.CS.__file__))


_report = AN.AgentNode.report_assist_state


def _report_with_log(self):
    a = self.left_assist
    if a is not None and a.state != self.last_assist_state and a.blocked and a.last_event:
        self.get_logger().warn('Close-range stop engaged: v_prev=%.2f m/s steer=%.3f rad beams=%d' % (
            a.last_event['v_prev'], a.last_event['steer'], a.last_event['hits']))
    _report(self)


def _get_obs_repaired(self, scan):
    # LiDAR error codes (rays below range_min) next to another car: repair a few of them instead of disarming the drive
    ranges, n, fixed = repair_ranges(scan.ranges, scan.range_min)
    if fixed:
        self.scan_fix_count = getattr(self, 'scan_fix_count', 0) + 1
        now = time.monotonic()
        if now - getattr(self, 'scan_fix_log', 0.) >= 1.0:
            self.scan_fix_log = now
            self.get_logger().warn('Scan repaired: %d rays below range_min replaced by neighbours (repaired scans so far %d)' % (
                n, self.scan_fix_count))
    return AN.scan_to_observation(ranges, scan.angle_min, scan.angle_increment, scan.range_min, scan.range_max,
                                  self.params['laser_yaw_offset'])


AN.AgentNode.__init__ = _init_with_closestop
AN.AgentNode.report_assist_state = _report_with_log
AN.AgentNode.getObs = _get_obs_repaired

if __name__ == '__main__':
    args = sys.argv[1:]
    if args and not args[0].startswith('-'):
        args = args[1:]
    sys.argv = [sys.argv[0]] + args
    AN.main()
