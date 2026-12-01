#!/usr/bin/env python3
"""Record calibration signals to CSV on the car (ROS 2 foxy, rclpy). No commands are published.

One row per /scan message:
  t, front_m, left_m, right_m, erpm_meas, odom_v, erpm_cmd, servo_cmd
- front/left/right: median range of beams within +-2 deg of 0, +90, -90 deg (vehicle frame,
  after --yaw-offset-deg). Use a flat wall in front (speed) or a parallel side wall (straightness).
- erpm_meas: /sensors/core state.speed (motor ERPM reported by the VESC)
- odom_v:    /odom twist.twist.linear.x
- erpm_cmd:  /commands/motor/speed (ERPM actually sent to the VESC, after the interpolator)
- servo_cmd: /sensors/servo_position_command (servo value after the driver clip, 0..1)
- servo_req: /commands/servo/position (servo value requested BEFORE the driver clip)

Usage (bringup running with enable_agent:=false, drive with key_teleop):
  python3 hj_calib_record.py --out ~/calib/speed_2mps_run1.csv
Stop with Ctrl+C. Analyse with hj_calib_analyze.py (numpy only).
"""
import argparse
import math
import os
import time

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from nav_msgs.msg import Odometry
from std_msgs.msg import Float64
from vesc_msgs.msg import VescStateStamped


def sector_median(msg, center_rad, half_rad):
    lo = center_rad - half_rad
    hi = center_rad + half_rad
    vals = []
    for i, r in enumerate(msg.ranges):
        a = msg.angle_min + i * msg.angle_increment
        if lo <= a <= hi and math.isfinite(r) and msg.range_min < r < msg.range_max:
            vals.append(r)
    if not vals:
        return float('nan')
    vals.sort()
    return vals[len(vals) // 2]


class Recorder(Node):
    def __init__(self, path, yaw_offset_rad):
        super().__init__('hj_calib_record')
        self.f = open(path, 'w')
        self.f.write('t,front_m,left_m,right_m,erpm_meas,odom_v,erpm_cmd,servo_cmd,servo_req\n')
        self.yaw = yaw_offset_rad
        self.erpm = self.odom = self.cmd = self.servo = self.req = float('nan')
        self.rows = 0
        self.t0 = time.time()
        q = qos_profile_sensor_data
        self.create_subscription(LaserScan, '/scan', self.on_scan, q)
        self.create_subscription(VescStateStamped, '/sensors/core', self.on_core, 10)
        self.create_subscription(Odometry, '/odom', self.on_odom, 10)
        self.create_subscription(Float64, '/commands/motor/speed', self.on_cmd, 10)
        self.create_subscription(Float64, '/sensors/servo_position_command', self.on_servo, 10)
        self.create_subscription(Float64, '/commands/servo/position', self.on_req, 10)
        self.create_timer(2.0, self.status)

    def on_core(self, m):
        self.erpm = m.state.speed

    def on_odom(self, m):
        self.odom = m.twist.twist.linear.x

    def on_cmd(self, m):
        self.cmd = m.data

    def on_servo(self, m):
        self.servo = m.data

    def on_req(self, m):
        self.req = m.data

    def on_scan(self, m):
        t = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9
        h = math.radians(2.0)
        f = sector_median(m, 0.0 + self.yaw, h)
        lft = sector_median(m, math.pi / 2 + self.yaw, h)
        rgt = sector_median(m, -math.pi / 2 + self.yaw, h)
        self.f.write('%.4f,%.4f,%.4f,%.4f,%.1f,%.4f,%.1f,%.4f,%.4f\n' % (
            t, f, lft, rgt, self.erpm, self.odom, self.cmd, self.servo, self.req))
        self.rows += 1

    def status(self):
        self.get_logger().info('rows=%d erpm=%.0f odom=%.2f cmd=%.0f servo=%.3f' % (
            self.rows, self.erpm, self.odom, self.cmd, self.servo))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out', required=True)
    p.add_argument('--yaw-offset-deg', type=float, default=0.0)
    a = p.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(os.path.expanduser(a.out))), exist_ok=True)
    rclpy.init()
    node = Recorder(os.path.expanduser(a.out), math.radians(a.yaw_offset_deg))
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.f.close()
        print('saved %d rows to %s' % (node.rows, a.out))
        node.destroy_node()
        rclpy.try_shutdown() if hasattr(rclpy, 'try_shutdown') else rclpy.shutdown()


if __name__ == '__main__':
    main()
