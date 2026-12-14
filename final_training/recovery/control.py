"""Signed-speed command/plant contracts and a privileged recovery teacher.

Reverse actuation is a bounded hypothesis, NOT measured Team2 reverse dynamics.
No upstream code or existing forward-only policy is changed.
"""
from collections import deque
import math
import numpy as np

DT = .025
REVERSE_CAP = .55


def wrap(a):
    return (a+math.pi) % (2*math.pi)-math.pi


def arc_increment(current, previous, length):
    """Signed progress, including wrap; a backward crossing cannot count as a lap."""
    return (current-previous+length/2) % length-length/2


def mirror_steering(raw, neutral):
    """Mirror about actuator neutral: for delta=k*u+b, u'=-u-2*b/k."""
    return np.clip(2*neutral-raw, -.48, .48)


class SignedLimiter:
    """Brake to rest before changing sign; measured speed prevents a rolling shift."""
    def __init__(self, dt=DT, acceleration=4., deceleration=7., reverse_acceleration=.6, dwell=.25):
        self.dt, self.a, self.d, self.ra, self.dwell = dt, acceleration, deceleration, reverse_acceleration, dwell
        self.v, self.gear, self.rest_time = 0., 0, 0.

    def step(self, target, velocity):
        if not np.isfinite([target, velocity]).all() or not -REVERSE_CAP <= target <= 8.:
            raise ValueError('Expected finite signed target in [-0.55,8] and measured velocity')
        request = int(np.sign(target))
        if request and self.gear and request != self.gear:
            self.rest_time = self.rest_time+self.dt if abs(velocity) < .035 and abs(self.v) < 1e-8 else 0.
            if self.rest_time < self.dwell-1e-12:
                target = 0.
            else:
                self.gear, self.rest_time = request, 0.
        elif request and not self.gear:
            # Initial reverse also requires the vehicle to be stationary.
            if request < 0 and abs(velocity) >= .035:
                target = 0.
            else:
                self.gear = request
        elif request == self.gear:
            self.rest_time = 0.
        speeding = self.v*target >= 0. and abs(target) > abs(self.v)
        rate = (self.ra if target < 0 else self.a) if speeding else self.d
        self.v += float(np.clip(target-self.v, -rate*self.dt, rate*self.dt))
        if abs(self.v) < 1e-10:
            self.v = 0.
        return self.v


class SignedResponse:
    """PF-family parameters with a new signed command path, not bit-exact legacy dynamics."""
    def __init__(self, plant, dt=DT):
        self.p, self.dt = plant, dt
        self.queue = deque([0.]*int(math.ceil(plant['ld']/dt)))

    def update(self, target, velocity):
        if not np.isfinite([target, velocity]).all():
            raise ValueError('Nonfinite signed response input')
        self.queue.append(float(target))
        delayed = self.queue.popleft()
        # Outer signed limiter owns command slew and gear dwell (no double limiting).
        requested = (delayed-velocity)/self.p['tc']
        accelerating = delayed*velocity >= 0. and abs(delayed) > abs(velocity)
        rate = min(.8, self.p['acc']) if delayed < 0 and accelerating else (
            self.p['acc'] if accelerating else self.p['dec'])
        return float(np.clip(requested, -rate, rate))


class RecoveryTeacher:
    """Map/pose available ONLY to the oracle; labels are raw steering/signed speed.

    A recovery starts in a straight false branch. The teacher brakes, backs up
    beyond its mouth, stops again, then follows the unique main loop.
    Unknown occupied space behind the car is NOT declared safe by this oracle.
    """
    def __init__(self, branch, route, plant, cap, forward_teacher):
        self.mouth = np.asarray(branch['mouth'], float)
        self.direction = np.asarray(branch['direction'], float)
        self.plant, self.route, self.cap = plant, route, cap
        self.forward = forward_teacher
        self.stage, self.rest_time = 'brake', 0.
        self.merge_phase = route.project(self.mouth)[0]
        self.previous = self.merge_phase
        self.rejoined = False

    def act(self, state):
        v = float(state[3])
        along = float((state[:2]-self.mouth) @ self.direction)
        if self.stage in ('brake', 'brake_reverse'):
            self.rest_time = self.rest_time+DT if abs(v) < .035 else 0.
            if self.rest_time >= .30:
                self.stage = 'reverse' if self.stage == 'brake' else 'forward'
                self.rest_time = 0.
            return self.neutral_steer(), 0.
        if self.stage == 'reverse':
            # Begin stopping early enough for delayed reverse braking.
            remaining = along+.80
            if remaining <= .08:
                self.stage, self.rest_time = 'brake_reverse', 0.
                return self.neutral_steer(), 0.
            goal = self.mouth+self.direction*(along-.55)
            d = goal-state[:2]
            local_y = -math.sin(state[4])*d[0]+math.cos(state[4])*d[1]
            desired = math.atan(.35*2*local_y/max(.12, float(d@d)))
            steer = float(np.clip((desired-self.plant['b'])/self.plant['k'], -.48, .48))
            speed = -min(REVERSE_CAP, max(.15, math.sqrt(1.0*remaining)))
            return steer, speed
        s, lateral, _ = self.route.project(state[:2], self.previous)
        self.previous = s
        distance = (s-self.merge_phase+self.route.length/2) % self.route.length-self.route.length/2
        self.rejoined = self.rejoined or (distance > 1.5 and abs(lateral) < .20)
        steer, speed = self.forward.act(state, s, lateral)
        if not self.rejoined:
            speed = min(speed, 1.2)
        return steer, speed

    def neutral_steer(self):
        return float(np.clip(-self.plant['b']/self.plant['k'], -.48, .48))
