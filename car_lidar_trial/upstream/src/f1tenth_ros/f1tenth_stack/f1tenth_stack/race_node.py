#!/usr/bin/env python
"""Racing node: LiDAR localization on the map + racing policy (BC + residual PPO), one drive command per scan.

All the logic is in src/f1tenth/racing/car_driver.py (CarDriver, no ROS); this node only passes messages.
  in : scan (LaserScan), sensors/core (VESC state: wheel speed), ackermann_cmd (steering actually sent),
       race_enable (Bool: start / stop driving), initialpose (RViz 2D Pose Estimate: re-localize near it)
  out: drive (AckermannDriveStamped, to ackermann_mux), race/pose (PoseStamped, map frame), race/quality (Float32)
Parameters: config/race.yaml. Driving starts only after race_enable true (or autostart); until then it publishes
speed 0 and keeps localizing, so the pose is settled before the start.
obs_mode lidar (config/race_lidar.yaml, 12/13): LiDAR-only policy, no map and no localizer (race/pose is not published).
gate_policy (lidar only, 12/14): other-car gate (racing/opp_gate.py); publishes race/gate_d (Float32: range used for the
speed cap, m; -1 = none) and race/gate_use (Bool: head-to-head policy driving) for rosbag checks.
"""
import math
import os
import sys
import threading

# numpy's BLAS must not spread these small matrix ops over all cores (Jetson: thread hand-offs cost more than the work)
for _k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_k, '1')

import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile
try:
    from rclpy.qos import ReliabilityPolicy, HistoryPolicy
