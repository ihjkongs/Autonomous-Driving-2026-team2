"""Single-key autonomous start/stop and heartbeat from a local or SSH TTY."""
import os
import select
import sys
import termios
import tty

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class AgentKeyboard(Node):
    def __init__(self):
        super().__init__('agent_keyboard')
        self.declare_parameter('control_topic', '/agent/control')
        self.publisher = self.create_publisher(
            String, self.get_parameter('control_topic').value, 1)
        self.requested_running = False
        self.create_timer(0.1, self.heartbeat)

    def heartbeat(self):
        # Repeat stop, but never repeat start: delayed reconnection must not arm.
        self.send('heartbeat' if self.requested_running else 'stop')

    def send(self, command):
        msg = String()
        msg.data = command
        self.publisher.publish(msg)

    def key(self, key):
        if key.lower() == 'l':
            if self.publisher.get_subscription_count():
                self.requested_running = True
                self.send('start')
                print('l: 출발 요청 전송. 런치 터미널의 enabled 로그를 확인하세요.', flush=True)
            else:
                print('자율주행 노드 연결 대기 중입니다. 로딩 후 l을 다시 누르세요.', flush=True)
        elif key.lower() == 's':
            self.requested_running = False
            self.send('stop')
            print('s: 정지 요청 전송.', flush=True)


def main(args=None):
    if not sys.stdin.isatty():
        raise SystemExit('SSH 터미널에서 직접 실행하세요. l=출발, s=정지, Ctrl+C=종료')
    rclpy.init(args=args)
    node = None
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    try:
        node = AgentKeyboard()
        # cbreak reads single keys without Enter while keeping Ctrl+C functional.
        tty.setcbreak(fd)
        print('l=자율주행 출발 | s=정지 | Ctrl+C=정지 후 종료\n'
              '이 터미널을 열어 두세요. 입력은 이 창에 포커스를 두고 하세요.', flush=True)
        while rclpy.ok():
            rclpy.spin_once(node, timeout_sec=0.02)
            ready, _, _ = select.select([fd], [], [], 0.02)
            if ready:
                value = os.read(fd, 32)
                if not value:
                    break
                # Latest explicit key wins if the terminal sends a burst.
                keys = [chr(k) for k in value if chr(k).lower() in ('l', 's')]
                if keys:
                    node.key(keys[-1])
    except KeyboardInterrupt:
        pass
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)
        if node is not None:
            if rclpy.ok():
                node.send('stop')
                rclpy.spin_once(node, timeout_sec=0.1)
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
