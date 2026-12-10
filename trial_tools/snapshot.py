"""Read a fresh guard status, with a timeout; usable on ROS2 Foxy."""
import argparse
import json
import time
from pathlib import Path
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from trial_profile import ROOT, runtime_digest


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path)
    p.add_argument('--cap', type=float)
    a = p.parse_args()
    rclpy.init(); node = Node('external_trial_snapshot'); received = []
    node.create_subscription(String, '/external_trial/status', lambda m: received.append(json.loads(m.data)), 1)
    until = time.monotonic()+5.
    while not received and time.monotonic() < until:
        rclpy.spin_once(node, timeout_sec=.2)
    if not received:
        raise SystemExit('No external trial status. Start dry-run or drive first.')
    report = received[-1]
    age = node.get_clock().now().nanoseconds/1e9-report['stamp']
    if not -.02 <= age < 1. or report['project_root'] != str(ROOT) or report['runtime_digest'] != runtime_digest():
        raise SystemExit('A different or outdated trial is running')
    if a.cap is not None and abs(report['speed_cap_mps']-a.cap) > 1e-6:
        raise SystemExit('Recording cap differs from running trial')
    if a.output:
        a.output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2), flush=True)
    node.destroy_node(); rclpy.shutdown()


if __name__ == '__main__':
    main()
