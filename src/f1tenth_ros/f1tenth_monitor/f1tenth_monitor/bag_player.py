"""Replay sensor/TF messages for localization; actuator topics are never replayed."""
import json
import math
import time

import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.qos import QoSProfile, DurabilityPolicy, ReliabilityPolicy
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message
from rosgraph_msgs.msg import Clock as ClockMessage
from std_msgs.msg import String

from .bag import BagSource, REPLAY_TOPICS, keep_transform


class BagPlayer(Node):
    def __init__(self):
        super().__init__('monitor_bag_player')
        bag = self.declare_parameter('bag_path', '').value
        self.rate = float(self.declare_parameter('rate', 1.).value)
        if not math.isfinite(self.rate) or not 0<self.rate<=4:
            raise ValueError('Replay rate must be between0 and4')
        self.source = BagSource(bag)
        self.classes = {name:get_message(typename) for name,typename in self.source.types.items()}
        self.publishers_by_topic = {}
        for name, cls in self.classes.items():
            qos = QoSProfile(depth=100, reliability=ReliabilityPolicy.RELIABLE)
            if name=='/tf_static':
                qos.durability = DurabilityPolicy.TRANSIENT_LOCAL
            self.publishers_by_topic[name] = self.create_publisher(cls, REPLAY_TOPICS[name], qos)
        self.clock_pub = self.create_publisher(ClockMessage, '/clock', 10)
        self.status_pub = self.create_publisher(String, '/track_monitor/replay_status', 1)
        self.create_subscription(String, '/track_monitor/replay_control', self.control, 10)
        self.iterator = self.source.messages()
        self.next_message = next(self.iterator, None)
        self.position = self.source.start
        self.last_wall = time.monotonic()
        self.paused = False
        self.last_status = 0.
        self.timer = self.create_timer(.02, self.tick, clock=Clock(clock_type=ClockType.STEADY_TIME))
        self.get_logger().info('Read-only bag replay. /drive is renamed to /track_monitor/recorded_drive. Use an isolated ROS_DOMAIN_ID; no live hardware/policy launch is needed.')

    def control(self, msg):
        try:
            data = json.loads(msg.data)
            if data['action'] in ('pause', 'play'):
                self.paused = data['action']=='pause'
            elif data['action']=='rate' and float(data['value']) in (.5,1.,2.,4.):
                self.rate = float(data['value'])
        except (ValueError, KeyError, TypeError):
            pass

    def tick(self):
        now = time.monotonic()
        if not self.paused and self.next_message is not None:
            self.position += int((now-self.last_wall)*self.rate*1e9)
            self.position = min(self.position, self.source.end)
        self.last_wall = now
        clock = ClockMessage()
        clock.clock.sec, clock.clock.nanosec = divmod(int(self.position), 10**9)
        self.clock_pub.publish(clock)
        count = 0
        while self.next_message and self.next_message[0]<=self.position and count<400:
            stamp, name, payload = self.next_message
            msg = deserialize_message(payload, self.classes[name])
            if name in ('/tf', '/tf_static'):
                msg.transforms = [t for t in msg.transforms if keep_transform(t.header.frame_id, t.child_frame_id)]
                if msg.transforms:
                    self.publishers_by_topic[name].publish(msg)
            else:
                self.publishers_by_topic[name].publish(msg)
            self.next_message = next(self.iterator, None)
            count += 1
        if self.next_message is None:
            self.paused = True
        if now-self.last_status>.2:
            self.last_status = now
            status = String()
            status.data = json.dumps(dict(paused=self.paused, rate=self.rate,
                elapsed_s=(self.position-self.source.start)/1e9,
                duration_s=(self.source.end-self.source.start)/1e9,
                ended=self.next_message is None))
            self.status_pub.publish(status)


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = BagPlayer()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
