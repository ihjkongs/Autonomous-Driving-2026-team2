"""Opt-in local left-turn rule; not a route planner or collision guarantee."""
import math
import numpy as np


class LeftTurnAssist:
    def __init__(self, steer=.45, speed=.8, front_distance=2.6, left_distance=3.,
                 front_min_distance=1.5, model_steer_max=.35):
        values = (steer, speed, front_distance, left_distance, front_min_distance)
        if (not all(math.isfinite(x) and x > 0 for x in values) or steer > .48 or
                front_min_distance >= front_distance):
            raise ValueError('Left assist requires positive finite settings and steer <= .48')
        if not math.isfinite(model_steer_max) or not -.48 <= model_steer_max < steer:
            raise ValueError('Model steering trigger must be finite, >= -.48 and < assist steer')
        self.steer, self.speed = steer, speed
        self.front_distance, self.left_distance = front_distance, left_distance
        self.front_min_distance = front_min_distance
        self.model_steer_max = model_steer_max
        angles = np.linspace(-2.35, 2.35, 1080)
        self.front_mask = np.abs(angles) <= math.radians(10)
        self.left_mask = (angles >= math.radians(85)) & (angles <= math.radians(95))
        self.reset()

    def reset(self):
        self.state = 'idle'
        self.candidate_frames = 0
        self.clear_frames = 0
        self.closed_frames = 0
        self.started = None

    @property
    def blocked(self):
        return self.state.startswith('blocked_')

    def update(self, observation, steer, speed, now):
        scan = np.asarray(observation)
        if (scan.shape != (1080,) or not np.isfinite(scan).all() or
                not all(math.isfinite(x) for x in (steer, speed, now)) or speed < 0):
            raise ValueError('Invalid left-assist input')
        front = scan[self.front_mask]
        front_near, front_clear, front_far = np.quantile(front, [.1, .25, .75])
        left_clear = float(np.quantile(scan[self.left_mask], .25))
        if self.blocked:
            return 0., 0.
        # Check before idle/cooldown early returns: a missed turn trigger must
        # never disable this last-resort frontal stop. It stays latched until
        # reset by the operator; it is not a stopping-distance guarantee.
        if front_near < .4:
            self.state = 'blocked_front'
            return 0., 0.
        if self.state == 'cooldown':
            # Re-arm only after leaving this opening, avoiding immediate retrigger.
            self.closed_frames = self.closed_frames + 1 if left_clear < 2. else 0
            if self.closed_frames >= 10:
                self.reset()
            return steer, speed
        if self.state == 'idle':
            candidate = (front_clear >= self.front_min_distance and
                         front_far <= self.front_distance and left_clear >= self.left_distance
                         and steer <= self.model_steer_max)
            self.candidate_frames = self.candidate_frames + 1 if candidate else 0
            if self.candidate_frames < 3:
                return steer, speed
            self.started = now
            self.state = 'turning'
        if now - self.started >= 3.:
            self.state = 'blocked_timeout'
            return 0., 0.
        # Keep the turn through transient model reversals, then hand back only
        # after a broad front sector opens consistently. Thresholds are heuristic.
        self.clear_frames = self.clear_frames + 1 if front_clear >= 3. else 0
        if now - self.started >= .4 and self.clear_frames >= 3:
            self.state = 'cooldown'
            return steer, min(speed, self.speed)
        return self.steer, min(speed, self.speed)
