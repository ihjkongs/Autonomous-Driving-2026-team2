"""Independent command admission. No ROS, neural inference, or map matching here."""
from collections import deque
import math
import numpy as np


class CommandGate:
    def __init__(self, profile, cap, start_pose):
        self.c = profile['control']
        self.cap = float(cap)
        self.ratio = profile['vehicle']['erpm_per_mps']/profile['vehicle']['speed_to_erpm_gain']
        self.start_pose = start_pose
        self.armed = False
        self.ever_armed = False
        self.vehicle_verified = False
        self.candidate = None
        self.candidate_time = self.core_time = self.heartbeat_time = -math.inf
        self.last_input_stamp = -math.inf
        self.last_seq = -1
        self.core_fault = 0
        self.wheel_speed = 0.
        self.core_receive_gaps_ms = deque(maxlen=120)
        self.core_source_age_at_receive_ms = None
        self.ready_since = self.low_since = None
        self.timings = deque(maxlen=int(self.c['timing_window']))
        self._timing_p95 = None
        self.reason = 'waiting_for_inputs'
        self.last_token = None

    def stop(self, reason):
        self.armed = False
        self.reason = reason

    def on_core(self, now, erpm, fault, erpm_per_mps, source_age_ms=None):
        if not math.isfinite(erpm):
            self.core_time = -math.inf
            self.stop('invalid_core')
            return
        if math.isfinite(self.core_time):
            self.core_receive_gaps_ms.append(1000*(now-self.core_time))
        self.core_time = now
        self.core_source_age_at_receive_ms = (
            float(source_age_ms) if source_age_ms is not None and math.isfinite(source_age_ms) else None)
        self.core_fault = int(fault)
        self.wheel_speed = erpm/erpm_per_mps
        if self.core_fault:
            self.stop('vesc_fault_'+str(self.core_fault))

    def on_candidate(self, packet, now, ros_now):
        try:
            if not isinstance(packet, dict):
                raise ValueError('candidate must be an object')
            required = ['input_stamp', 'steering_rad', 'command_speed_mps', 'target_speed_mps',
                        'quality', 'x', 'y', 'yaw', 'compute_ms']
            if not packet.get('valid') or any(not math.isfinite(float(packet[k])) for k in required):
                raise ValueError('invalid candidate')
            seq = packet['seq']
            stamp = float(packet['input_stamp'])
            if type(seq) is not int or seq <= self.last_seq or stamp <= self.last_input_stamp:
                raise ValueError('nonmonotonic candidate')
            # Update ordering even on an expired packet; it cannot later be replayed.
            self.last_seq, self.last_input_stamp = seq, stamp
            if not -.02 <= ros_now-stamp <= self.c['candidate_timeout_s']:
                raise ValueError('expired scan')
            if not 0 <= packet['quality'] <= 1 or not 0 <= packet['compute_ms'] <= self.c['maximum_compute_ms']:
                raise ValueError('quality or compute time')
            if abs(packet['steering_rad']) > self.c['max_steer_rad']+1e-6:
                raise ValueError('steering bounds')
            if not 0 <= packet['target_speed_mps'] <= self.cap+1e-5:
                raise ValueError('speed bounds')
            if abs(packet['command_speed_mps']-packet['target_speed_mps']*self.ratio) > 1e-4:
                raise ValueError('speed interpretation mismatch')
            if abs(packet['speed_cap_mps']-self.cap) > 1e-6:
                raise ValueError('profile cap mismatch')
        except (KeyError, TypeError, ValueError, OverflowError):
            self.candidate = None
            self.ready_since = None
            self.stop('invalid_or_stale_prediction')
            return False
        self.candidate, self.candidate_time = dict(packet), now
        self.timings.append(float(packet['compute_ms']))
        self._timing_p95 = float(np.percentile(self.timings, 95))
        if packet['quality'] < self.c['quality_to_stop']:
            self.low_since = now if self.low_since is None else self.low_since
        else:
            self.low_since = None
        if packet['quality'] >= self.c['quality_to_start'] and self.timing_ok():
            self.ready_since = now if self.ready_since is None else self.ready_since
        else:
            self.ready_since = None
        return True

    def timing_p95(self):
        return self._timing_p95

    def timing_ok(self):
        return len(self.timings) >= self.c['timing_min_samples'] and self.timing_p95() <= self.c['timing_p95_ms']

    def fault(self, now):
        if not self.vehicle_verified:
            return 'vehicle_parameters_not_verified'
        if now-self.core_time > self.c['core_timeout_s']:
            return 'vesc_telemetry_stale'
        if self.core_fault:
            return 'vesc_fault_'+str(self.core_fault)
        if self.candidate is None or now-self.candidate_time > self.c['candidate_timeout_s']:
            return 'prediction_stale'
        if not self.timing_ok():
            return 'compute_budget_exceeded'
        if self.low_since is not None and now-self.low_since >= self.c['quality_stop_delay_s']:
            return 'localization_lost'
        return None

    def ready(self, now):
        reason = self.fault(now)
        if reason:
            return False, reason
        if self.ready_since is None or now-self.ready_since < self.c['ready_hold_s']:
            return False, 'waiting_for_stable_localization'
        if abs(self.wheel_speed) > .3:
            return False, 'vehicle_not_stationary'
        if not self.ever_armed:
            p = self.candidate
            distance = math.hypot(p['x']-self.start_pose[0], p['y']-self.start_pose[1])
            angle = abs((p['yaw']-self.start_pose[2]+math.pi) % (2*math.pi)-math.pi)
            if distance > self.c['initial_start_radius_m'] or angle > self.c['initial_heading_error_rad']:
                return False, 'not_at_marked_start'
        return True, 'ready_press_l'

    def on_key(self, token, enabled, now):
        self.heartbeat_time = now
        if not enabled:
            self.last_token = token
            self.stop('operator_stop')
            return False
        if token == self.last_token:
            return self.armed  # A recovered heartbeat never automatically re-arms.
        self.last_token = token
        ok, reason = self.ready(now)
        if not ok:
            self.stop('start_rejected:'+reason)
            return False
        self.armed = self.ever_armed = True
        self.reason = 'driving'
        return True

    def tick(self, now):
        reason = self.fault(now)
        if reason:
            self.ready_since = None
        if self.armed and now-self.heartbeat_time > self.c['heartbeat_timeout_s']:
            reason = 'keyboard_heartbeat_lost'
        if self.armed and reason:
            self.stop(reason)
        if not self.armed:
            return 0., 0.
        self.reason = 'driving'
        p = self.candidate
        # Upstream is disabled while waiting, until it receives the armed state.
        if not p.get('model_enabled'):
            return 0., 0.
        return float(p['steering_rad']), float(p['command_speed_mps'])
