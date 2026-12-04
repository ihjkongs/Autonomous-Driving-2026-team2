"""Receive ROS measurements, expose a local monitor, and publish RViz diagnostics.

This node never publishes motor, servo or drive commands. The only input sent to
another algorithm is the user's initial map pose, to a dedicated AMCL topic.
"""
import math
import json
from collections import deque
import threading
import time

import numpy as np
import rclpy
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data, QoSProfile, DurabilityPolicy
from rclpy.time import Time
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped
from nav_msgs.msg import Path as PathMessage
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String
from ackermann_msgs.msg import AckermannDriveStamped
from vesc_msgs.msg import VescStateStamped
from visualization_msgs.msg import Marker
from tf2_ros import Buffer, TransformListener, TransformException

from .core import MapData, MonitorState, scan_points, transform_points, yaw_from_quaternion
from .server import MonitorServer


class TrackMonitor(Node):
    def __init__(self):
        super().__init__('track_monitor')
        defaults = dict(map_yaml='', map_frame='map', base_frame='base_link',
                        scan_topic='/scan', command_topic='/drive',
                        prediction_topic='/agent/prediction', core_topic='/sensors/core',
                        amcl_pose_topic='/track_monitor/amcl_pose',
                        initial_pose_topic='/track_monitor/initialpose',
                        data_source='live',
                        port=8765, update_hz=10., max_path_points=4000,
                        speed_to_erpm_gain=3350., speed_to_erpm_offset=0.)
        self.p = {key:self.declare_parameter(key, value).value for key,value in defaults.items()}
        if not 1<=self.p['update_hz']<=20 or abs(self.p['speed_to_erpm_gain'])<1:
            raise ValueError('Invalid monitor rate or speed calibration')
        self.state = MonitorState(MapData(self.p['map_yaml']), source=self.p['data_source'],
                                  max_path=self.p['max_path_points'])
        self.buffer = Buffer(cache_time=Duration(seconds=10.))
        self.listener = TransformListener(self.buffer, self)
        self.pending_scan = None
        self.scan_queue = deque(maxlen=80)
        self.last_relay_stamp = None
        self.last_processed_stamp = None
        self.last_covariance = None
        self.covariance_time = None
        self.last_initial_stamp_ns = None
        self.last_initial_key = None
        self.scan_lock = threading.Lock()
        self.initial_pub = self.create_publisher(PoseWithCovarianceStamped, self.p['initial_pose_topic'], 10)
        self.scan_pub = self.create_publisher(LaserScan, '/track_monitor/localization_scan', qos_profile_sensor_data)
        self.pose_pub = self.create_publisher(PoseStamped, '/track_monitor/pose', 1)
        self.path_pub = self.create_publisher(PathMessage, '/track_monitor/path', 1)
        self.status_pub = self.create_publisher(String, '/track_monitor/status', 1)
        self.marker_pub = self.create_publisher(Marker, '/track_monitor/vehicle_marker', 1)
        self.create_subscription(LaserScan, self.p['scan_topic'], self.scan, qos_profile_sensor_data)
        self.create_subscription(PoseWithCovarianceStamped, self.p['amcl_pose_topic'], self.amcl,
                                 QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.create_subscription(PoseWithCovarianceStamped, self.p['initial_pose_topic'],
                                 self.initial_observed, 10)
        self.create_subscription(AckermannDriveStamped, self.p['command_topic'],
                                 lambda msg:self.command('command', msg), qos_profile_sensor_data)
        self.create_subscription(AckermannDriveStamped, self.p['prediction_topic'],
                                 lambda msg:self.command('prediction', msg), qos_profile_sensor_data)
        self.create_subscription(VescStateStamped, self.p['core_topic'], self.core, qos_profile_sensor_data)
        self.create_timer(1./self.p['update_hz'], self.process_scan)
        self.create_timer(1., self.publish_diagnostics)
        if self.p['data_source']=='rosbag':
            self.replay_pub = self.create_publisher(String, '/track_monitor/replay_control', 10)
            self.create_subscription(String, '/track_monitor/replay_status', self.replay_status, 10)
        self.server = MonitorServer(self.state, self.p['port'], on_initial=self.initialize,
            on_playback=self.replay_control if self.p['data_source']=='rosbag' else None)
        self.server.start()
        self.get_logger().info('Map monitor: http://127.0.0.1:%d; waiting for AMCL map pose. No driving commands are published.' % self.server.port)

    def scan(self, msg):
        with self.scan_lock:
            self.pending_scan = (msg, time.monotonic())
            self.scan_queue.append(self.pending_scan)
        points = scan_points(msg.ranges, msg.angle_min, msg.angle_increment,
                             msg.range_min, msg.range_max)
        self.state.update_scan(points)

    def amcl(self, msg):
        if msg.header.frame_id.strip('/')!=self.p['map_frame'].strip('/'):
            return
        stamp = Time.from_msg(msg.header.stamp).nanoseconds
        if self.last_initial_stamp_ns is not None and stamp<self.last_initial_stamp_ns:
            return
        covariance = np.array(msg.pose.covariance).reshape(6, 6)[np.ix_([0,1,5],[0,1,5])]
        if not np.isfinite(covariance).all():
            return
        self.last_covariance = covariance
        self.covariance_time = time.monotonic()

    def command(self, name, msg):
        self.state.update_telemetry(name, dict(speed_mps=msg.drive.speed,
                                              steering_rad=msg.drive.steering_angle))

    def core(self, msg):
        s = msg.state
        self.state.update_telemetry('vehicle', dict(
            speed_mps=(s.speed-self.p['speed_to_erpm_offset'])/self.p['speed_to_erpm_gain'],
            erpm=s.speed, motor_current_a=s.current_motor, battery_current_a=s.current_input,
            voltage_v=s.voltage_input, fault_code=s.fault_code))

    def initialize(self, x, y, yaw):
        # One subscription is our own RViz/initial-pose observer.
        if self.initial_pub.get_subscription_count()<2:
            raise RuntimeError('AMCL has not subscribed to initial poses')
        msg = PoseWithCovarianceStamped()
        msg.header.frame_id = self.p['map_frame']
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.pose.pose.position.x, msg.pose.pose.position.y = x, y
        msg.pose.pose.orientation.z = math.sin(yaw/2.)
        msg.pose.pose.orientation.w = math.cos(yaw/2.)
        msg.pose.covariance[0] = msg.pose.covariance[7] = .3**2
        msg.pose.covariance[35] = math.radians(15)**2
        self.initial_observed(msg)
        self.initial_pub.publish(msg)
        self.get_logger().info('User initialized map pose x=%.2f y=%.2f yaw=%.1fdeg' % (x,y,math.degrees(yaw)))

    def initial_observed(self, msg):
        if msg.header.frame_id.strip('/')!=self.p['map_frame'].strip('/'):
            return
        stamp = Time.from_msg(msg.header.stamp).nanoseconds
        p,q = msg.pose.pose.position,msg.pose.pose.orientation
        key = (stamp,p.x,p.y,q.x,q.y,q.z,q.w)
        if key==self.last_initial_key:
            return
        self.last_initial_key = key
        self.last_initial_stamp_ns = stamp
        self.state.localization_reset()
        self.last_covariance = None
        self.covariance_time = None
        self.last_processed_stamp = None

    def replay_control(self, data):
        if data.get('action') not in ('pause','play','rate'):
            raise ValueError('Supported bag controls: pause, play, rate')
        if data['action']=='rate' and float(data.get('value',0)) not in (.5,1.,2.,4.):
            raise ValueError('Supported playback rates:0.5,1,2,4')
        msg = String()
        msg.data = json.dumps(data, allow_nan=False)
        self.replay_pub.publish(msg)

    def replay_status(self, msg):
        try:
            data = json.loads(msg.data)
            if not all(key in data for key in ('paused','rate','elapsed_s','duration_s')):
                return
            with self.state.lock:
                self.state.playback = data
        except ValueError:
            pass

    @staticmethod
    def xy_yaw(transform):
        p, q = transform.transform.translation, transform.transform.rotation
        return [p.x, p.y, yaw_from_quaternion(q.x,q.y,q.z,q.w)]

    def process_scan(self):
        if self.p['data_source']=='rosbag' and self.state.playback and self.state.playback.get('paused'):
            return
        with self.scan_lock:
            pending = self.pending_scan
        if pending is None:
            self.state.unavailable('라이다 데이터 대기 중입니다. 차량 센서 실행 상태를 확인하세요.')
            return
        msg, received = pending
        key = (msg.header.stamp.sec, msg.header.stamp.nanosec)
        if time.monotonic()-received>.75:
            self.state.unavailable('라이다 수신이 멈췄어요. 마지막 위치만 표시합니다.')
            return
        stamp = Time.from_msg(msg.header.stamp)
        age = (self.get_clock().now().nanoseconds-stamp.nanoseconds)/1e9
        if age>1. or age<-.1:
            self.state.unavailable('라이다와 ROS 시계가 맞지 않습니다. 재생 모드·시계를 확인하세요.')
            return
        if key!=self.last_relay_stamp:
            self.scan_pub.publish(msg)
            self.last_relay_stamp = key
        if self.last_covariance is None:
            self.state.unavailable('시작 위치와 방향을 지도에 지정하세요. AMCL 위치 추정 대기 중입니다.')
            return
        try:
            # Choose a buffered scan for which the odometry chain already exists.
            # Always using the newest scan would starve the viewer when TF lags it.
            latest = self.buffer.lookup_transform(self.p['map_frame'], self.p['base_frame'], Time(),
                                                  timeout=Duration(seconds=0.))
            latest_ns = Time.from_msg(latest.header.stamp).nanoseconds
            with self.scan_lock:
                eligible = [(scan, receipt) for scan,receipt in self.scan_queue
                            if Time.from_msg(scan.header.stamp).nanoseconds<=latest_ns]
            if not eligible:
                self.state.unavailable('위치 변환이 라이다보다 늦게 도착하고 있습니다. 잠시 기다리세요.')
                return
            msg, received = eligible[-1]
            key = (msg.header.stamp.sec, msg.header.stamp.nanosec)
            if key==self.last_processed_stamp:
                return
            if time.monotonic()-received>.75:
                self.state.unavailable('위치 변환이 오래되었습니다. odom과 AMCL 상태를 확인하세요.')
                return
            stamp = Time.from_msg(msg.header.stamp)
            laser_tf = self.buffer.lookup_transform(self.p['map_frame'], msg.header.frame_id, stamp,
                                                    timeout=Duration(seconds=0.))
            base_tf = self.buffer.lookup_transform(self.p['map_frame'], self.p['base_frame'], stamp,
                                                   timeout=Duration(seconds=0.))
            laser_pose, base_pose = self.xy_yaw(laser_tf), self.xy_yaw(base_tf)
            points = scan_points(msg.ranges, msg.angle_min, msg.angle_increment,
                                 msg.range_min, msg.range_max)
            world = transform_points(points, laser_pose)
            covariance = self.last_covariance
            # A moving vehicle must receive continuing AMCL measurement updates.
            vehicle = self.state.snapshot()['telemetry'].get('vehicle', {})
            moving = abs(vehicle.get('values', {}).get('speed_mps',0.))>.1
            if moving and time.monotonic()-self.covariance_time>3.:
                covariance = None
            self.state.frame(base_pose, world, covariance, stamp.nanoseconds/1e9,
                             now=received, source_frame=msg.header.frame_id)
            self.last_processed_stamp = key
            pose = PoseStamped()
            pose.header.frame_id = self.p['map_frame']
            pose.header.stamp = msg.header.stamp
            pose.pose.position.x, pose.pose.position.y = base_pose[:2]
            pose.pose.orientation.z = math.sin(base_pose[2]/2.)
            pose.pose.orientation.w = math.cos(base_pose[2]/2.)
            self.pose_pub.publish(pose)
        except TransformException:
            self.state.unavailable('좌표 변환 대기: map → odom → base_link → laser 연결을 확인하세요.')
        except ValueError as exc:
            self.state.unavailable('센서·위치 값이 올바르지 않습니다: '+str(exc))

    def publish_diagnostics(self):
        snapshot = self.state.snapshot()
        status = String()
        status.data = snapshot['status']+': '+snapshot['reason']
        self.status_pub.publish(status)
        path = PathMessage()
        path.header.frame_id = self.p['map_frame']
        path.header.stamp = self.get_clock().now().to_msg()
        points = snapshot['path']
        if points:
            segment = points[-1][3]
            for x,y,yaw,seg in points[-1200:]:
                if seg!=segment:
                    continue
                p = PoseStamped()
                p.header = path.header
                p.pose.position.x, p.pose.position.y = x,y
                p.pose.orientation.z, p.pose.orientation.w = math.sin(yaw/2), math.cos(yaw/2)
                path.poses.append(p)
        self.path_pub.publish(path)
        if snapshot['pose']:
            marker = Marker()
            marker.header = path.header
            marker.ns, marker.id = 'estimated_vehicle', 0
            marker.type, marker.action = Marker.ARROW, Marker.ADD
            x,y,yaw = snapshot['pose']
            marker.pose.position.x, marker.pose.position.y, marker.pose.position.z = x,y,.1
            marker.pose.orientation.z, marker.pose.orientation.w = math.sin(yaw/2), math.cos(yaw/2)
            marker.scale.x, marker.scale.y, marker.scale.z = .65,.20,.20
            color = ((.14,.35,.83) if snapshot['status']=='tracking' else
                     (.50,.56,.64) if snapshot['status']=='stale' else (.75,.55,.17))
            marker.color.r, marker.color.g, marker.color.b = color
            marker.color.a = .95
            marker.lifetime.sec = 2
            self.marker_pub.publish(marker)

    def destroy_node(self):
        self.server.close()
        return super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = TrackMonitor()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
