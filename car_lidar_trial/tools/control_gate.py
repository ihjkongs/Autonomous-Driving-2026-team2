"""ROS-free watchdog and operator admission; no map or policy-based safety claim."""
from collections import deque
import math
import numpy as np


class CommandGate:
    def __init__(self, profile, cap):
        self.c = profile['control']
        self.cap = float(cap)
        self.ratio = profile['vehicle']['erpm_per_mps']/profile['vehicle']['speed_to_erpm_gain']
        self.armed = False
        self.vehicle_verified = False
        self.candidate = None
        self.candidate_time = self.core_time = self.heartbeat_time = -math.inf
        self.last_input_stamp, self.last_seq = -math.inf, -1
        self.core_fault, self.wheel_speed = 0, 0.
        self.ready_since = None
        self.timings = deque(maxlen=int(self.c['timing_window']))
        self.reason, self.last_token = 'waiting_for_inputs', None

    def stop(self, reason):
        self.armed, self.reason = False, reason

    def on_core(self, now, erpm, fault, erpm_per_mps, source_age_ms):
        if not math.isfinite(erpm) or not -.02 <= source_age_ms/1000 <= self.c['core_timeout_s']:
            self.core_time = -math.inf
            self.stop('invalid_or_stale_core')
            return
        self.core_time, self.core_fault = now, int(fault)
        self.wheel_speed = erpm/erpm_per_mps
        if self.core_fault:
            self.stop('vesc_fault_'+str(self.core_fault))

    def on_candidate(self, packet, now, ros_now):
        try:
            required = ('input_stamp', 'steering_rad', 'command_speed_mps', 'target_speed_mps', 'compute_ms')
            if (not packet.get('valid') or packet.get('mode') != 'lidar'
                    or any(not math.isfinite(float(packet[k])) for k in required)):
                raise ValueError('invalid candidate')
            seq, stamp = packet['seq'], float(packet['input_stamp'])
            if type(seq) is not int or seq <= self.last_seq or stamp <= self.last_input_stamp:
                raise ValueError('nonmonotonic candidate')
            self.last_seq, self.last_input_stamp = seq, stamp
            if not -.02 <= ros_now-stamp <= self.c['candidate_timeout_s']:
                raise ValueError('expired scan')
            if not 0 <= packet['compute_ms'] <= self.c['maximum_compute_ms']:
                raise ValueError('compute timeout')
            if abs(packet['steering_rad']) > self.c['max_steer_rad']+1e-6:
                raise ValueError('steering bounds')
            if not 0 <= packet['target_speed_mps'] <= self.cap+1e-5:
                raise ValueError('speed bounds')
            if abs(packet['command_speed_mps']-packet['target_speed_mps']*self.ratio) > 1e-4:
                raise ValueError('speed conversion mismatch')
            if abs(packet['speed_cap_mps']-self.cap) > 1e-6:
                raise ValueError('cap mismatch')
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
            self.candidate, self.ready_since = None, None
            self.stop('invalid_or_stale_prediction')
            return False
        self.candidate, self.candidate_time = dict(packet), now
        self.timings.append(float(packet['compute_ms']))
        if self.timing_ok():
            self.ready_since = now if self.ready_since is None else self.ready_since
        else:
            self.ready_since = None
        return True

    def timing_p95(self):
        return float(np.percentile(self.timings, 95)) if self.timings else None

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
        return None

    def ready(self, now):
        reason = self.fault(now)
        if reason:
            return False, reason
        if self.ready_since is None or now-self.ready_since < self.c['ready_hold_s']:
            return False, 'waiting_for_stable_inputs'
        if abs(self.wheel_speed) > .3:
            return False, 'vehicle_not_stationary'
        return True, 'ready_press_l'

    def on_key(self, token, enabled, now):
        self.heartbeat_time = now
        if not enabled:
            self.last_token = token
            self.stop('operator_stop')
            return False
        if token == self.last_token:
            return self.armed
        self.last_token = token
        ok, reason = self.ready(now)
        if not ok:
            self.stop('start_rejected:'+reason)
            return False
        self.armed, self.reason = True, 'driving'
        return True

    def tick(self, now):
        reason = self.fault(now)
        if reason:
            self.ready_since = None
        if self.armed and now-self.heartbeat_time > self.c['heartbeat_timeout_s']:
            reason = 'keyboard_heartbeat_lost'
        if self.armed and reason:
            self.stop(reason)
        if not self.armed or not self.candidate.get('model_enabled'):
            return 0., 0.
        self.reason = 'driving'
        return float(self.candidate['steering_rad']), float(self.candidate['command_speed_mps'])
