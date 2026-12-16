"""Close-range stop for the real-car agent node (final_k9map L-D). No ROS import: preflight tests this file without ROS.

The rule is final_k9map/overlay/files/src/f1tenth/mzK_closestop.CloseStop, loaded from that file so the car and the 2-car sim
(mzK_opp stop='lidar') run the same code. Only the bumper differs: real car 0.22 m ahead of the LiDAR (tacar_scans README),
sim 0.13 m (gym), so GAP is the same bumper-to-object distance on both.

CloseStopAssist has the LeftTurnAssist interface the unchanged agent_node already calls right after
target_speed = min(speed, speed_limit):  update(obs, steer, target_speed, now) -> (steer, target_speed), .blocked, .state, .reset().
While .blocked the node resets the speed limiter and commands 0 m/s; on release the limiter ramps up again (max_acceleration).
Inputs: obs = the node's 1080-beam scan_to_observation of the newest scan, steer = the model steering, speed for the engage gate =
the speed limiter's last command (the node has no odometry), as in the bag replay.
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULE_FILE = ROOT / 'final_k9map/overlay/files/src/f1tenth/mzK_closestop.py'
REAL_CAR = dict(bumper=0.22, fov_deg=50.)   # 60 -> 50 deg: hairpin side wall at 51-60 deg (review/field_20261216/FALSE_STOP.md)


def load_rule():
    spec = importlib.util.spec_from_file_location('mzK_closestop_deploy', str(RULE_FILE))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


class CloseStopAssist:
    steer = 0.
    speed = 0.

    def __init__(self, speed_source, **over):
        self.CS = load_rule(); self.over = dict(REAL_CAR, **over); self.speed_source = speed_source
        self.cs = self.CS.CloseStop(**self.over); self.state = 'idle'; self.n_engage = 0; self.last_event = None

    @property
    def params(self):
        return dict(self.cs.p)

    @property
    def blocked(self):
        return self.state == 'blocked_close'

    def reset(self):
        self.n_engage += self.cs.n_engage
        self.cs = self.CS.CloseStop(**self.over); self.state = 'idle'

    def update(self, observation, steer, speed, now):
        v_prev = float(self.speed_source())
        was = self.cs.active
        active = self.cs.update(observation, v_prev, float(steer))
        if active and not was: self.last_event = dict(t=now, v_prev=v_prev, steer=float(steer), hits=self.cs.hits(observation, float(steer)))
        self.state = 'blocked_close' if active else 'idle'
        return steer, speed

    def engagements(self):
        return self.n_engage + self.cs.n_engage
