"""Independent 50Hz command gate; map matching runs in a different process."""
import json
import math
import time
from pathlib import Path
from rclpy.node import Node
from rcl_interfaces.srv import GetParameters
from ackermann_msgs.msg import AckermannDriveStamped
from std_msgs.msg import Bool, String
from vesc_msgs.msg import VescStateStamped
from .common import prepare, main_node


class TrialGuard(Node):
    def __init__(self):
        super().__init__('external_trial_guard')
        self.profile, self.p, self.cap = prepare(self)
        from control_gate import CommandGate
        self.live = self.get_parameter('live').value
        self.gate = CommandGate(self.p, self.cap, self.profile.start_pose())
        if self.live:
            from preflight import validate_receipt
            validate_receipt(self.profile.ROOT/'reports/local'/('preflight_limit%g.json' % self.cap), self.cap)
        self.drive = self.create_publisher(AckermannDriveStamped, '/drive', 1) if self.live else None
        self.armed_pub = self.create_publisher(Bool, '/external_trial/armed', 1)
        self.status = self.create_publisher(String, '/external_trial/status', 1)
        self.create_subscription(String, '/external_trial/candidate', self.on_candidate, 1)
        self.create_subscription(String, '/external_trial/keyboard', self.on_key, 1)
        self.create_subscription(VescStateStamped, '/sensors/core', self.on_core, 1)
        vehicle = self.p['vehicle']
        self.queries = {
            '/ackermann_to_vesc_node': {k: vehicle[k] for k in [
                'speed_to_erpm_gain', 'speed_to_erpm_offset',
                'steering_angle_to_servo_gain', 'steering_angle_to_servo_offset']},
            '/vesc_to_odom_node': {k: vehicle[k] for k in ['speed_to_erpm_gain', 'speed_to_erpm_offset']},
            '/vesc_driver_node': {'port': vehicle['port']},
        }
        # Node.clients is a read-only ROS property; keep our lookup separate.
        self._vehicle_parameter_clients = {
            n: self.create_client(GetParameters, n+'/get_parameters') for n in self.queries
        }
        self.pending = {}
        self.verified = {n: False for n in self.queries}
        self.runtime_hash = self.profile.runtime_digest()
        self.last_status = 0.
        self.last_reason = None
        self.create_timer(.02, self.tick)
        self.create_timer(1., self.query_vehicle)
        self.get_logger().info('Trial guard: %s; L=start S=stop; keyboard heartbeat required; model cap %.1f -> ROS cap %.3f' %
                               ('LIVE' if self.live else 'DRY RUN (no /drive publisher)', self.cap, self.cap*self.gate.ratio))

    def on_core(self, m):
        stamp = m.header.stamp.sec+m.header.stamp.nanosec*1e-9
        source_age_ms = 1000*(self.get_clock().now().nanoseconds/1e9-stamp)
        self.gate.on_core(time.monotonic(), m.state.speed, m.state.fault_code,
                          self.p['vehicle']['erpm_per_mps'], source_age_ms=source_age_ms)

    def on_candidate(self, m):
        try:
            packet = json.loads(m.data)
        except (TypeError, ValueError):
            packet = {}
        self.gate.on_candidate(packet, time.monotonic(), self.get_clock().now().nanoseconds/1e9)

    def on_key(self, m):
        try:
            p = json.loads(m.data)
            ros_now = self.get_clock().now().nanoseconds/1e9
            if (type(p['enabled']) is not bool or not isinstance(p['token'], str) or
                    not 0 <= ros_now-p['stamp'] <= .5):
                raise ValueError('Invalid keyboard packet')
            self.gate.on_key(p['token'], p['enabled'], time.monotonic())
        except (KeyError, TypeError, ValueError):
            self.gate.stop('invalid_keyboard_packet')
        self.tick()  # S does not wait for the next LiDAR callback.

    def query_vehicle(self):
        for name, client in self._vehicle_parameter_clients.items():
            if name in self.pending:
                future, started = self.pending[name]
                if not future.done():
                    if time.monotonic()-started > 2.:
                        future.cancel(); del self.pending[name]; self.verified[name] = False
                    continue
                try:
                    values = future.result().values
                    expected = list(self.queries[name].values())
                    ok = len(values) == len(expected)
                    for value, want in zip(values, expected):
                        ok = ok and ((value.type == 4 and value.string_value == want) if isinstance(want, str)
                                     else (value.type == 3 and abs(value.double_value-want) < 1e-9))
                    self.verified[name] = bool(ok)
                except Exception:
                    self.verified[name] = False
                del self.pending[name]
            if client.service_is_ready():
                request = GetParameters.Request()
                request.names = list(self.queries[name])
                self.pending[name] = (client.call_async(request), time.monotonic())
            else:
                self.verified[name] = False
        self.gate.vehicle_verified = all(self.verified.values())

    def tick(self):
        now = time.monotonic()
        steering, command = self.gate.tick(now)
        self.armed_pub.publish(Bool(data=self.gate.armed))
        if self.drive is not None:
            out = AckermannDriveStamped()
            out.header.stamp = self.get_clock().now().to_msg()
            out.drive.steering_angle, out.drive.speed = steering, command
            self.drive.publish(out)
        if now-self.last_status >= .2:
            ready, reason = self.gate.ready(now)
            candidate = self.gate.candidate or {}
            status = dict(profile=self.p['name'], live=self.live, armed=self.gate.armed,
                          ready=ready, readiness_reason=reason,
                          reason='shadow_predictions' if self.gate.armed and not self.live else self.gate.reason,
                          speed_cap_mps=self.cap, command_cap_mps=self.cap*self.gate.ratio,
                          steering_rad=steering, command_speed_mps=command,
                          policy_target_speed_mps=candidate.get('target_speed_mps'),
                          quality=candidate.get('quality'), x=candidate.get('x'), y=candidate.get('y'),
                          yaw=candidate.get('yaw'), s=candidate.get('s'), residual_on=candidate.get('residual_on'),
                          compute_p95_ms=self.gate.timing_p95(), runtime_digest=self.runtime_hash,
                          localization_mode=candidate.get('mode'),
                          localization_ms=candidate.get('localization_ms'),
                          localization_twin_active=candidate.get('localization_twin_active'),
                          localization_challenger_active=candidate.get('localization_challenger_active'),
                          vesc_receive_age_ms=(1000*(now-self.gate.core_time)
                                               if math.isfinite(self.gate.core_time) else None),
                          vesc_source_age_at_receive_ms=self.gate.core_source_age_at_receive_ms,
                          vesc_max_receive_gap_ms=(max(self.gate.core_receive_gaps_ms)
                                                   if self.gate.core_receive_gaps_ms else None),
                          localization_backend=self.p.get('execution', {}).get('localization_backend', 'numpy'),
                          verified_vehicle_nodes=self.verified, vehicle=self.p['vehicle'],
                          policy_sha256=self.p['model']['policy_sha256'], project_root=str(self.profile.ROOT),
                          stamp=self.get_clock().now().nanoseconds/1e9)
            self.status.publish(String(data=json.dumps(status, allow_nan=False)))
            text = ('driving' if self.live else 'shadow_predictions') if self.gate.armed else (
                self.gate.reason if self.gate.reason != 'waiting_for_inputs' else reason)
            if text != self.last_reason:
                self.get_logger().info(text+'; readiness='+reason)
                self.last_reason = text
            self.last_status = now

    def stop_output(self):
        self.gate.stop('shutdown')
        for _ in range(3):
            self.armed_pub.publish(Bool(data=False))
            if self.drive is not None:
                self.drive.publish(AckermannDriveStamped())
            time.sleep(.02)


def main(args=None):
    main_node(TrialGuard, args)
