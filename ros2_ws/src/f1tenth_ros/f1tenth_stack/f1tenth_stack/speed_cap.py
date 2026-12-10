"""Steering-dependent speed cap.

Lateral grip measured from SLAM poses of the 12/07 runs: about 5.5 m/s^2 at 2 m/s and
6-9 m/s^2 at 2.4-4 m/s with the steering at full lock (an earlier 3.1-3.6 m/s^2 estimate
from LiDAR signature rotation was too low). Off by default in agent.yaml until tested.
This cap limits the commanded speed so that v^2 / R stays under a_lat_max,
with R from the bicycle model R = L / tan(|steer|).

The cap works on the real speed. With VESC speed_to_erpm_gain set to G, the car
actually runs at cmd * G / 2950 (2950 ERPM per m/s, measured), so the cap on the
command is divided by speed_scale = G / 2950.
Pure Python (no numpy) so it can be tested without ROS.
"""
import math


class SpeedCap:
    def __init__(self, a_lat_max=6.0, wheelbase=0.33, speed_scale=3350.0 / 2950.0,
                 min_cap=2.0, steer_deadband=0.02):
        if a_lat_max <= 0 or wheelbase <= 0 or speed_scale <= 0:
            raise ValueError('a_lat_max, wheelbase and speed_scale must be positive')
        self.a_lat_max = a_lat_max      # m/s^2, allowed lateral acceleration
        self.wheelbase = wheelbase      # m
        self.speed_scale = speed_scale  # real speed / commanded speed
        self.min_cap = min_cap          # m/s real speed; never cap below this
        self.steer_deadband = steer_deadband  # rad; no cap on near-straight steering

    def real_speed_limit(self, steer):
        """Highest real speed (m/s) allowed at this steering angle; inf if uncapped."""
        s = abs(steer)
        if s <= self.steer_deadband:
            return math.inf
        radius = self.wheelbase / math.tan(s)
        return max(self.min_cap, math.sqrt(self.a_lat_max * radius))

    def apply(self, steer, cmd_speed):
        """Return the commanded speed after the cap (same units as cmd_speed)."""
        limit = self.real_speed_limit(steer) / self.speed_scale
        if cmd_speed > limit:
            return limit
        return cmd_speed
