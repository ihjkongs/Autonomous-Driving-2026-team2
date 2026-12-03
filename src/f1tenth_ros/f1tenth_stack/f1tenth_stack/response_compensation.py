"""Optional bounded feed-forward correction; no claim of cancelling dead time.

Profiles are identified offline. This module never consumes map/pose or changes
policy weights, VESC calibration, speed caps, or stop/watchdog decisions.
"""
import json
import math
from pathlib import Path

from f1tenth_stack.speed_limiter import SpeedLimiter


def clip(value, lower, upper):
    return min(upper, max(lower, value))


class ResponseCompensator:
    def __init__(self, profile, speed_limit, acceleration, deceleration):
        if profile.get('schema') != 'f1tenth-response-compensation-v1':
            raise ValueError('Unsupported response compensation profile')
        if profile.get('offline_gate_passed', True) is not True:
            raise ValueError('Response profile failed its held-out offline checks')
        self.closed_loop_gate_passed = profile.get('closed_loop_gate_passed')
        self.speed_limit = float(speed_limit)
        self.validated_max = float(profile['max_input_speed_mps'])
        if not 0 < self.speed_limit <= self.validated_max:
            raise ValueError('Speed limit exceeds response-profile data range')
        steering, speed = profile['steering'], profile['speed']
        self.gain = float(steering['gain'])
        self.offset = float(steering['offset_rad'])
        self.lead = float(steering['lead_s'])
        self.filter_tau = float(steering['derivative_filter_s'])
        self.max_correction = float(steering['max_correction_rad'])
        self.max_steer = float(steering['max_output_rad'])
        self.speed_gain = float(speed['gain'])
        self.speed_offset = float(speed['offset_mps'])
        values = (self.speed_limit, self.validated_max, self.gain, self.offset,
                  self.lead, self.filter_tau, self.max_correction,
                  self.max_steer, self.speed_gain, self.speed_offset)
        if not all(math.isfinite(x) for x in values):
            raise ValueError('Non-finite response profile')
        if not (.5 <= self.gain <= 1.5 and abs(self.offset) <= .06
                and 0 <= self.lead <= .2 and .01 <= self.filter_tau <= .2
                and 0 <= self.max_correction <= .15
                and 0 < self.max_steer <= .48
                and .75 <= self.speed_gain <= 1.25
                and abs(self.speed_offset) <= .2):
            raise ValueError('Response profile exceeds supported bounds')
        self.speed_guard = SpeedLimiter(acceleration, deceleration)
        self.reset()

    @classmethod
    def from_file(cls, path, speed_limit, acceleration, deceleration):
        with Path(path).expanduser().open() as stream:
            profile = json.load(stream)
        return cls(profile, speed_limit, acceleration, deceleration)

    def reset(self):
        self.previous = None
        self.last_time = None
        self.derivative = 0.
        self.speed_guard.reset()

    def update(self, steering, speed, now):
        if not all(math.isfinite(x) for x in (steering, speed, now)) or speed < 0:
            self.reset()
            raise ValueError('Invalid response-compensation command')
        if self.last_time is not None and now <= self.last_time:
            self.reset()
            raise ValueError('Response compensation requires increasing time')
        if self.last_time is not None and now-self.last_time > .2:
            self.reset()
        if self.last_time is not None:
            dt = min(.1, now-self.last_time)
            raw_derivative = clip((steering-self.previous)/dt, -4., 4.)
            alpha = 1.-math.exp(-dt/self.filter_tau)
            self.derivative += alpha*(raw_derivative-self.derivative)
        self.previous, self.last_time = steering, now
        proposed = self.gain*steering+self.offset+self.lead*self.derivative
        correction = clip(proposed-steering, -self.max_correction, self.max_correction)
        corrected_steering = clip(steering+correction, -self.max_steer, self.max_steer)
        # Zero remains zero, regardless of a fitted static speed offset.
        target_speed = (clip(self.speed_gain*speed+self.speed_offset, 0., self.speed_limit)
                        if speed > 0 else 0.)
        if speed == 0.:
            self.speed_guard.reset()
            corrected_speed = 0.
        else:
            corrected_speed = self.speed_guard.update(target_speed, now)
        return corrected_steering, corrected_speed
