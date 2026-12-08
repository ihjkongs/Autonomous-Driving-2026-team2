"""Separate Model25 executable; the normal Model24 agent remains unchanged."""
import json
import math
from pathlib import Path
import time
import sys

import numpy as np
import rclpy
from ackermann_msgs.msg import AckermannDriveStamped
from geometry_msgs.msg import Point32, PoseStamped, PoseWithCovarianceStamped
from nav_msgs.msg import OccupancyGrid, Path as PathMessage
from sensor_msgs.msg import PointCloud
from std_msgs.msg import String
from vesc_msgs.msg import VescStateStamped

from f1tenth_stack.agent_node import AgentNode
from f1tenth_stack.mapped_route import MappedPolicy, sha


class Model25Node(AgentNode):
    def __init__(self):
        super().__init__()
        self.declare_parameter('map_profile_file', '')
        self.declare_parameter('map_mode', 'shadow')
        if (self.policy_runtime is None or self.left_assist is not None
                or self.response_compensator is not None or self.params['enable_speed_limiter']
                or not self.params['keyboard_control']):
            raise ValueError('Model25 requires standalone policy, keyboard control and no stacked modifiers')
        root = Path(self.params['project_root']).expanduser().resolve()
        profile = Path(self.get_parameter('map_profile_file').value)
        if not profile.is_absolute():
            profile = root/profile
        manifest = json.loads((profile.parent/'deployment.json').read_text())
        for name, digest in manifest['files_sha256'].items():
            if sha(root/name) != digest:
                raise ValueError('Model25 release file changed: '+name)
        mode = self.get_parameter('map_mode').value
        if mode == 'active' and not self.dry_run and not manifest.get('active_drive_qualified', False):
            raise ValueError('Model25 active drive is not qualified. Use dry-run or shadow; see its validation report.')
        if (sha(profile) != manifest['profile_sha256']
                or sha(self.params['policy_file']) != manifest['base_policy_sha256']):
            raise ValueError('Model25 profile or parent policy hash mismatch')
        self.mapped = MappedPolicy(self.policy_runtime, profile, root,
                                  self.params['speed_limit'], mode)
        self.policy_runtime = self.mapped
        self.map_status = self.create_publisher(String, '/model25/status', 1)
        self.map_pose = self.create_publisher(PoseWithCovarianceStamped, '/model25/pose', 1)
        self.map_scan = self.create_publisher(PointCloud, '/model25/scan_points', 1)
        self.map_pub = self.create_publisher(OccupancyGrid, '/model25/map', 1)
        self.route_pub = self.create_publisher(PathMessage, '/model25/reference_path', 1)
        self.base_command_pub = self.create_publisher(AckermannDriveStamped, '/model25/nominal_command', 1)
        self.route_command_pub = self.create_publisher(AckermannDriveStamped, '/model25/route_candidate', 1)
        self.create_subscription(PoseWithCovarianceStamped, '/model25/initialpose', self.initial_pose, 1)
        self.create_subscription(VescStateStamped, '/sensors/core', self.wheel_measurement, 1)
        self.create_timer(1., self.publish_map)
        self.vesc_gain = manifest['expected_vehicle_calibration']['speed_to_erpm_gain']
        self.vesc_offset = manifest['expected_vehicle_calibration']['speed_to_erpm_offset']
        self.last_diagnostic = 0.
        # Reuse only the ROS-free viewer, not its AMCL launch or TF publishers.
        sys.path.insert(0, str(root/'src/f1tenth_ros/f1tenth_monitor'))
        from f1tenth_monitor.core import MapData, MonitorState
        from f1tenth_monitor.server import MonitorServer
        self.view = MonitorState(MapData(self.mapped.grid.path), source='model25_causal')
        self.initial_pub = self.create_publisher(PoseWithCovarianceStamped, '/model25/initialpose', 1)
        self.viewer = MonitorServer(self.view, 8789, on_initial=self.viewer_initial_pose)
        self.viewer.start()
        self.get_logger().info('Model25 map_mode=%s; initialize /model25/initialpose before active control. '
                               'Shadow mode executes the unchanged Model24 parent.' % self.mapped.mode)
        self.get_logger().info('Model25 map/initial pose viewer: http://127.0.0.1:8789 (SSH tunnel).')

    def viewer_initial_pose(self, x, y, yaw):
        if self.keyboard_enabled:
            raise ValueError('Press s before setting the map pose.')
        msg = PoseWithCovarianceStamped(); msg.header.frame_id = 'map'
        msg.pose.pose.position.x = x; msg.pose.pose.position.y = y
        msg.pose.pose.orientation.z = math.sin(yaw/2); msg.pose.pose.orientation.w = math.cos(yaw/2)
        self.initial_pub.publish(msg)

    def initial_pose(self, msg):
        if self.keyboard_enabled:
            self.get_logger().error('Press s before changing the initial map pose.')
            return
        if msg.header.frame_id.strip('/') != 'map':
            return
        try:
            q = msg.pose.pose.orientation
            values = np.array([q.x, q.y, q.z, q.w], float)
            if not np.isfinite(values).all() or np.linalg.norm(values) < 1e-9:
                raise ValueError('Invalid initial orientation')
            x, y, z, w = values/np.linalg.norm(values)
            yaw = math.atan2(2*(w*z+x*y), 1-2*(y*y+z*z))
            p = msg.pose.pose.position
            self.mapped.initialize([p.x, p.y, yaw], time.monotonic())
            self.get_logger().info('Model25 initial pose received; waiting for scan-to-map convergence.')
        except ValueError as exc:
            self.get_logger().error(str(exc))

    def wheel_measurement(self, msg):
        speed = (msg.state.speed-self.vesc_offset)/self.vesc_gain
        age = (self.get_clock().now().nanoseconds-
               (msg.header.stamp.sec*10**9+msg.header.stamp.nanosec))/1e9
        if np.isfinite(speed) and -.05 <= age < .15 and -.2 <= speed <= 12.:
            self.mapped.localizer.motion.wheel = (time.monotonic(), max(0., float(speed)))
            if hasattr(self, 'view'):
                state = msg.state
                self.view.update_telemetry('vehicle', dict(speed_mps=float(speed), erpm=state.speed,
                    motor_current_a=state.current_motor, voltage_v=state.voltage_input,
                    fault_code=state.fault_code))

    def scan_callback(self, scan):
        # The base constructor registers this callback but spinning begins only
        # after the subclass has finished creating its independent map runtime.
        if not hasattr(self, 'mapped'):
            return
        self.mapped.ingest_raw(scan.ranges, scan.angle_min, scan.angle_increment, scan.time_increment)
        if not self.keyboard_enabled:
            age = (self.get_clock().now().nanoseconds-
                   (scan.header.stamp.sec*10**9+scan.header.stamp.nanosec))/1e9
            if -.05 <= age <= self.params['scan_timeout']:
                try:
                    self.mapped.track_only(self.getObs(scan), time.monotonic())
                except (ValueError, np.linalg.LinAlgError) as exc:
                    self.get_logger().error('Map initialization: '+str(exc))
        super().scan_callback(scan)
        for key, publisher in [('nominal', self.base_command_pub), ('candidate', self.route_command_pub)]:
            command = self.mapped.status.get(key)
            if command is not None:
                message = AckermannDriveStamped(); message.header = scan.header
                message.drive.steering_angle, message.drive.speed = map(float, command)
                publisher.publish(message)
        now = time.monotonic()
        if now-self.last_diagnostic >= .10:
            self.last_diagnostic = now
            self.publish_diagnostic(scan)

    def publish_diagnostic(self, scan):
        stamp_ns = (scan.header.stamp.sec*10**9+scan.header.stamp.nanosec
                    +int((len(scan.ranges)-1)*scan.time_increment*.5*1e9))
        status = dict(self.mapped.status, scan_mid_stamp_s=stamp_ns/1e9,
                      keyboard_enabled=self.keyboard_enabled, dry_run=self.dry_run)
        out = String(); out.data = json.dumps(status, allow_nan=False)
        self.map_status.publish(out)
        loc = status.get('localization', {})
        if loc.get('pose') is None:
            return
        x, y, yaw = loc['pose']
        msg = PoseWithCovarianceStamped()
        msg.header.frame_id = 'map'
        # Registration deskews to the middle of this scan. Do not label an
        # older scan pose with a later publication time.
        msg.header.stamp.sec, msg.header.stamp.nanosec = divmod(stamp_ns, 10**9)
        msg.pose.pose.position.x = x; msg.pose.pose.position.y = y
        msg.pose.pose.orientation.z = math.sin(yaw/2)
        msg.pose.pose.orientation.w = math.cos(yaw/2)
        cov = np.zeros((6, 6)); cov[np.ix_([0, 1, 5], [0, 1, 5])] = loc['covariance']
        msg.pose.covariance = cov.reshape(-1).tolist()
        self.map_pose.publish(msg)
        cloud = PointCloud(); cloud.header = msg.header
        raw = np.asarray(scan.ranges)[::6]
        angles = scan.angle_min+np.arange(0, len(scan.ranges), 6)*scan.angle_increment
        good = np.isfinite(raw)&(raw>.1)&(raw<12.)
        sx = raw[good]*np.cos(angles[good])+.13; sy = raw[good]*np.sin(angles[good])
        points = np.c_[x+np.cos(yaw)*sx-np.sin(yaw)*sy, y+np.sin(yaw)*sx+np.cos(yaw)*sy]
        cloud.points = [Point32(x=float(px), y=float(py), z=0.) for px, py in points]
        self.map_scan.publish(cloud)
        self.view.update_scan(np.c_[sx, sy])
        self.view.frame([x, y, yaw], points, np.asarray(loc['covariance']),
                        stamp_ns/1e9, source_frame='base_link')
        if not loc['valid']:
            self.view.unavailable('Model25: '+loc.get('reason', 'localization uncertain'))
        for label in ['nominal', 'candidate', 'selected']:
            value = status.get(label)
            if value is not None:
                self.view.update_telemetry(label, dict(steering_rad=value[0], speed_mps=value[1]))
                alias = {'nominal':'prediction', 'selected':'command'}.get(label)
                if alias:
                    self.view.update_telemetry(alias, dict(steering_rad=value[0], speed_mps=value[1]))

    def destroy_node(self):
        if hasattr(self, 'viewer'):
            self.viewer.close()
        return super().destroy_node()

    def publish_map(self):
        grid = self.mapped.grid
        msg = OccupancyGrid(); msg.header.frame_id = 'map'; msg.header.stamp = self.get_clock().now().to_msg()
        msg.info.resolution = grid.resolution; msg.info.width = grid.width; msg.info.height = grid.height
        msg.info.origin.position.x, msg.info.origin.position.y = map(float, grid.origin[:2])
        msg.info.origin.orientation.z = math.sin(grid.origin[2]/2)
        msg.info.origin.orientation.w = math.cos(grid.origin[2]/2)
        msg.data = np.where(grid.free, 0, np.where(grid.observed_occupied, 100, -1)).astype(int).reshape(-1).tolist()
        self.map_pub.publish(msg)
        route = PathMessage(); route.header = msg.header
        for xy, yaw in zip(self.mapped.route.xy, self.mapped.route.heading):
            pose = PoseStamped(); pose.header = msg.header
            pose.pose.position.x, pose.pose.position.y = map(float, xy)
            pose.pose.orientation.z = math.sin(yaw/2); pose.pose.orientation.w = math.cos(yaw/2)
            route.poses.append(pose)
        self.route_pub.publish(route)


def main(args=None):
    rclpy.init(args=args); node = None
    try:
        node = Model25Node(); rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            if rclpy.ok():
                node.stop()
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
