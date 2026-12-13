"""Bounded, optional steering smoothing; no position, odometry or speed control.

This is an experimental command filter, not a collision-avoidance controller.
It only uses the current already-validated 1080-ray observation and commanded
speed. A failed corridor/turn check immediately passes through the raw action.
"""
import math

import numpy as np


class StraightSteeringSmoother:
    def __init__(self, tau=.020, max_correction=.010, gate_file=''):
        if not math.isfinite(tau) or not .005 <= tau <= .05:
            raise ValueError('Smoothing tau must be within [0.005,0.05] seconds')
        if not math.isfinite(max_correction) or not 0 < max_correction <= .02:
            raise ValueError('Smoothing correction must be within (0,0.02] radians')
        self.tau = float(tau)
        self.max_correction = float(max_correction)
        angle = np.linspace(-2.35, 2.35, 1080)
        self.front = np.abs(angle) <= math.radians(12)
        self.sides = [(sign, np.flatnonzero((angle*sign >= math.radians(55)) &
                                          (angle*sign <= math.radians(110)))[::3])
                      for sign in (1., -1.)]
        self.cos, self.sin = np.cos(angle), np.sin(angle)
        self.gate_features = self.gate_labels = None
        if gate_file:
            with np.load(gate_file, allow_pickle=False) as gate:
                self.gate_features = gate['features'].copy()
                self.gate_labels = gate['labels'].copy()
            if (self.gate_features.ndim != 2 or self.gate_features.shape[1] != 90 or
                    len(self.gate_features) != len(self.gate_labels) or
                    set(self.gate_labels.tolist()) != {0, 1, 5} or
                    not np.isfinite(self.gate_features).all()):
                raise ValueError('Invalid straight-end LiDAR template bank')
        self.reset()

    def reset(self):
        self.previous_time = None
        self.previous_raw = None
        self.previous_delta = 0.
        self.output = None
        self.eligible_since = None
        self.active = False

    def _wall(self, obs, sign, ids):
        distance = obs[ids]
        x, y = distance*self.cos[ids], distance*self.sin[ids]
        valid = (distance > .15) & (distance < 4.) & (x > -.35) & (x < 2.5)
        x, y = x[valid], y[valid]
        if len(x) < 10 or np.ptp(x) < .35:
            return None
        keep = np.ones(len(x), dtype=bool)
        for _ in range(2):
            xx, yy = x[keep], y[keep]
            if len(xx) < 10 or np.ptp(xx) < .35:
                return None
            cx, cy = xx.mean(), yy.mean()
            slope = float(np.dot(xx-cx, yy-cy)/np.dot(xx-cx, xx-cx))
            intercept = float(cy-slope*cx)
            residual = np.abs(y-slope*x-intercept)/math.sqrt(1+slope*slope)
            keep = residual <= .06
        fraction = float(keep.mean())
        if keep.sum() < 10 or fraction < .7:
            return None
        return math.atan(slope), sign*intercept/math.sqrt(1+slope*slope), fraction

    def corridor(self, observation):
        obs = np.asarray(observation)
        if obs.shape != (1080,) or not np.isfinite(obs).all() or (obs < .02).any():
            raise ValueError('Smoother requires a validated finite 1080-ray scan')
        front = float(np.quantile(obs[self.front], .1))
        if self.gate_features is not None:
            # Shape recognition only: no accumulated pose/phase, map lookup,
            # nearest-waypoint steering, or speed from the suspect VESC topic.
            feature = np.log1p(np.minimum(obs.reshape(90, 12).mean(1), 10.))
            distances = np.abs(self.gate_features-feature).mean(1)
            negative = float(distances[self.gate_labels == 0].min())
            positive = {label: float(distances[self.gate_labels == label].min()) for label in (1, 5)}
            label = min(positive, key=positive.get)
            distance = positive[label]
            side = min(float(np.quantile(obs[ids], .1)) for _, ids in self.sides)
            valid = distance <= .10 and negative-distance >= .005 and side >= .25
            return dict(valid=bool(valid), front_m=front, heading_rad=0., width_m=0.,
                        side_min_m=side, matched_section=label if valid else 0,
                        template_distance=distance, negative_distance=negative,
                        template_margin=negative-distance)
        walls = [self._wall(obs, sign, ids) for sign, ids in self.sides]
        if any(w is None for w in walls):
            return dict(valid=False, front_m=front, heading_rad=0., width_m=0., side_min_m=0.)
        left, right = walls
        heading = (left[0]+right[0])/2
        width = left[1]+right[1]
        side = min(left[1], right[1])
        valid = (abs(left[0]-right[0]) <= .15 and abs(heading) <= .18 and
                 .65 <= width <= 2.4 and side >= .25)
        return dict(valid=bool(valid), front_m=front, heading_rad=heading,
                    width_m=width, side_min_m=side)

    def update(self, observation, steer, command_speed, now):
        if not all(math.isfinite(float(x)) for x in (steer, command_speed, now)):
            self.reset()
            raise ValueError('Invalid smoothing action or timestamp')
        steer, command_speed, now = float(steer), float(command_speed), float(now)
        # Invalid scans fail closed through the agent's existing stop path.
        try:
            corridor = self.corridor(observation)
        except Exception:
            self.reset()
            raise
        dt = None if self.previous_time is None else now-self.previous_time
        delta = 0. if self.previous_raw is None else steer-self.previous_raw
        was_active = self.active
        reason = 'active'
        if dt is None or dt <= 0 or dt > .1:
            reason = 'startup_or_gap'
        elif command_speed < (4. if was_active else 4.5):
            reason = 'low_command_speed'
        elif abs(steer) > (.34 if was_active else .28):
            reason = 'large_steering'
        elif abs(delta) > .20:
            reason = 'rapid_turn_request'
        elif (abs(steer) > .20 and self.previous_raw is not None and
              abs(steer) > abs(self.previous_raw) and
              delta*self.previous_delta > 0.):
            reason = 'building_turn'
        elif not corridor['valid']:
            reason = 'corridor_not_straight'
        elif corridor['front_m'] < max(1.5 if was_active else 1.8, command_speed*.25):
            reason = 'front_approach'
        if reason != 'active':
            self.active = False
            self.eligible_since = None
            output = steer
        else:
            if self.eligible_since is None:
                self.eligible_since = now
            self.active = now-self.eligible_since >= .025-1e-9
            if not self.active:
                reason = 'arming'
                output = steer
            else:
                alpha = dt/(self.tau+dt)
                output = self.output+alpha*(steer-self.output)
                output = float(np.clip(output, steer-self.max_correction,
                                       steer+self.max_correction))
        self.previous_time, self.previous_raw = now, steer
        self.previous_delta, self.output = delta, output
        status = dict(active=self.active, reason=reason, raw_steer_rad=steer,
                      candidate_steer_rad=output, correction_rad=output-steer,
                      command_speed_mps=command_speed, tau_s=self.tau,
                      max_correction_rad=self.max_correction, **corridor)
        return output, status
