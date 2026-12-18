#!/usr/bin/env python3
"""Keyboard gate for the external U19-P6 trial (Team2 tool, not part of the external package).

The external race_node publishes its commands on /u19/drive. This program is the only /drive publisher:
  L  go: /race_enable true, then /u19/drive is forwarded to /drive (speed and steering clamped)
  S or space  stop: /race_enable false, /drive speed 0 steering 0
  Q or Ctrl+C  stop and quit
It stops by itself when /u19/drive is older than 0.2 s, /sensors/core is older than 0.5 s, the VESC reports a
fault, or a command is not finite. While stopped it sends speed 0 at 20 Hz. If this program dies (window closed,
SSH lost), nothing reaches /drive: ackermann_mux drops the input after 0.2 s and the VESC times out.
"""
import math
import os
import select
import signal
import sys
import termios
import threading
import time
import tty

GO_KEYS, STOP_KEYS, QUIT_KEYS = 'lL', 'sS ', 'qQ'
MAX_STEER = 0.48            # rad, the external policy's full steering (car_driver max_steer)
ERPM_PER_MPS, ERPM_GAIN = 2950.0, 3350.0   # the package's conversion: command = real target * 2950 / 3350
STATE = os.path.expanduser('~/.u19_trial_state')


def cap_command(real_cap):
    """VESC speed command (ERPM / 3350) that the external real-speed cap turns into, plus a small margin."""
    return real_cap * ERPM_PER_MPS / ERPM_GAIN + 0.02


class Gate:
    """Pure admission logic (no ROS), tested on the laptop."""

    def __init__(self, cap_cmd, stale_s=0.2, core_stale_s=0.5):
        self.cap_cmd, self.stale_s, self.core_stale_s = float(cap_cmd), stale_s, core_stale_s
        self.armed = False
        self.u19_t = self.core_t = -math.inf
        self.fault = 0
        self.reason = '대기'

    def stop(self, reason):
        was = self.armed
        self.armed = False
        self.reason = reason
        return was

    def not_ready(self, now):
        if now - self.u19_t > self.stale_s:
            return 'U19 출력(/u19/drive) 없음'
        if now - self.core_t > self.core_stale_s:
            return 'VESC 상태(/sensors/core) 없음'
        if self.fault:
            return 'VESC 고장 코드 %d' % self.fault
        return None

    def go(self, now):
        reason = self.not_ready(now)
        if reason:
            return reason
        self.armed, self.reason = True, '주행'
        return None

    def on_core(self, now, fault):
        self.core_t, self.fault = now, int(fault)
        if self.fault:
            return self.stop('VESC 고장 코드 %d' % self.fault)
        return False

    def on_u19(self, now, steer, speed):
        """Returns (steer, speed) to forward, or None."""
        self.u19_t = now
        if not self.armed:
            return None
        if not (math.isfinite(steer) and math.isfinite(speed)):
            self.stop('U19 출력이 숫자가 아님')
            return None
        return (min(max(steer, -MAX_STEER), MAX_STEER), min(max(speed, 0.0), self.cap_cmd))

    def tick(self, now):
        """True when it just stopped because an input went stale."""
        if self.armed:
            reason = self.not_ready(now)
            if reason:
                return self.stop(reason)
        return False


def read_cap():
    try:
        values = dict(line.strip().split('=', 1) for line in open(STATE) if '=' in line)
        cap = float(values['SPEED'])
    except (OSError, KeyError, ValueError):
        sys.exit('[FAIL] 출발 창의 설정을 찾지 못했습니다. 먼저 창1에서 u19.sh start를 실행하세요.')
    if not 1.0 <= cap <= 8.0:
        sys.exit('[FAIL] 속도 상한이 1–8 범위가 아닙니다: %s' % cap)
    return cap


