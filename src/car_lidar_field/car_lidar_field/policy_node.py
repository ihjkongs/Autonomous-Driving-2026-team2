"""Upstream NumPy CarDriver, candidates only; never publishes /drive."""
import json
import time
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from vesc_msgs.msg import VescStateStamped
from ackermann_msgs.msg import AckermannDriveStamped
from std_msgs.msg import Bool, String
from .common import prepare, main_node


def stamp(t):
    return t.sec+t.nanosec*1e-9


class TrialPolicy(Node):
    def __init__(self):
        super().__init__('car_lidar_policy')
        self.profile, self.p, self.cap = prepare(self)
        from model_profile import scan_array, prediction_packet
        self.scan_array, self.prediction_packet = scan_array, prediction_packet
        self.driver = self.profile.make_driver(self.cap)
        self.seq = 0
        self.pub = self.create_publisher(String, '/car_lidar/candidate', 1)
        self.pred = self.create_publisher(AckermannDriveStamped, '/car_lidar/prediction', 1)
        self.create_subscription(LaserScan, '/scan', self.on_scan, qos_profile_sensor_data)
        self.create_subscription(VescStateStamped, '/sensors/core', self.on_core, 1)
        self.create_subscription(AckermannDriveStamped, '/ackermann_cmd', self.on_command, 1)
        self.create_subscription(Bool, '/car_lidar/armed', self.on_armed, 1)
        self.get_logger().info('LiDAR-only %s; gate=%s; cap=%.1f m/s; measured ERPM/mps=3350; no map/localizer; waiting for L' %
                               (self.profile.solo, self.profile.gate, self.cap))

    def on_core(self, m):
        self.driver.on_core(stamp(m.header.stamp), m.state.speed)

    def on_command(self, m):
        self.driver.on_steer(stamp(m.header.stamp), m.drive.steering_angle)

    def on_armed(self, m):
        self.driver.set_enabled(m.data)

    def on_scan(self, m):
        began = time.perf_counter()
        self.seq += 1
        packet = dict(valid=False, seq=self.seq, input_stamp=stamp(m.header.stamp), speed_cap_mps=self.cap)
        try:
            scan = self.scan_array(m.ranges, m.angle_min, m.angle_increment)
            steering, command = self.driver.on_scan(packet['input_stamp'], scan, m.angle_min, m.angle_increment)
            packet = self.prediction_packet(self.driver, self.seq, packet['input_stamp'], steering, command, self.cap)
            packet['compute_ms'] = 1000*(time.perf_counter()-began)
            encoded = json.dumps(packet, allow_nan=False)
            pred = AckermannDriveStamped()
            pred.header = m.header
            pred.drive.steering_angle, pred.drive.speed = steering, command
            self.pred.publish(pred)
        except Exception as exc:
            packet.update(valid=False, error=str(exc), compute_ms=1000*(time.perf_counter()-began))
            encoded = json.dumps(packet)
            self.get_logger().error('Prediction rejected: '+str(exc))
        self.pub.publish(String(data=encoded))


def main(args=None):
    main_node(TrialPolicy, args)
