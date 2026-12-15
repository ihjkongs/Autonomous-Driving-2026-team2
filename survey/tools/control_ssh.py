"""Fine speed and steering control entirely inside a Jetson SSH TTY."""
import argparse
import json
import os
from pathlib import Path
import select
import signal
import sys
import termios
import threading
import time
import tty

from keyboard_control import Controller, Settings
from terminal_input import KeyDecoder, TerminalInput


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--speed', type=float, default=.5)
    parser.add_argument('--reverse-speed', type=float, default=.3)
    args = parser.parse_args()
    settings = Settings(forward_speed=args.speed, reverse_speed=args.reverse_speed)
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        parser.error('SSH 터미널에서 직접 실행하세요 (ssh 명령으로 실행할 때는 -t 필요).')
    from control_ros import make_node
    import rclpy

    record = json.loads((Path(__file__).resolve().parents[1]/'local/latest_record.json').read_text())
    manual_only = record.get('manual_only', False)
    controller = Controller(settings, autonomy_enabled=not manual_only)
    lock, decoder = threading.RLock(), KeyDecoder()
    inputs = TerminalInput(controller)
    rclpy.init()
    node = None
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    try:
        node = make_node(controller, lock, manual_only=manual_only, source='survey_ssh_keyboard',
                         transport_health=lambda: inputs.health(time.monotonic()), before_step=inputs.feed)
        def interrupt(*_):
            raise KeyboardInterrupt()
        for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(signum, interrupt)
        print('SSH 방향키 조종: ↑전진 / ↓후진 / ←→ 조향 미세 조절 / C 조향 중앙', flush=True)
        print('L=%s / S·Space=정지 / Q·Ctrl+C=종료'
              % ('사용 안 함 (수동 전용)' if manual_only else 'Model5 자율주행'), flush=True)
        print('앞뒤 속도와 좌우 조향은 독립 유지됩니다. ↑ 후 ←를 누르면 전진하며 좌회전합니다.', flush=True)
        print('수동 입력이 0.8초 없으면 정지합니다. 키를 뗀 즉시 정지하는 방식은 아닙니다.', flush=True)
        print('좌우 키를 놓아도 조향 목표가 남습니다. C로 중앙 복귀, S로 정지하세요.', flush=True)
        tty.setraw(fd)
        # Ask compatible terminals for liveness, focus events and paste framing.
        # A terminal response does NOT renew the manual motion input lease.
        sys.stdout.write('\x1b[?2004h\x1b[?1004h')
        sys.stdout.flush()
        probe_at = status_at = 0.
        while rclpy.ok() and not inputs.quit:
            now = time.monotonic()
            if now-probe_at >= .2:
                sys.stdout.write('\x1b[5n')
                sys.stdout.flush()
                probe_at = now
            ready, _, _ = select.select([fd], [], [], .01)
            events = []
            if ready:
                data = os.read(fd, 4096)
                if not data:
                    break
                events += decoder.feed(data, time.monotonic())
            events += decoder.flush(time.monotonic())
            with lock:
                for key in events:
                    inputs.key(key, time.monotonic())
            if inputs.quit:
                break
            rclpy.spin_once(node, timeout_sec=.005)
            if now-status_at >= .1:
                with lock:
                    problem, _ = node.health()
                    mode = {'stop':'정지', 'manual':'수동', 'auto_wait':'자율 전환', 'auto':'Model5'}[controller.mode]
                    message = problem or (inputs.notice if inputs.blocked else controller.reason)
                    sys.stdout.write('\r\x1b[2K%s | 명령 %.2fm/s | 조향 %+.1f° | %s' % (
                        mode, controller.speed, controller.steer*180/3.141592653589793, message))
                    sys.stdout.flush()
                status_at = now
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None and rclpy.ok():
            for _ in range(5):
                node.halt()
                time.sleep(.02)
        try:
            sys.stdout.write('\x1b[?1004l\x1b[?2004l\r\n정지 후 SSH 조종을 종료했습니다.\r\n')
            sys.stdout.flush()
            termios.tcsetattr(fd, termios.TCSADRAIN, saved)
        except (OSError, termios.error):
            pass  # SSH hangup can already have closed the terminal device.
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
