#!/usr/bin/env python
"""Racing node: LiDAR localization on the map + racing policy (BC + residual PPO), one drive command per scan.

All the logic is in src/f1tenth/racing/car_driver.py (CarDriver, no ROS); this node only passes messages.
  in : scan (LaserScan), sensors/core (VESC state: wheel speed), ackermann_cmd (steering actually sent),
       race_enable (Bool: start / stop driving), initialpose (RViz 2D Pose Estimate: re-localize near it)
  out: drive (AckermannDriveStamped, to ackermann_mux), race/pose (PoseStamped, map frame), race/quality (Float32)
Parameters: config/race.yaml. Driving starts only after race_enable true (or autostart); until then it publishes
speed 0 and keeps localizing, so the pose is settled before the start.
"""
import math
import os
import sys

import rclpy
from rclpy.node import Node
from ackermann_msgs.msg import AckermannDriveStamped
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, Float32
from vesc_msgs.msg import VescStateStamped


def stamp_sec(st):
    return st.sec + st.nanosec * 1e-9


class RaceNode(Node):
    def __init__(self):
        super().__init__('race_node')
        P = {
            'sim_path': 'src/f1tenth',                       # the f1tenth project (racing/, tools/mapping/), from the ws root
            'map': 'installation/maps/QUAL1201',             # <MAP_DIR>/<NAME>, relative to sim_path
            'raceline': '',                                  # '' = <map>/<NAME>_raceline.csv
            'policy': 'runs/bc_QUAL1201_v6/residual/policy.npz',
            'hits': '',                                      # '' = <NAME>_hits.npz next to the map if present; 'none' = map image
            'start_pose': [0.0],                             # [x, y, yaw] rough start; [0.0] = unused
            'start_s': -1.0,                                 # rough start as m along the racing line; < 0 = unused
            'init_win': [1.0, 0.5],                          # search window around the start (m, rad)
            'v_limit': 0.0,                                  # cap on real target speed (m/s); 0 = none
            'lost_stop_time': 0.0,                           # stop if quality < 0.1 this long (s); 0 = never
            'res_q_off': -1.0,                               # residual off (BC alone) while quality < this, + res_hold s; < 0 = always on
            'res_hold': 1.0,
            'alt_hits': '',                                  # map selection: other wall sets, comma-separated SLAM prefixes ('default' = <NAME>_hits.npz, 'image'); '' = off
            'autostart': False,
            'erpm_per_mps': 2950.0,                          # measured: ERPM per real m/s
            'speed_to_erpm_gain': 3350.0,                    # must equal vesc.yaml
            'steer_lag': 0.15,
            'lidar_x': 0.13,                                 # base_link -> laser (static tf in bringup_launch.py)
            'reloc': True,                                   # wrong-lock check along the racing line
            'beam_step': 3,                                  # localizer uses every n-th beam; raise if compute > 20 ms
            'scan_topic': 'scan', 'drive_topic': 'drive', 'core_topic': 'sensors/core', 'cmd_topic': 'ackermann_cmd',
        }
        for k, v in P.items():
            self.declare_parameter(k, v)
        g = lambda k: self.get_parameter(k).value
        root = os.path.abspath(g('sim_path'))
        sys.path.insert(0, root)
        from racing.car_driver import CarDriver
        j = lambda p: p if os.path.isabs(p) else os.path.join(root, p)
        sp = list(g('start_pose'))
        hits = g('hits')
        self.drv = CarDriver(
            j(g('map')), j(g('policy')), raceline_path=j(g('raceline')) if g('raceline') else None,
            hits=False if hits == 'none' else (j(hits) if hits else None),
            start_pose=sp if len(sp) == 3 else None, start_s=g('start_s') if g('start_s') >= 0 else None,
            init_win=tuple(g('init_win')), v_limit=g('v_limit') or None, erpm_per_mps=g('erpm_per_mps'),
            cmd_erpm_gain=g('speed_to_erpm_gain'), steer_lag=g('steer_lag'), lidar_x=g('lidar_x'), beam_step=int(g('beam_step')), reloc=bool(g('reloc')),
            lost_stop_time=g('lost_stop_time'), log=self.get_logger().info,
            res_q_off=g('res_q_off') if g('res_q_off') >= 0 else None, res_hold=g('res_hold'),
            alt_hits=[None if h.strip() == 'default' else (h.strip() if h.strip() == 'image' else j(h.strip()))
                      for h in g('alt_hits').split(',') if h.strip()] or None)
        self.drv.set_enabled(bool(g('autostart')))
        self.get_logger().info(f'[race] map {g("map")}, walls from {self.drv.hits or "map image"}, policy {g("policy")}, '
                               f'start {self.drv.start_pose or "global search"}, v_limit {g("v_limit") or "none"}, '
                               f'{"driving" if self.drv.enabled else "waiting for race_enable"}')

        self.drive_pub = self.create_publisher(AckermannDriveStamped, g('drive_topic'), 10)
        self.pose_pub = self.create_publisher(PoseStamped, 'race/pose', 10)
        self.q_pub = self.create_publisher(Float32, 'race/quality', 10)
        self.create_subscription(LaserScan, g('scan_topic'), self.on_scan, 10)
        self.create_subscription(VescStateStamped, g('core_topic'), self.on_core, 10)
        self.create_subscription(AckermannDriveStamped, g('cmd_topic'), self.on_cmd, 10)
        self.create_subscription(Bool, 'race_enable', self.on_enable, 10)
        self.create_subscription(PoseWithCovarianceStamped, 'initialpose', self.on_initialpose, 10)
        self.n, self.t_sum, self.t_max = 0, 0.0, 0.0

    def on_core(self, m):
        self.drv.on_core(stamp_sec(m.header.stamp), m.state.speed)

    def on_cmd(self, m):
        self.drv.on_steer(stamp_sec(m.header.stamp), m.drive.steering_angle)

    def on_enable(self, m):
        self.drv.set_enabled(m.data)
        self.get_logger().info('[race] ' + ('GO' if m.data else 'STOP'))

    def on_initialpose(self, m):
        q = m.pose.pose.orientation
        yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))
        self.drv.init_near((m.pose.pose.position.x, m.pose.pose.position.y, yaw))
        self.get_logger().info(f'[race] re-localize near ({m.pose.pose.position.x:.2f}, {m.pose.pose.position.y:.2f}, {yaw:.2f})')

    def on_scan(self, m):
        t = stamp_sec(m.header.stamp)
        steer, cmd = self.drv.on_scan(t, m.ranges, m.angle_min, m.angle_increment)
        d = AckermannDriveStamped()
        d.header.stamp = m.header.stamp
        d.drive.steering_angle = steer
        d.drive.speed = cmd
        self.drive_pub.publish(d)
        L = self.drv.last
        p = PoseStamped()
        p.header.stamp = m.header.stamp; p.header.frame_id = 'map'
        p.pose.position.x, p.pose.position.y = L['x'], L['y']
        p.pose.orientation.z, p.pose.orientation.w = math.sin(L['yaw'] / 2), math.cos(L['yaw'] / 2)
        self.pose_pub.publish(p)
        self.q_pub.publish(Float32(data=float(L['quality'])))
        self.n += 1; self.t_sum += L['t_total']; self.t_max = max(self.t_max, L['t_total'])
        if self.n % 200 == 0:  # every ~5 s
            self.get_logger().info(f'[race] s {L["s"]:.1f} m, lat {L["lat_err"]:+.2f} m, q {L["quality"]:.2f} ({L["mode"]}), '
                                   f'v {L["v_wheel"]:.1f} -> {L["v_target"]:.1f} m/s, compute mean {1e3 * self.t_sum / 200:.1f} '
                                   f'max {1e3 * self.t_max:.1f} ms' + (' STOPPED: localization lost' if L['stop_lost'] else ''))
            self.t_sum, self.t_max = 0.0, 0.0


def main(args=None):
    rclpy.init(args=args)
    rclpy.spin(RaceNode())


if __name__ == '__main__':
    main()
