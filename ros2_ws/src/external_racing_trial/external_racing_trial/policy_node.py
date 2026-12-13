"""Unmodified upstream CarDriver, producing candidates only; no /drive publisher."""
import json
import time
import numpy as np
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from vesc_msgs.msg import VescStateStamped
from ackermann_msgs.msg import AckermannDriveStamped
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import Bool, String
from .common import prepare, main_node


def stamp(t):
    return t.sec+t.nanosec*1e-9


class TrialPolicy(Node):
    def __init__(self):
        super().__init__('external_trial_policy')
        self.profile, self.p, self.cap = prepare(self)
        self.driver = self.profile.make_driver(self.cap)
        self.seq = 0
        self.pub = self.create_publisher(String, '/external_trial/candidate', 1)
        self.pred = self.create_publisher(AckermannDriveStamped, '/external_trial/prediction', 1)
        self.pose = self.create_publisher(PoseStamped, '/external_trial/pose', 1)
        self.create_subscription(LaserScan, '/scan', self.on_scan, qos_profile_sensor_data)
        self.create_subscription(VescStateStamped, '/sensors/core', self.on_core, 1)
        self.create_subscription(AckermannDriveStamped, '/ackermann_cmd', self.on_command, 1)
        self.create_subscription(Bool, '/external_trial/armed', self.on_armed, 1)
        self.get_logger().info('External v10b/2343 loaded: NumPy policy CPU, %s localization; candidate output only; speed cap %.1f; START s=15.0' % (self.p.get('execution', {}).get('localization_backend', 'numpy'), self.cap))

    def on_core(self, m):
        self.driver.on_core(stamp(m.header.stamp), m.state.speed)

    def on_command(self, m):
        self.driver.on_steer(stamp(m.header.stamp), m.drive.steering_angle)

    def on_armed(self, m):
        self.driver.set_enabled(m.data)

    def on_scan(self, m):
        t0 = time.perf_counter()
        self.seq += 1
        packet = dict(valid=False, seq=self.seq, input_stamp=stamp(m.header.stamp), speed_cap_mps=self.cap)
        try:
            scan = np.asarray(m.ranges, np.float32)
            if (scan.shape not in ((1080,), (1081,)) or
                    abs(m.angle_min+2.355) > .02 or
                    abs(m.angle_increment*(len(scan)-1)-4.71) > .03 or
                    np.mean(np.isfinite(scan) & (scan > .05) & (scan < 29.9)) < .35):
                raise ValueError('Unexpected scan shape, field of view or finite returns')
            steering, command = self.driver.on_scan(packet['input_stamp'], scan, m.angle_min, m.angle_increment)
            last = self.driver.last
            packet.update(valid=True, steering_rad=float(steering), command_speed_mps=float(command),
                          target_speed_mps=float(last['v_target']), quality=float(last['quality']),
                          x=float(last['x']), y=float(last['y']), yaw=float(last['yaw']),
                          s=float(last['s']), residual_on=bool(last['res_on']), mode=str(last['mode']),
                          localization_ms=1000*float(last['t_loc']),
                          localization_twin_active=self.driver.loc.twin is not None,
                          localization_challenger_active=self.driver.loc.chal is not None,
                          model_enabled=bool(self.driver.enabled))
            packet['compute_ms'] = 1000*(time.perf_counter()-t0)
            encoded = json.dumps(packet, allow_nan=False)
            pred = AckermannDriveStamped()
            pred.header = m.header
            pred.drive.steering_angle, pred.drive.speed = steering, command
            self.pred.publish(pred)
            pose = PoseStamped()
            pose.header.stamp = m.header.stamp; pose.header.frame_id = 'map'
            pose.pose.position.x, pose.pose.position.y = packet['x'], packet['y']
            pose.pose.orientation.z = float(np.sin(packet['yaw']/2))
            pose.pose.orientation.w = float(np.cos(packet['yaw']/2))
            self.pose.publish(pose)
        except Exception as exc:
            packet.update(valid=False, error=str(exc), compute_ms=1000*(time.perf_counter()-t0))
            encoded = json.dumps(packet)
            self.get_logger().error('Prediction rejected: '+str(exc))
        self.pub.publish(String(data=encoded))


def main(args=None):
    main_node(TrialPolicy, args)
