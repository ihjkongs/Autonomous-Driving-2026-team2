"""Racing-line expert: Stanley steering (curvature feedforward + heading + lateral error, with the
actuation delay predicted out) and the line's planned speed a little ahead. Uses the true pose,
so it is the privileged teacher for behavior cloning."""
import numpy as np

WHEELBASE = 0.35  # sim model lf + lr


class StanleyExpert:
    def __init__(self, line, k_e=2.0, k_psi=0.6, delay=0.05, v_ahead=0.2):
        self.line, self.k_e, self.k_psi, self.delay, self.v_ahead = line, k_e, k_psi, delay, v_ahead
        self.i = None

    def reset(self):
        self.i = None

    def __call__(self, x, y, yaw, speed):
        """returns (steer rad, speed m/s)."""
        L = self.line
        px, py = x + speed * self.delay * np.cos(yaw), y + speed * self.delay * np.sin(yaw)
        self.i = L.nearest(px, py, self.i)
        e, epsi = L.frenet(px, py, yaw, self.i)
        steer = np.arctan(WHEELBASE * L.kappa[self.i]) + self.k_psi * epsi + np.arctan2(-self.k_e * e, speed + 1.0)
        v = L.v[(self.i + int(self.v_ahead * L.v[self.i] / L.ds)) % L.n]
        return float(steer), float(v)