except ImportError:  # older rclpy names
    from rclpy.qos import QoSReliabilityPolicy as ReliabilityPolicy, QoSHistoryPolicy as HistoryPolicy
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
            'async_loc': 'off',                              # 'process' (Jetson): localizer in its own process; the policy acts on every scan at once
                                                             # from the newest localizer pose carried forward, so the command delay no longer
                                                             # depends on the localizer's compute. 'thread': same in a thread (GIL waits). 'off': one callback
            'refine_iters': 6,                               # localizer Gauss-Newton steps while tracking (light: 3)
            'lazy_pred': False,                              # localizer: skip the prediction's fit when the match is close (light: true)
            'fast_every': 2,                                 # full scan-match search every n-th scan while tracking well (0 = only when needed); else refine from the prediction
            'scan_queue': 1,                                 # scans waiting while one is processed: 1 = only the newest (no backlog when compute > scan period)
            'obs_mode': 'pose',                              # 'pose' (map + localizer) or 'lidar' (LiDAR-only policy: map, hits, localizer settings unused)
            'gate_policy': '',                               # lidar only: head-to-head policy while a moving car is seen ahead; '' = gate off
            'gate_d_stop': 1.2,                              # gate: command 0 m/s while the car ahead is closer than this (m); 0 = stop off
            'gate_a_cap': 3.0,                               # gate: speed cap sqrt(2 a (range - d0)) (m/s^2)
            'gate_d0': 1.0,                                  # gate: range kept at the cap's end (m)
            'gate_vthr': 1.0,                                # gate: a candidate counts as a car only if it moves forward faster than this (m/s)
            'gate_hold': 1.0,                                # gate: head-to-head policy stays this long after the car drops out of view (s)
            'gate_mem': 0.5,                                 # gate: cap kept this long after the car drops out of view (s)
            'gate_ramp': 8.0,                                # gate: the cap asks for at most this braking below the current speed (m/s^2); 0 = off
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
            lost_stop_time=g('lost_stop_time'), log=self.get_logger().info, loc_opts=dict(fast_every=int(g('fast_every')), refine_iters=int(g('refine_iters')), lazy_pred=bool(g('lazy_pred'))),
            res_q_off=g('res_q_off') if g('res_q_off') >= 0 else None, res_hold=g('res_hold'),
            alt_hits=[None if h.strip() == 'default' else (h.strip() if h.strip() == 'image' else j(h.strip()))
                      for h in g('alt_hits').split(',') if h.strip()] or None,
            obs_mode=str(g('obs_mode')),
            gate_policy=j(g('gate_policy')) if g('gate_policy') else None,
            gate_opts=dict(d_stop=float(g('gate_d_stop')), a_cap=float(g('gate_a_cap')), d0=float(g('gate_d0')),
                           vthr=float(g('gate_vthr')), hold=float(g('gate_hold')), mem=float(g('gate_mem')),
                           ramp=float(g('gate_ramp'))))
        self.lidar = self.drv.obs_mode == 'lidar'
        self.drv.set_enabled(bool(g('autostart')))
        if self.lidar:
            self.get_logger().info(f'[race] LiDAR-only policy {g("policy")} (no map, no localizer), v_limit {g("v_limit") or "none"}, '
                                   f'{"driving" if self.drv.enabled else "waiting for race_enable"}')
            if self.drv.gate is not None:
                gt = self.drv.gate
                self.get_logger().info(f'[race] other-car gate ON: {g("gate_policy")} near a moving car; cap a {gt.a_cap} d0 {gt.d0}, '
                                       f'stop {"< %.2f m" % gt.d_stop if gt.d_stop > 0 else "off"}, vthr {gt.mc.vthr} m/s, hold {gt.hold} s, mem {gt.mem} s, ramp {gt.ramp} m/s^2')
        else:
            self.get_logger().info(f'[race] map {g("map")}, walls from {self.drv.hits or "map image"}, policy {g("policy")}, '
                                   f'start {self.drv.start_pose or "global search"}, v_limit {g("v_limit") or "none"}, '
                                   f'{"driving" if self.drv.enabled else "waiting for race_enable"}')

        self.drive_pub = self.create_publisher(AckermannDriveStamped, g('drive_topic'), 10)
        self.pose_pub = self.create_publisher(PoseStamped, 'race/pose', 10)
        self.q_pub = self.create_publisher(Float32, 'race/quality', 10)
        self.gd_pub = self.create_publisher(Float32, 'race/gate_d', 10)
        self.gu_pub = self.create_publisher(Bool, 'race/gate_use', 10)
        self.g_use = self.g_stop = self.g_acc = 0
        # best effort + keep last n: when a scan takes longer than the scan period, the next callback gets the newest
        # scan instead of working through a backlog (with the old depth 10 the commands fell up to 10 scans behind)
        self.create_subscription(LaserScan, g('scan_topic'), self.on_scan,
                                 QoSProfile(depth=int(g('scan_queue')), reliability=ReliabilityPolicy.BEST_EFFORT, history=HistoryPolicy.KEEP_LAST))
        self.create_subscription(VescStateStamped, g('core_topic'), self.on_core, 10)
        self.create_subscription(AckermannDriveStamped, g('cmd_topic'), self.on_cmd, 10)
        self.create_subscription(Bool, 'race_enable', self.on_enable, 10)
        self.create_subscription(PoseWithCovarianceStamped, 'initialpose', self.on_initialpose, 10)
        self.n, self.t_sum, self.t_max, self.lag_max, self.n_skip, self.t_last = 0, 0.0, 0.0, 0.0, 0, None
        self.period = None
        self.async_loc = str(g('async_loc')).lower()
        self.async_loc = '' if self.async_loc in ('off', 'false', '0', '') or self.lidar else self.async_loc
        self.loc_new, self.loc_ev = None, threading.Event()
        self.loc_n, self.loc_tsum, self.loc_tmax, self.age_max = 0, 0.0, 0.0, 0.0
        if self.async_loc == 'process':
            self.drv.start_loc_process()
        elif self.async_loc == 'thread':
            sys.setswitchinterval(0.001)  # the scan callback gets the GIL back within ~1 ms while the localizer runs
            threading.Thread(target=self.loc_worker, daemon=True).start()
        elif self.async_loc:
            raise ValueError(f'async_loc must be off, process or thread, not {self.async_loc}')
        if self.async_loc:
            self.get_logger().info(f'[race] async localizer ({self.async_loc}): policy acts on every scan from the newest localizer pose')

    def loc_worker(self):
        """localizer thread: always works on the newest scan; scans that arrive meanwhile replace each other."""
        while rclpy.ok():
            if not self.loc_ev.wait(0.5):
                continue
            self.loc_ev.clear()
            item = self.loc_new
            if item is None:
                continue
            try:
                self.drv.localize(*item)
            except Exception as e:  # keep the thread alive; act() keeps using the last pose
                self.get_logger().error(f'[race] localizer: {e!r}')
                continue
            tl = self.drv.loc_state[7]
            self.loc_n += 1; self.loc_tsum += tl; self.loc_tmax = max(self.loc_tmax, tl)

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
        lag = self.get_clock().now().nanoseconds * 1e-9 - t  # scan start -> now (same clock on the car)
        if self.t_last is not None:
            gap = t - self.t_last
            self.period = gap if self.period is None else min(self.period, gap) if gap > 1e-3 else self.period
            if self.period and gap > 1.5 * self.period:
                self.n_skip += int(round(gap / self.period)) - 1
        self.t_last = t
        if self.async_loc == 'process':
            ranges = np.asarray(m.ranges, np.float32)
            self.drv.submit_scan(t, ranges, m.angle_min, m.angle_increment)
            steer, cmd = self.drv.act(t, ranges)
        elif self.async_loc == 'thread':
            ranges = np.asarray(m.ranges, np.float32)
            self.loc_new = (t, ranges, m.angle_min, m.angle_increment); self.loc_ev.set()
            steer, cmd = self.drv.act(t, ranges)
        else:
            steer, cmd = self.drv.on_scan(t, m.ranges, m.angle_min, m.angle_increment)
        d = AckermannDriveStamped()
        d.header.stamp = m.header.stamp
        d.drive.steering_angle = steer
        d.drive.speed = cmd
        self.drive_pub.publish(d)
        L = self.drv.last
        if not self.lidar:
            p = PoseStamped()
            p.header.stamp = m.header.stamp; p.header.frame_id = 'map'
            p.pose.position.x, p.pose.position.y = L['x'], L['y']
            p.pose.orientation.z, p.pose.orientation.w = math.sin(L['yaw'] / 2), math.cos(L['yaw'] / 2)
            self.pose_pub.publish(p)
            self.q_pub.publish(Float32(data=float(L['quality'])))
        if L.get('gate') is not None:
            self.gd_pub.publish(Float32(data=float(L['gate_d']) if L['gate_d'] is not None else -1.0))
            self.gu_pub.publish(Bool(data=bool(L['gate_use'])))
            self.g_use += bool(L['gate_use']); self.g_stop += bool(L['gate_stop']); self.g_acc += bool(L['gate']['accepted'])
        self.n += 1; self.t_sum += L['t_total']; self.t_max = max(self.t_max, L['t_total']); self.lag_max = max(self.lag_max, lag + L['t_total'])
        self.age_max = max(self.age_max, L.get('loc_age', 0.0))
        if self.n % 200 == 0:  # every 200 processed scans (5 s at 40 Hz)
            if self.async_loc == 'process':
                self.loc_n, self.loc_tsum, self.loc_tmax = self.drv.loc_n, self.drv.loc_tsum, self.drv.loc_tmax
                self.drv.loc_n, self.drv.loc_tsum, self.drv.loc_tmax = 0, 0.0, 0.0
            self.get_logger().info((f'[race] lidar, ' if self.lidar else f'[race] s {L["s"]:.1f} m, lat {L["lat_err"]:+.2f} m, q {L["quality"]:.2f} ({L["mode"]}), ')
                                   + f'v {L["v_wheel"]:.1f} -> {L["v_target"]:.1f} m/s, compute mean {1e3 * self.t_sum / 200:.1f} '
                                   f'max {1e3 * self.t_max:.1f} ms, scan->cmd max {1e3 * self.lag_max:.0f} ms, skipped scans {self.n_skip}'
                                   + (f' | localizer {self.loc_n} scans, mean {1e3 * self.loc_tsum / max(self.loc_n, 1):.1f} max {1e3 * self.loc_tmax:.1f} ms, '
                                      f'pose age max {1e3 * self.age_max:.0f} ms' if self.async_loc else '')
                                   + (' STOPPED: localization lost' if L['stop_lost'] else '')
                                   + (f' | gate: car seen {self.g_acc}, h2h policy {self.g_use}, stop {self.g_stop} of 200 scans' if L.get('gate') is not None else ''))
            self.g_use = self.g_stop = self.g_acc = 0
            self.t_sum, self.t_max, self.lag_max, self.n_skip = 0.0, 0.0, 0.0, 0
            self.loc_n, self.loc_tsum, self.loc_tmax, self.age_max = 0, 0.0, 0.0, 0.0


def main(args=None):
    rclpy.init(args=args)
    rclpy.spin(RaceNode())


if __name__ == '__main__':
    main()
