"""L/S keyboard and heartbeat, in its own SSH terminal."""
import json
import select
import sys
import termios
import time
import tty
import uuid
import rclpy
from rclpy.node import Node
from std_msgs.msg import String


def main(args=None):
    if not sys.stdin.isatty():
        raise RuntimeError('Use an interactive SSH terminal for the keyboard')
    rclpy.init(args=args)
    node = Node('external_trial_keyboard')
    pub = node.create_publisher(String, '/external_trial/keyboard', 1)
    enabled, token = False, str(uuid.uuid4())
    old = termios.tcgetattr(sys.stdin.fileno())

    def send():
        pub.publish(String(data=json.dumps(dict(enabled=enabled, token=token,
                    stamp=node.get_clock().now().nanoseconds/1e9))))

    print('Click this terminal. L=start / S=stop / Ctrl+C=stop and exit. Readiness is shown in the launch terminal.', flush=True)
    try:
        tty.setcbreak(sys.stdin.fileno())
        while rclpy.ok():
            if select.select([sys.stdin], [], [], .1)[0]:
                key = sys.stdin.read(1).lower()
                if key == 'l':
                    enabled, token = True, str(uuid.uuid4())
                    print('START requested', flush=True)
                elif key == 's':
                    enabled, token = False, str(uuid.uuid4())
                    print('STOP', flush=True)
            send()
            rclpy.spin_once(node, timeout_sec=0.)
    except KeyboardInterrupt:
        pass
    finally:
        enabled = False
        try:
            if rclpy.ok():
                for _ in range(3):
                    send(); time.sleep(.03)
        finally:
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, old)
            node.destroy_node()
            if rclpy.ok():
                rclpy.shutdown()
