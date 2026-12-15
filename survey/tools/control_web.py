"""Loopback-only keyboard UI; use an SSH local port forward from the laptop.

ROS imports are deferred so HTTP/protocol tests never publish vehicle commands.
"""
import argparse
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import secrets
import signal
import threading
import time
from urllib.parse import urlsplit

from keyboard_control import Controller, Settings


ASSETS = Path(__file__).resolve().parents[1]/'web'


def make_server(controller, lock, health, port=8765):
    token = secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(1.)

        def log_message(self, *args):
            pass

        def reply(self, status, value, content_type='application/json; charset=utf-8'):
            body = value if isinstance(value, bytes) else json.dumps(value, ensure_ascii=False).encode()
            try:
                self.send_response(status)
                self.send_header('Content-Type', content_type)
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Cache-Control', 'no-store')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('X-Frame-Options', 'DENY')
                self.end_headers()
                self.wfile.write(body)
            except OSError:
                self.close_connection = True

        def valid_host(self):
            host = self.headers.get('Host', '')
            return urlsplit('http://'+host).hostname in ('localhost', '127.0.0.1')

        def do_GET(self):
            if not self.valid_host():
                return self.reply(403, {'error': 'Use a localhost SSH tunnel'})
            if self.path == '/':
                page = (ASSETS/'control.html').read_text().replace('__TOKEN__', token)
                return self.reply(200, page.encode(), 'text/html; charset=utf-8')
            if self.path == '/control.js':
                return self.reply(200, (ASSETS/'control.js').read_bytes(), 'text/javascript; charset=utf-8')
            return self.reply(404, {'error': 'Not found'})

        def do_POST(self):
            try:
                host = self.headers.get('Host', '')
                if (not self.valid_host() or self.headers.get('X-Survey-Token') != token or
                        self.headers.get('Origin', 'http://'+host) != 'http://'+host):
                    return self.reply(403, {'error': 'Invalid controller origin or token'})
                size = int(self.headers.get('Content-Length', '0'))
                if not 0 < size <= 4096:
                    return self.reply(400, {'error': 'Invalid request size'})
                body = json.loads(self.rfile.read(size))
                if not isinstance(body, dict):
                    raise ValueError('Expected JSON object')
                with lock:
                    problem, wheel_speed = health()
                    if self.path == '/session':
                        nonce = controller.session(body.get('client'), time.monotonic())
                    elif self.path == '/input':
                        nonce = controller.accept(body, time.monotonic(), problem, wheel_speed)
                    elif self.path == '/stop':
                        controller.disconnect(body.get('client'))
                        return self.reply(200, {'stopped': True})
                    else:
                        return self.reply(404, {'error': 'Not found'})
                    result = dict(nonce=nonce, mode=controller.mode,
                                  autonomy_enabled=controller.autonomy_enabled,
                                  reason=problem or controller.reason,
                                  command_speed_mps=controller.speed,
                                  steering_rad=controller.steer,
                                  wheel_speed_mps=wheel_speed,
                                  needs_neutral=controller.needs_neutral,
                                  settings=asdict(controller.settings))
                self.reply(200, result)
            except (ValueError, TypeError, KeyError, OSError) as exc:
                self.reply(409, {'error': str(exc)})

    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    server.daemon_threads = True
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--speed', type=float, default=.5, help='Manual forward m/s (maximum 1.0)')
    parser.add_argument('--reverse-speed', type=float, default=.3, help='Manual reverse m/s (maximum 0.3)')
    parser.add_argument('--manual-only', action='store_true', help='No Model5 node or automatic driving')
    args = parser.parse_args()
    settings = Settings(forward_speed=args.speed, reverse_speed=args.reverse_speed)
    if not 1 <= args.port <= 65535:
        parser.error('Invalid port')

    import rclpy
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from ackermann_msgs.msg import AckermannDriveStamped
    from sensor_msgs.msg import LaserScan
    from std_msgs.msg import String
    from vesc_msgs.msg import VescStateStamped

    lock = threading.RLock()
    # Use the actual recording mode so a manual-only launch cannot accidentally
    # gain an autonomous start button. The run script verifies this receipt first.
    receipt_path = Path(__file__).resolve().parents[1]/'local/latest_record.json'
    recorded_mode = json.loads(receipt_path.read_text()).get('manual_only', False)
    manual_only = args.manual_only or recorded_mode
    controller = Controller(settings, autonomy_enabled=not manual_only)

    class SurveyKeyboard(Node):
        def __init__(self):
            super().__init__('survey_keyboard_control')
            self.teleop = self.create_publisher(AckermannDriveStamped, '/teleop', 1)
            self.agent = self.create_publisher(String, '/agent/control', 1)
            self.status = self.create_publisher(String, '/survey/keyboard_status', 1)
            self.scan_at = self.vesc_at = None
            self.scan_ok, self.fault, self.wheel_speed = False, None, 0.
            self.graph_error = 'ROS 연결 확인 중'
            self.graph_at = self.status_at = 0.
            self.create_subscription(LaserScan, '/scan', self.scan_callback, qos_profile_sensor_data)
            self.create_subscription(VescStateStamped, '/sensors/core', self.vesc_callback, qos_profile_sensor_data)
            self.create_timer(.02, self.step)

        def fresh_header(self, msg):
            stamp = msg.header.stamp.sec*10**9+msg.header.stamp.nanosec
            age = (self.get_clock().now().nanoseconds-stamp)/1e9
            return stamp > 0 and -.05 <= age <= .25

        def scan_callback(self, msg):
            self.scan_at = time.monotonic()
            self.scan_ok = (self.fresh_header(msg) and len(msg.ranges) == 1081 and
                            msg.header.frame_id == 'laser')

        def vesc_callback(self, msg):
            self.vesc_at = time.monotonic() if self.fresh_header(msg) else None
            self.fault = msg.state.fault_code
            self.wheel_speed = float(msg.state.speed)/3350.

        def health(self):
            now = time.monotonic()
            problem = self.graph_error
            if self.scan_at is None or now-self.scan_at > .25 or not self.scan_ok:
                problem = '라이다 수신 대기 또는 오래된 /scan: 정지'
            elif self.vesc_at is None or now-self.vesc_at > .25:
                problem = 'VESC 상태 수신 대기 또는 끊김: 정지'
            elif self.fault or not math.isfinite(self.wheel_speed):
                problem = 'VESC 오류: 정지'
            return problem, self.wheel_speed if math.isfinite(self.wheel_speed) else 0.

        def publish(self, command):
            msg = String()
            msg.data = command['control']
            self.agent.publish(msg)
            if command['publish_teleop']:
                drive = AckermannDriveStamped()
                drive.header.stamp = self.get_clock().now().to_msg()
                drive.drive.speed = float(command['speed'])
                drive.drive.steering_angle = float(command['steer'])
                self.teleop.publish(drive)

        def step(self):
            now = time.monotonic()
            if now-self.graph_at >= 1.:
                self.graph_at = now
                # One /teleop publisher is the unchanged key_vel converter;
                # the second is this controller. No third controller may run.
                checks = [('/agent/control', 1), ('/drive', 0 if manual_only else 1), ('/scan', 1),
                          ('/sensors/core', 1), ('/teleop', 2)]
                bad = [topic for topic, count in checks if self.count_publishers(topic) != count]
                if self.count_publishers('/key_vel'):
                    bad.append('/key_vel (기존 수동 키보드)')
                self.graph_error = ('중복 또는 미연결 ROS 제어: '+', '.join(bad)) if bad else ''
            with lock:
                problem, wheel_speed = self.health()
                result = controller.tick(now, problem, wheel_speed)
                self.publish(result)
                if now-self.status_at >= .2:
                    self.status_at = now
                    state = dict(result, wheel_speed_mps=wheel_speed, settings=asdict(settings),
                                 source='survey_browser_keyboard', physical_vehicle_validated=False)
                    msg = String()
                    msg.data = json.dumps(state, ensure_ascii=False)
                    self.status.publish(msg)

        def halt(self):
            with lock:
                controller.stop('조종 프로그램 종료')
                self.publish(dict(control='stop', publish_teleop=True, speed=0., steer=0.))

    rclpy.init()
    node = server = None
    try:
        node = SurveyKeyboard()
        server = make_server(controller, lock, node.health, args.port)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        def interrupt(*_):
            raise KeyboardInterrupt()
        for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(signum, interrupt)
        print('노트북 SSH 포트 전달 후 브라우저에서 여세요: http://127.0.0.1:%d' % args.port, flush=True)
        print('↑/↓ + ←/→ 동시 조종 | %s | S/Space=정지 | 포커스 이탈/입력 지연=정지'
              % ('수동 전용 (L 비활성)' if manual_only else 'L=Model5'), flush=True)
        print('수동 전진 %.2fm/s, 후진 %.2fm/s. 수동 조종은 자동 장애물 회피를 하지 않습니다.'
              % (settings.forward_speed, settings.reverse_speed), flush=True)
        while rclpy.ok():
            rclpy.spin_once(node, timeout_sec=.05)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None and rclpy.ok():
            for _ in range(5):
                node.halt()
                time.sleep(.02)
        if server is not None:
            server.shutdown()
            server.server_close()
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
