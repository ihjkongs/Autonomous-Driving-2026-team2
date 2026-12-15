"""Agent node with the close-range stop (final_k9map L-D). Started by bringup_launch through the agent_python prefix:
    agent_python:=<ROOT>/final_k9map/deploy/agent_closestop.sh
The launch then runs  agent_closestop.sh <installed agent_node console script> --ros-args ...  ; this file drops the console-script
path, imports the unchanged f1tenth_stack.agent_node (src/ is not modified), installs CloseStopAssist in the node's left-assist slot
after the node is constructed (left_turn_assist must stay false) and runs the unchanged main().
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from closestop_assist import CloseStopAssist  # noqa: E402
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


AN.AgentNode.__init__ = _init_with_closestop
AN.AgentNode.report_assist_state = _report_with_log

if __name__ == '__main__':
    args = sys.argv[1:]
    if args and not args[0].startswith('-'):
        args = args[1:]
    sys.argv = [sys.argv[0]] + args
    AN.main()
