#!/usr/bin/env python3
"""LiDAR policy runner. Default mode publishes predictions only, never drive."""
import pickle
import json
import sys
import time
from pathlib import Path

import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
import torch
import yaml
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String
from ackermann_msgs.msg import AckermannDriveStamped

from f1tenth_stack.policy_input import (
    OBS_DIM, scan_to_observation, normalize_observation, decode_action,
)
from f1tenth_stack.speed_limiter import SpeedLimiter
from f1tenth_stack.standalone_policy import StandalonePolicy
from f1tenth_stack.left_turn_assist import LeftTurnAssist
from f1tenth_stack.response_compensation import ResponseCompensator
from f1tenth_stack.straight_steering_smoother import StraightSteeringSmoother


def experiment_run(sim_path, name, index):
    parent, number = sim_path / 'results' / name, str(index)
    candidates = ([parent / number] if (parent / number).is_dir() else [])
    candidates += sorted(p for p in parent.glob(number + '_*') if p.is_dir())
    if len(candidates) != 1:
        raise ValueError('Expected one model directory for experiment %s; found %s' % (number, candidates))
    return candidates[0]


class AgentNode(Node):
    def __init__(self):
        super().__init__('agent_node')
        defaults = {
            'project_root': str(Path.home() / 'Autonomous-Driving-2026-team2'),
            'name': 'imitation', 'algo_idx': 2, 'scan_topic': '/scan',
            'drive_topic': '/drive', 'prediction_topic': '/agent/prediction',
            'command_preview_topic': '/agent/command_preview',
            'nominal_command_topic': '/agent/nominal_command',
            'response_compensation_file': '',
            'response_compensation_mode': 'shadow',
            'response_compensation_experimental_max_speed': 0.0,
            'compensated_candidate_topic': '/agent/compensated_candidate',
            'dry_run': True, 'device': 'auto', 'policy_backend': 'torchscript', 'laser_yaw_offset': 0.0,
            'speed_limit': 1.0, 'scan_timeout': 0.2,
            'max_acceleration': 2.0, 'max_deceleration': 3.0,
            'enable_speed_limiter': True,
            'keyboard_control': True, 'keyboard_timeout': 0.5,
            'control_topic': '/agent/control',
            'left_turn_assist': False, 'left_assist_steer': .45,
            'left_assist_speed': .8, 'left_assist_front_distance': 2.6,
            'left_assist_left_distance': 3.,
            'left_assist_front_min_distance': 1.5,
            'left_assist_model_steer_max': .35,
            'policy_file': '',
            'steering_smoothing_mode': 'off',
            'steering_smoothing_tau': .020,
            'steering_smoothing_max_correction': .010,
            'steering_smoothing_gate_file': '',
        }
        for key, value in defaults.items():
            self.declare_parameter(key, value)
        self.params = {key: self.get_parameter(key).value for key in defaults}
        self.dry_run = self.params['dry_run']
        smoothing_mode = self.params['steering_smoothing_mode']
        if smoothing_mode not in ('off', 'shadow', 'active'):
            raise ValueError('steering_smoothing_mode must be off, shadow or active')
        if smoothing_mode != 'off' and (self.params['left_turn_assist'] or
                                        self.params['response_compensation_file']):
            raise ValueError('Steering smoothing trial requires assist/response compensation off')
        smoothing_gate = self.params['steering_smoothing_gate_file']
        if smoothing_gate and not Path(smoothing_gate).is_absolute():
            smoothing_gate = str(Path(self.params['project_root']).expanduser()/smoothing_gate)
        self.steering_smoother = (StraightSteeringSmoother(
            self.params['steering_smoothing_tau'], self.params['steering_smoothing_max_correction'],
            smoothing_gate)
            if smoothing_mode != 'off' else None)
        if self.params['policy_backend'] not in ('torchscript', 'split'):
            raise ValueError('policy_backend must be torchscript or split')
        if self.params['response_compensation_mode'] not in ('shadow', 'active'):
            raise ValueError('response_compensation_mode must be shadow or active')
        if not all(np.isfinite(self.params[k]) and self.params[k] > 0
                   for k in ('speed_limit', 'scan_timeout', 'keyboard_timeout')):
            raise ValueError('speed_limit and timeouts must be finite and positive')
        self.keyboard_enabled = False
        self.last_keyboard = None
        topics = [self.params[k] for k in (
            'drive_topic', 'prediction_topic', 'command_preview_topic',
            'nominal_command_topic', 'compensated_candidate_topic')]
        if len({t.strip('/') for t in topics}) != 5:
            raise ValueError('Drive and diagnostic topics must be distinct')
        self.speed_limiter = SpeedLimiter(
            self.params['max_acceleration'], self.params['max_deceleration'],
            max_dt=min(0.1, self.params['scan_timeout']))
        self.response_compensator = None
        if self.params['response_compensation_file']:
            profile_path = Path(self.params['response_compensation_file']).expanduser()
            if not profile_path.is_absolute():
                profile_path = Path(self.params['project_root']).expanduser() / profile_path
            self.response_compensator = ResponseCompensator.from_file(
                profile_path, self.params['speed_limit'],
                self.params['max_acceleration'], self.params['max_deceleration'],
                experimental_max_speed=self.params['response_compensation_experimental_max_speed'])
        self.left_assist = (LeftTurnAssist(
            self.params['left_assist_steer'], self.params['left_assist_speed'],
            self.params['left_assist_front_distance'], self.params['left_assist_left_distance'],
            self.params['left_assist_front_min_distance'], self.params['left_assist_model_steer_max'])
            if self.params['left_turn_assist'] else None)
        self.last_assist_state = None
        sim_path = Path(self.params['project_root']).expanduser().resolve() / 'src/f1tenth'
        if not self.params['policy_file'] and not sim_path.is_dir():
            raise ValueError('Set project_root to the repository containing src/f1tenth')
        sys.path.insert(0, str(sim_path))
        run = None
        if not self.params['policy_file']:
            run = experiment_run(sim_path, self.params['name'], self.params['algo_idx'])
            standalone = run / 'sim2real/driving_policy.ts'
            if standalone.is_file():
                self.params['policy_file'] = str(standalone)
        device = self.params['device']
        if device == 'auto':
            device = 'cuda:0' if torch.cuda.is_available() else 'cpu'
        self.device = torch.device(device)
        # Match the preflight runtime and avoid a CPU thread pool competing
        # with ROS callbacks for this batch-one policy process on Jetson.
        torch.set_num_threads(1)
        self.policy_runtime = None
        if self.params['policy_file']:
            self.get_logger().info('Preparing policy and checking startup inference timing; '
                                   'wait for Policy ready before pressing l.')
            if self.params['policy_backend'] == 'torchscript':
                self.policy_runtime = StandalonePolicy(self.params['policy_file'], self.device,
                                                       self.params['scan_timeout'])
            else:
                self.policy_runtime = StandalonePolicy(self.params['policy_file'], self.device,
                                                       self.params['scan_timeout'], self.params['policy_backend'])
            startup = getattr(self.policy_runtime, 'startup_stats', None)
            if startup is not None:
                self.get_logger().info('Policy ready: %d warmup calls, last maximum %.1fms '
                                       '(limit %.1fms).' % (
                                           startup['calls'], startup['last_window_max_ms'],
                                           startup['accepted_max_ms']))
            self.task = self.policy_runtime.metadata
            self.obs_dim = self.task['obs_dim']
            if self.task.get('model_number') is not None:
                self.get_logger().info('Driving model=%s; identity=%s; policy=%s' % (
                    self.task['model_number'], self.task.get('model_name', 'legacy'),
                    self.params['policy_file']))
            if self.task.get('format') == 'f1tenth-recurrent-lidar-v2' and self.response_compensator is not None:
                raise ValueError('Recurrent actuator policy already learns final commands; remove response_compensation_file')
        else:
            if self.params['policy_backend'] != 'torchscript':
                raise ValueError('Split backend requires a known standalone Model26 policy_file')
            with (run / 'backup/f1tenth.yaml').open() as stream:
                self.task = yaml.safe_load(stream)
            self.obs_dim = self.task['obs_dim']
            if self.task['obs_dim'] != OBS_DIM or self.task['action_dim'] != 2:
                raise ValueError('Legacy runner requires 1080 inputs; use policy_file for standalone models')
            with (run / 'sim2real/agent_obs_scale.pkl').open('rb') as stream:
                self.mean, self.var, count = pickle.load(stream)
            normalize_observation(np.zeros(OBS_DIM), self.mean, self.var)
            if not np.isfinite(count) or count <= 0:
                raise ValueError('Normalization statistics have no valid samples')
            self.actor = torch.load(str(run / 'sim2real/actor.pt'), map_location='cpu')
            self.actor.to(self.device).eval()
            with torch.no_grad():
                self.actor(torch.zeros((1, OBS_DIM), device=self.device)).loc
        # No publisher to the vehicle command topic exists in dry-run mode.
        if self.steering_smoother is not None and (self.policy_runtime is None or
                                                  self.policy_runtime.recurrent):
            raise ValueError('Steering smoothing requires a stateless standalone policy')
        self.smoothing_status_pub = (self.create_publisher(String, '/agent/steering_filter_status', 1)
                                     if self.steering_smoother is not None else None)
        self.pred_pub = self.create_publisher(
            AckermannDriveStamped, self.params['prediction_topic'], 1)
        self.preview_pub = self.create_publisher(
            AckermannDriveStamped, self.params['command_preview_topic'], 1)
        self.nominal_pub = self.create_publisher(
            AckermannDriveStamped, self.params['nominal_command_topic'], 1)
        self.candidate_pub = self.create_publisher(
            AckermannDriveStamped, self.params['compensated_candidate_topic'], 1)
        self.assist_status_pub = self.create_publisher(String, '/agent/assist_status', 1)
        self.acceleration_status_pub = (
            self.create_publisher(String, '/agent/acceleration_status', 1)
            if self.task.get('acceleration_telemetry_indices') else None)
        self.corner_status_pub = (
            self.create_publisher(String, '/agent/corner_status', 1)
            if self.task.get('experiment') == 'model26_single_jturn_predictive_clearance' else None)
        self.drive_pub = None
        if not self.dry_run:
            self.drive_pub = self.create_publisher(
                AckermannDriveStamped, self.params['drive_topic'], 1)
        self.last_valid_scan = None
        self.last_log = 0.0
        self.last_error_log = 0.0
        self.scan_count = 0
        self.create_subscription(
            LaserScan, self.params['scan_topic'], self.scan_callback, qos_profile_sensor_data)
        self.create_timer(0.05, self.watchdog)
        self.create_subscription(
            String, self.params['control_topic'], self.control_callback, 1)
        self.get_logger().info(
            'Model loaded on %s; dry_run=%s; waiting for %s. Predictions: %s; '
            'speed_limit=%.2f m/s, acceleration=%.2f, deceleration=%.2f m/s^2, '
            'enable_speed_limiter=%s backend=%s' % (
                self.device, self.dry_run, self.params['scan_topic'],
                self.params['prediction_topic'], self.params['speed_limit'],
                self.params['max_acceleration'], self.params['max_deceleration'],
                self.params['enable_speed_limiter'], self.params['policy_backend']))
        if self.response_compensator is not None:
            self.get_logger().info('Response compensation profile: %s; mode=%s' %
                                   (self.params['response_compensation_file'],
                                    self.params['response_compensation_mode']))
            if self.response_compensator.extrapolating:
                self.get_logger().info(
                    'EXPERIMENTAL response extrapolation: data range <=%.2f m/s; '
                    'requested cap=%.2f m/s; explicit experimental maximum=%.2f m/s. '
                    'Coefficients are unchanged; high-speed performance is unverified.' % (
                        self.response_compensator.validated_max,
                        self.params['speed_limit'],
                        self.response_compensator.experimental_max_speed))
            if (self.params['response_compensation_mode'] == 'active' and
                    self.response_compensator.closed_loop_gate_passed is False):
                self.get_logger().error(
                    'Experimental active profile failed surrogate closed-loop tests. '
                    'Use shadow mode for comparison; collision avoidance is not established.')
        if self.left_assist is not None:
            self.get_logger().info(
                'Left-turn assist enabled: steer=%.3f rad, speed cap=%.2f m/s' % (
                    self.left_assist.steer, self.left_assist.speed))
        if self.params['keyboard_control']:
            self.get_logger().info(
                'Waiting for keyboard: run ros2 run f1tenth_stack agent_keyboard; '
                'l=start, s=stop. Keyboard heartbeat loss also stops autonomous drive.')
        if self.steering_smoother is not None:
            self.get_logger().info('K9 steering smoothing: mode=%s tau=%.3fs max correction=%.3frad; '
                                   'speed command unchanged; experimental physical behaviour' % (
                smoothing_mode, self.steering_smoother.tau, self.steering_smoother.max_correction))

    def control_callback(self, msg):
        if not self.params['keyboard_control']:
            return
        now = time.monotonic()
        # Expire before accepting a heartbeat, so reconnection cannot rearm drive.
        self.keyboard_ready(now)
        if msg.data == 'start':
            self.last_keyboard = now
            if not self.keyboard_enabled:
                self.stop()
                self.keyboard_enabled = True
                self.get_logger().info('Autonomous drive enabled by l')
        elif msg.data == 'stop':
            was_enabled = self.keyboard_enabled
            self.keyboard_enabled = False
            self.last_keyboard = now
            self.stop()
            if was_enabled:
                self.get_logger().info('Autonomous drive stopped by s')
        elif msg.data == 'heartbeat':
            self.last_keyboard = now

    def keyboard_ready(self, now):
        if not self.params['keyboard_control']:
            return True
        if (self.keyboard_enabled and
                (self.last_keyboard is None or
                 now - self.last_keyboard > self.params['keyboard_timeout'])):
            self.keyboard_enabled = False
            self.stop()
            self.get_logger().info('Keyboard heartbeat lost; stopped. Press l to restart.')
        return self.keyboard_enabled

    def report_assist_state(self):
        if self.left_assist is not None and self.left_assist.state != self.last_assist_state:
            status = String()
            status.data = self.left_assist.state
            self.assist_status_pub.publish(status)
            self.get_logger().info('Left-turn assist: %s' % status.data)
            self.last_assist_state = status.data

    def stop(self):
        # Stops bypass ordinary deceleration limiting, including in dry-run.
        had_smoothing_state = False
        if self.steering_smoother is not None:
            had_smoothing_state = self.steering_smoother.previous_time is not None
            self.steering_smoother.reset()
        self.speed_limiter.reset()
        if self.response_compensator is not None:
            self.response_compensator.reset()
        if self.left_assist is not None:
            self.left_assist.reset()
            self.report_assist_state()
        if self.policy_runtime is not None:
            self.policy_runtime.reset()
        self.last_valid_scan = None
        msg = AckermannDriveStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        self.preview_pub.publish(msg)
        self.nominal_pub.publish(msg)
        self.candidate_pub.publish(msg)
        if self.drive_pub is not None:
            self.drive_pub.publish(msg)
        if had_smoothing_state:
            report = String()
            report.data = json.dumps(dict(active=False, applied=False, reason='stop',
                mode=self.params['steering_smoothing_mode'], raw_steer_rad=0.,
                candidate_steer_rad=0., issued_steer_rad=0., correction_rad=0., scan_stamp_ns=0))
            self.smoothing_status_pub.publish(report)

    def watchdog(self):
        if not self.keyboard_ready(time.monotonic()):
            self.stop()
            return
        if (self.last_valid_scan is None or
                time.monotonic() - self.last_valid_scan > self.params['scan_timeout']):
            self.stop()

    def scan_callback(self, scan):
        if not self.keyboard_ready(time.monotonic()):
            self.stop()
            return
        try:
            if scan.header.stamp.sec or scan.header.stamp.nanosec:
                age = (self.get_clock().now().nanoseconds -
                       (scan.header.stamp.sec * 10**9 + scan.header.stamp.nanosec)) / 1e9
                if age > self.params['scan_timeout'] or age < -0.05:
                    raise ValueError('Stale scan or inconsistent ROS clock')
            obs = self.getObs(scan)
            started = time.monotonic()
            if (self.last_valid_scan is not None and
                    started-self.last_valid_scan > self.params['scan_timeout']):
                self.stop()
            if self.policy_runtime is not None:
                steer, speed = self.policy_runtime.predict(obs, started)
            else:
                norm = normalize_observation(obs, self.mean, self.var)
                with torch.no_grad():
                    x = torch.as_tensor(norm, device=self.device).unsqueeze(0)
                    action = self.actor(x).loc.cpu().numpy().reshape(-1)
                steer, speed = decode_action(
                    action, self.task['max_steer'], self.task['min_speed'], self.task['max_speed'])
            if time.monotonic() - started > self.params['scan_timeout']:
                raise ValueError('Policy inference exceeded scan_timeout')
            now = time.monotonic()
            target_speed = min(speed, self.params['speed_limit'])
            command_steer = steer
            if self.left_assist is not None:
                command_steer, target_speed = self.left_assist.update(
                    obs, steer, target_speed, now)
                self.report_assist_state()
            if self.left_assist is not None and self.left_assist.blocked:
                self.speed_limiter.reset()
                if self.response_compensator is not None:
                    self.response_compensator.reset()
                command_speed = 0.
            else:
                command_speed = (self.speed_limiter.update(target_speed, now)
                                 if self.params['enable_speed_limiter'] else target_speed)
            nominal = AckermannDriveStamped()
            nominal.header = scan.header
            nominal.drive.steering_angle = command_steer
            nominal.drive.speed = command_speed
            self.nominal_pub.publish(nominal)
            candidate_steer, candidate_speed = command_steer, command_speed
            if (self.response_compensator is not None and
                    not (self.left_assist is not None and self.left_assist.blocked)):
                candidate_steer, candidate_speed = self.response_compensator.update(
                    command_steer, command_speed, now)
            candidate = AckermannDriveStamped()
            candidate.header = scan.header
            candidate.drive.steering_angle = candidate_steer
            candidate.drive.speed = candidate_speed
            self.candidate_pub.publish(candidate)
            if self.params['response_compensation_mode'] == 'active':
                command_steer, command_speed = candidate_steer, candidate_speed
            if self.steering_smoother is not None:
                filtered_steer, status = self.steering_smoother.update(
                    obs, command_steer, command_speed, now)
                if time.monotonic()-started > self.params['scan_timeout']:
                    raise ValueError('Policy plus steering filter exceeded scan_timeout')
                status.update(mode=self.params['steering_smoothing_mode'],
                              applied=self.params['steering_smoothing_mode'] == 'active' and status['active'],
                              scan_stamp_ns=scan.header.stamp.sec*10**9+scan.header.stamp.nanosec)
                if self.params['steering_smoothing_mode'] == 'active':
                    command_steer = filtered_steer
                status['issued_steer_rad'] = command_steer
                report = String()
                report.data = json.dumps(status, allow_nan=False)
                self.smoothing_status_pub.publish(report)
            if self.policy_runtime is not None and getattr(self.policy_runtime, 'recurrent', False):
                self.policy_runtime.record_command(command_steer, command_speed)
            self.last_valid_scan = now
            self.scan_count += 1
            acceleration_suffix = ''
            if self.acceleration_status_pub is not None:
                status = self.policy_runtime.acceleration_status()
                status['scan_stamp_ns'] = scan.header.stamp.sec*10**9+scan.header.stamp.nanosec
                status['speed_cap_mps'] = self.params['speed_limit']
                report = String()
                report.data = json.dumps(status, allow_nan=False)
                self.acceleration_status_pub.publish(report)
                acceleration_suffix = ' segment=%d acceleration_limit=%.1f m/s^2' % (
                    status['section_id'], status['acceleration_limit'])
            if self.corner_status_pub is not None:
                status = self.policy_runtime.corner_status()
                status['scan_stamp_ns'] = scan.header.stamp.sec*10**9+scan.header.stamp.nanosec
                status['speed_cap_mps'] = self.params['speed_limit']
                report = String()
                report.data = json.dumps(status, allow_nan=False)
                self.corner_status_pub.publish(report)
                acceleration_suffix += ' jturn=%d correction=%+.3f rad' % (
                    status['correction_active'] > .5, status['steering_correction_rad'])
            msg = AckermannDriveStamped()
            msg.header = scan.header
            msg.drive.steering_angle = steer
            msg.drive.speed = speed
            self.pred_pub.publish(msg)
            command = AckermannDriveStamped()
            command.header = scan.header
            command.drive.steering_angle = command_steer
            command.drive.speed = command_speed
            self.preview_pub.publish(command)
            if self.drive_pub is not None:
                self.drive_pub.publish(command)
            if time.monotonic() - self.last_log >= 1.0:
                self.last_log = time.monotonic()
                self.get_logger().info(
                    'scan=%d rays=%d frame=%s steer=%.3f rad speed=%.3f m/s '
                    'target_speed=%.3f command_speed=%.3f m/s dry_run=%s '
                    'command_steer=%.3f assist=%s%s' % (
                        self.scan_count, len(scan.ranges), scan.header.frame_id,
                        steer, speed, target_speed, command_speed, self.dry_run,
                        command_steer, self.left_assist.state if self.left_assist else 'off',
                        acceleration_suffix))
        except Exception as exc:
            # In keyboard mode an inference/scan failure revokes the explicit
            # start request. A later fast inference or heartbeat cannot resume
            # driving without a fresh l press.
            if self.params['keyboard_control']:
                self.keyboard_enabled = False
            self.last_valid_scan = None
            self.stop()
            if time.monotonic() - self.last_error_log >= 1.0:
                self.last_error_log = time.monotonic()
                suffix = ('; drive disarmed, press l again after resolving the error'
                          if self.params['keyboard_control'] else '')
                self.get_logger().error('Scan rejected: %s%s' % (exc, suffix))

    def getObs(self, scan):
        # Resample one scan; standalone runtime manages the model's history.
        return scan_to_observation(
            scan.ranges, scan.angle_min, scan.angle_increment,
            scan.range_min, scan.range_max, self.params['laser_yaw_offset'])


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = AgentNode()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            if rclpy.ok():
                node.stop()
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
