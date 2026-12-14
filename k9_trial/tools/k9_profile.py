"""Frozen K9 deployment identity. These checks never change vehicle settings."""
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
TRIAL = ROOT / 'k9_trial'
POLICY = TRIAL / 'models/driving_policy_99d_K9_A7_0039m_off.ts'
POLICY_SHA = '37fd9e5e820cc35ea534fd0c2b0f8a7aea14a62210f78b2fd6624d1c7872398b'
CALIBRATION = dict(speed_to_erpm_gain=3350., speed_to_erpm_offset=0.,
                   steering_angle_to_servo_gain=1., steering_angle_to_servo_offset=.512)


def checked_cap(value):
    cap = float(value)
    if not math.isfinite(cap) or not 1.1 <= cap <= 8.:
        raise ValueError('K9 speed cap must be in [1.1,8] m/s')
    return cap


def checked_rate(value):
    rate = float(value)
    if not math.isfinite(rate) or rate <= 0:
        raise ValueError('가속·감속 제한은 0보다 큰 유한한 숫자여야 합니다.')
    return rate


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_files():
    if digest(POLICY) != POLICY_SHA: raise ValueError('K9 policy SHA256 mismatch')
    base = json.loads((TRIAL/'runtime_base.json').read_text())
    for name, sha in base['files'].items():
        if digest(ROOT/name) != sha: raise ValueError('Inherited runtime changed: '+name)
    manifest = json.loads((TRIAL/'release.json').read_text())
    for name, sha in manifest['files'].items():
        if digest(ROOT/name) != sha: raise ValueError('Release file changed: '+name)
    return manifest


def runtime_digest():
    h = hashlib.sha256()
    paths = [p for p in TRIAL.rglob('*') if p.is_file() and p.suffix in ('.py', '.sh', '.yaml', '.ts', '.npz')
             and not any(x in p.parts for x in ('local', '__pycache__', 'tests', 'reports'))]
    paths += [ROOT/p for p in json.loads((TRIAL/'runtime_base.json').read_text())['files']]
    for p in sorted(paths):
        h.update(str(p.relative_to(ROOT)).encode()); h.update(p.read_bytes())
    return h.hexdigest()


def check_vehicle(config):
    for key, expected in CALIBRATION.items():
        if type(config.get(key)) is not float or abs(config[key]-expected) > 1e-9:
            raise ValueError('Vehicle calibration mismatch: '+key)
    if config.get('port') != '/dev/sensors/vesc': raise ValueError('Unexpected VESC port')
    for key, expected in (('speed_max', 30000.), ('speed_min', -30000.)):
        if type(config.get(key)) is not float or config[key] != expected:
            raise ValueError('VESC ERPM command bound differs: '+key)


def check_agent(params, cap, require_live=True, max_deceleration=7., max_acceleration=4.):
    expected = dict(speed_limit=checked_cap(cap), max_acceleration=checked_rate(max_acceleration),
                    max_deceleration=checked_rate(max_deceleration),
                    enable_speed_limiter=True, left_turn_assist=False, keyboard_control=True,
                    response_compensation_file='', laser_yaw_offset=0., policy_backend='torchscript',
                    scan_timeout=.2, keyboard_timeout=.5)
    if require_live: expected['dry_run'] = False
    for key, value in expected.items():
        if type(params.get(key)) is not type(value) or params[key] != value:
            raise ValueError('Live agent parameter mismatch: %s=%r (expected %r)' % (key, params.get(key), value))
    if Path(params.get('policy_file', '')).resolve() != POLICY:
        raise ValueError('Live policy_file is not the isolated K9 artifact')


def add_stack():
    sys.path.insert(0, str(ROOT/'src/f1tenth_ros/f1tenth_stack'))