def main():
    import rclpy
    from rclpy.node import Node
    from ackermann_msgs.msg import AckermannDriveStamped
    from std_msgs.msg import Bool, String
    from vesc_msgs.msg import VescStateStamped

    if not sys.stdin.isatty():
        sys.exit('[FAIL] SSH 터미널에서 직접 실행하세요 (키 입력이 필요합니다).')
    real_cap = read_cap()
    gate = Gate(cap_command(real_cap))
    lock = threading.Lock()
    clock = time.monotonic

    rclpy.init()
    node = Node('u19_key_gate')
    drive_pub = node.create_publisher(AckermannDriveStamped, '/drive', 1)
    enable_pub = node.create_publisher(Bool, '/race_enable', 10)
    status_pub = node.create_publisher(String, '/u19/gate_status', 10)
    say = lambda text: print(text, flush=True)

    def send(steer, speed):
        m = AckermannDriveStamped()
        m.header.stamp = node.get_clock().now().to_msg()
        m.drive.steering_angle, m.drive.speed = float(steer), float(speed)
        drive_pub.publish(m)

    def enable(on):
        enable_pub.publish(Bool(data=bool(on)))
        status_pub.publish(String(data=('GO' if on else 'STOP ' + gate.reason)))

    def on_u19(m):
        with lock:
            out = gate.on_u19(clock(), m.drive.steering_angle, m.drive.speed)
        if out is not None:
            send(*out)

    def on_core(m):
        with lock:
            stopped = gate.on_core(clock(), m.state.fault_code)
        if stopped:
            enable(False); send(0.0, 0.0); say('[STOP] ' + gate.reason)

    last_status = [0.0]

    def on_timer():
        now = clock()
        with lock:
            stopped = gate.tick(now)
            armed = gate.armed
        if stopped:
            enable(False); say('[STOP] ' + gate.reason)
        if not armed:
            send(0.0, 0.0)
        elif now - last_status[0] > 2.0:
            last_status[0] = now
            say('  주행 중 · 명령 상한 %.2f (실제속도 상한 %.1f)' % (gate.cap_cmd - 0.02, real_cap))

    node.create_subscription(AckermannDriveStamped, '/u19/drive', on_u19, 1)
    node.create_subscription(VescStateStamped, '/sensors/core', on_core, 10)

    # refuse when another program already drives /drive (Team2 agent, another gate)
    deadline = clock() + 1.0
    while clock() < deadline:
        rclpy.spin_once(node, timeout_sec=0.05)
    others = node.count_publishers('/drive') - 1
    if others > 0:
        node.destroy_node(); rclpy.shutdown()
        sys.exit('[FAIL] /drive를 내는 다른 프로그램이 %d개 있습니다. 다른 주행·키보드 창을 Ctrl+C로 끄세요.' % others)
    node.create_timer(0.05, on_timer)
    spinner = threading.Thread(target=rclpy.spin, args=(node,), daemon=True)
    spinner.start()

    def finish(*_):
        with lock:
            gate.stop('종료')
        for _ in range(3):
            enable(False); send(0.0, 0.0); time.sleep(0.03)
        raise SystemExit(0)

    signal.signal(signal.SIGHUP, finish)
    signal.signal(signal.SIGTERM, finish)
    old = termios.tcgetattr(sys.stdin)
    enable(False)
    say('[READY] U19 키보드 · 실제속도 상한 %.1f → 명령 상한 %.2f · L 출발 / S 정지 / Q 종료' % (real_cap, gate.cap_cmd - 0.02))
    try:
        tty.setcbreak(sys.stdin.fileno())
        while True:
            if not select.select([sys.stdin], [], [], 0.1)[0]:
                continue
            key = sys.stdin.read(1)
            if key in GO_KEYS:
                with lock:
                    reason = gate.go(clock())
                if reason:
                    say('[대기] 출발 안 함: ' + reason)
                else:
                    enable(True); say('[GO] 출발')
            elif key in STOP_KEYS:
                with lock:
                    gate.stop('S 정지')
                enable(False); send(0.0, 0.0); say('[STOP] S')
            elif key in QUIT_KEYS:
                finish()
    except KeyboardInterrupt:
        finish()
    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old)


if __name__ == '__main__':
    main()
