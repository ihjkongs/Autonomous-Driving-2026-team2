"""Shared ROS wiring for survey keyboards; imported only on the Jetson."""
from dataclasses import asdict
import json
import math
import time


def make_node(controller, lock, manual_only=False, source='survey_browser_keyboard',
              transport_health=None, before_step=None):
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from ackermann_msgs.msg import AckermannDriveStamped
    from sensor_msgs.msg import LaserScan
    from std_msgs.msg import String
    from vesc_msgs.msg import VescStateStamped
    settings = controller.settings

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
            if not problem and transport_health is not None:
                problem = transport_health()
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
                if before_step is not None:
                    before_step(now, problem, wheel_speed)
                result = controller.tick(now, problem, wheel_speed)
                self.publish(result)
                if now-self.status_at >= .2:
                    self.status_at = now
                    state = dict(result, wheel_speed_mps=wheel_speed, settings=asdict(settings),
                                 source=source, physical_vehicle_validated=False)
                    msg = String()
                    msg.data = json.dumps(state, ensure_ascii=False)
                    self.status.publish(msg)

        def halt(self):
            with lock:
                controller.stop('조종 프로그램 종료')
                self.publish(dict(control='stop', publish_teleop=True, speed=0., steer=0.))

    return SurveyKeyboard()
