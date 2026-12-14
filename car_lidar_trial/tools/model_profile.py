"""Frozen upstream LiDAR runtime plus explicit Team2 calibration; no ROS."""
import hashlib
import importlib
import json
from pathlib import Path
import sys

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[2]
TRIAL = ROOT/'car_lidar_trial'
UPSTREAM = TRIAL/'upstream/src/f1tenth'
SOLO = {
    'it0650': 'runs/bc_QUAL1201_lidar/res_mpc_w/ckpt/it0650/policy.npz',
    'it0850': 'runs/bc_QUAL1201_lidar/res_rl_w_ns/ckpt/it0850/policy.npz',
}
GATES = {
    'c0': 'runs/h2h/res2_0850/ckpt/it2100/policy.npz',
    'b': 'runs/h2h/selfplay/stage1b/ab/ckpt/it2600/B/policy.npz',
    'r': 'runs/h2h/selfplay/stage1b/r/ckpt/it2700/A/policy.npz',
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def checked_cap(value):
    cap = float(value)
    if not np.isfinite(cap) or not 0. < cap <= 8.:
        raise ValueError('Speed cap must be in (0,8] m/s')
    return cap


def runtime_digest():
    files = [TRIAL/'configs/profile.json', TRIAL/'provenance.json', TRIAL/'run.sh']
    for folder in ('tools', 'configs', 'upstream'):
        files += [p for p in (TRIAL/folder).rglob('*') if p.is_file()
                  and p.suffix in ('.py', '.sh', '.json', '.yaml', '.npz')]
    files += list((ROOT/'src/car_lidar_field').rglob('*.py'))
    files += [ROOT/'src/car_lidar_field/package.xml', ROOT/'src/car_lidar_field/setup.cfg']
    stack = ROOT/'src/f1tenth_ros'
    files += [stack/'f1tenth_stack/launch/bringup_launch.py',
              stack/'f1tenth_stack/f1tenth_stack/keyboard_to_ackermann_drive.py']
    for suffix in ('*.cpp', '*.hpp', '*.h'):
        files += list((stack/'vesc').rglob(suffix))
        files += list((stack/'ackermann_mux').rglob(suffix))
    rows = {str(p.relative_to(ROOT)): digest(p) for p in sorted(set(files))}
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


class Profile:
    ROOT = ROOT

    def __init__(self, solo='it0650', gate='off'):
        if solo not in SOLO or gate not in ('off', *GATES):
            raise ValueError('Use solo it0650/it0850 and gate off/c0/b/r; rejected A is not deployable')
        self.solo, self.gate = solo, gate
        self.data = json.loads((TRIAL/'configs/profile.json').read_text())
        self.data.update(name='car_lidar_1214_'+solo+'_gate_'+gate,
                         model=dict(policy=SOLO[solo], policy_sha256=digest(UPSTREAM/SOLO[solo]),
                                    gate_policy=GATES.get(gate),
                                    gate_policy_sha256=digest(UPSTREAM/GATES[gate]) if gate != 'off' else None))

    def verify(self):
        manifest = json.loads((TRIAL/'provenance.json').read_text())
        for name, want in manifest['files'].items():
            if digest(ROOT/name) != want:
                raise ValueError('Original upstream file changed: '+name)
        params = yaml.safe_load((TRIAL/'configs/vesc.yaml').read_text())['/**']['ros__parameters']
        for key in ('speed_to_erpm_gain', 'speed_to_erpm_offset',
                    'steering_angle_to_servo_gain', 'steering_angle_to_servo_offset'):
            if type(params[key]) is not float or params[key] != self.data['vehicle'][key]:
                raise ValueError('Team2 calibration type/value mismatch: '+key)
        if params['port'] != self.data['vehicle']['port']:
            raise ValueError('VESC port mismatch')
        if self.data['vehicle']['erpm_per_mps'] != 3350.:
            raise ValueError('Team2 measured ERPM/mps must remain3350; upstream2950 is not our calibration')
        for path in (self.data['model']['policy'], self.data['model']['gate_policy']):
            if path is None:
                continue
            with np.load(UPSTREAM/path, allow_pickle=False) as weights:
                if weights['obs_mean'].shape != (177,) or weights['bc_W0'].shape != (256, 177):
                    raise ValueError('Expected177-dimension LiDAR observation')
                if any(not np.isfinite(weights[n]).all() for n in weights.files) or (weights['obs_std'] <= 0).any():
                    raise ValueError('Nonfinite model or invalid normalization')
        return self.data

    def runtime_digest(self):
        return runtime_digest()

    def receipt(self, cap):
        return TRIAL/'local'/('preflight_%s_%s_%g.json' % (self.solo, self.gate, checked_cap(cap)))

    def make_driver(self, cap):
        self.verify()
        sys.path.insert(0, str(UPSTREAM))
        module = importlib.import_module('racing.car_driver')
        if Path(module.__file__).resolve() != UPSTREAM/'racing/car_driver.py':
            raise ValueError('A different racing package contaminated the environment')
        vehicle = self.data['vehicle']
        driver = module.CarDriver('', str(UPSTREAM/SOLO[self.solo]), obs_mode='lidar',
            v_limit=checked_cap(cap), erpm_per_mps=vehicle['erpm_per_mps'],
            cmd_erpm_gain=vehicle['speed_to_erpm_gain'],
            gate_policy=str(UPSTREAM/GATES[self.gate]) if self.gate != 'off' else None,
            gate_opts=self.data['gate_options'], log=lambda _: None)
        if driver.loc is not None or driver.line is not None or driver.walls is not None:
            raise ValueError('LiDAR trial must not initialize localization or a map')
        return driver


def scan_array(ranges, angle_min, increment):
    scan = np.asarray(ranges, np.float32)
    if (scan.shape not in ((1080,), (1081,)) or not np.isfinite([angle_min, increment]).all()
            or abs(angle_min+2.355) > .02
            or abs(increment*(len(scan)-1)-4.71) > .03
            or np.mean(np.isfinite(scan) & (scan > .05) & (scan < 29.9)) < .35):
        raise ValueError('Unexpected scan shape, angle or finite returns')
    return scan


def prediction_packet(driver, seq, input_stamp, steering, command, cap):
    last = driver.last
    gate = last.get('gate') or {}
    return dict(valid=True, seq=seq, input_stamp=float(input_stamp), speed_cap_mps=cap,
        steering_rad=float(steering), command_speed_mps=float(command),
        target_speed_mps=float(last['v_target']), wheel_speed_mps=float(last['v_wheel']),
        mode='lidar', model_enabled=bool(driver.enabled),
        gate_use=bool(last['gate_use']), gate_stop=bool(last['gate_stop']),
        gate_distance_m=None if last['gate_d'] is None else float(last['gate_d']),
        gate_accepted=bool(gate.get('accepted', False)))
