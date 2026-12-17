"""Final-map deployment identity (final_k9map L-D): K9 trial runtime (src/, k9_trial/configs) unchanged, policy and close-range stop
from final_k9map/deploy/release_final.json (written by tools/freeze_final.py). These checks never change vehicle settings.
Copied from k9_trial/tools/k9_profile.py (unchanged there)."""
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
TRIAL = ROOT / 'k9_trial'
DEPLOY = ROOT / 'final_k9map/deploy'
RELEASE = DEPLOY / 'release_final.json'
CALIBRATION = dict(speed_to_erpm_gain=3350., speed_to_erpm_offset=0.,
                   steering_angle_to_servo_gain=1., steering_angle_to_servo_offset=.512)
K9_CONFIGS = ['k9_trial/configs/agent.yaml', 'k9_trial/configs/vesc.yaml', 'k9_trial/configs/sensors.yaml', 'k9_trial/configs/mux.yaml']
CODE = ['final_k9map/deploy/closestop_assist.py', 'final_k9map/deploy/agent_closestop.py', 'final_k9map/deploy/agent_closestop.sh',
        'final_k9map/overlay/files/src/f1tenth/mzK_closestop.py', 'final_k9map/deploy/final.sh',
        'final_k9map/deploy/tools/final_profile.py', 'final_k9map/deploy/tools/race_final.py', 'final_k9map/deploy/tools/preflight_final.py']


def checked_cap(value):
    cap = float(value)
    if not math.isfinite(cap) or not 1.1 <= cap <= 8.9:
        raise ValueError('speed cap must be in [1.1,8.9] m/s')
    return cap


def checked_rate(value):
    rate = float(value)
    if not math.isfinite(rate) or rate <= 0:
        raise ValueError('가속·감속 제한은 0보다 큰 유한한 숫자여야 합니다.')
    return rate


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def release():
    if not RELEASE.is_file():
        raise ValueError('release_final.json 없음: 노트북에서 freeze_final.py로 모델을 등록한 뒤 git pull 하세요.')
    return json.loads(RELEASE.read_text())


def model(label=None):
    """(label, absolute TS path, sha256) of the requested or default model."""
    rel = release(); label = label or rel.get('default_model')
    if not label or label not in rel.get('models', {}):
        raise ValueError('등록된 모델이 아닙니다: %r (등록: %s)' % (label, ', '.join(rel.get('models', {})) or '없음'))
    m = rel['models'][label]
    return label, (ROOT / m['file']).resolve(), m['sha256']


def checked_model_cap(label, cap):
    """refuse a speed cap above the model's registered cap_max (freeze_final --cap-max; e.g. K9ref bench only)."""
    m = release()['models'][label]; lim = m.get('cap_max')
    if lim is not None and float(cap) > float(lim) + 1e-9:
        raise ValueError('모델 %s의 등록 상한은 %.1f m/s입니다(%s). --speed를 낮추세요.' % (label, float(lim), m.get('status', '')))
    return m.get('status')


def verify_files(label=None):
    label, path, sha = model(label)
    if digest(path) != sha: raise ValueError('policy SHA256 mismatch: ' + str(path))
    base = json.loads((TRIAL / 'runtime_base.json').read_text())
    for name, s in base['files'].items():
        if digest(ROOT / name) != s: raise ValueError('Inherited runtime changed: ' + name)
    k9 = json.loads((TRIAL / 'release.json').read_text())['files']
    for name in K9_CONFIGS:
        if digest(ROOT / name) != k9[name]: raise ValueError('K9 config changed: ' + name)
    for name, s in release()['files'].items():
        if digest(ROOT / name) != s: raise ValueError('Deploy file changed after freeze: ' + name)
    return label, path, sha


def runtime_digest(label=None):
    label, path, sha = model(label)
    h = hashlib.sha256(); h.update(sha.encode())
    paths = [ROOT / p for p in json.loads((TRIAL / 'runtime_base.json').read_text())['files']] + [ROOT / p for p in K9_CONFIGS + CODE]
    for p in sorted(paths):
        h.update(str(p.relative_to(ROOT)).encode()); h.update(p.read_bytes())
    return h.hexdigest()


def check_vehicle(config):
    for key, expected in CALIBRATION.items():
        if type(config.get(key)) is not float or abs(config[key] - expected) > 1e-9:
            raise ValueError('Vehicle calibration mismatch: ' + key)
    if config.get('port') != '/dev/sensors/vesc': raise ValueError('Unexpected VESC port')
    for key, expected in (('speed_max', 30000.), ('speed_min', -30000.)):
        if type(config.get(key)) is not float or config[key] != expected:
            raise ValueError('VESC ERPM command bound differs: ' + key)


def check_agent(params, cap, policy, require_live=True, max_deceleration=7., max_acceleration=4.):
    expected = dict(speed_limit=checked_cap(cap), max_acceleration=checked_rate(max_acceleration),
                    max_deceleration=checked_rate(max_deceleration),
                    enable_speed_limiter=True, left_turn_assist=False, keyboard_control=True,
                    response_compensation_file='', laser_yaw_offset=0., policy_backend='torchscript',
                    scan_timeout=.2, keyboard_timeout=.5)
    if require_live: expected['dry_run'] = False
    for key, value in expected.items():
        if type(params.get(key)) is not type(value) or params[key] != value:
            raise ValueError('Live agent parameter mismatch: %s=%r (expected %r)' % (key, params.get(key), value))
    if Path(params.get('policy_file', '')).resolve() != Path(policy).resolve():
        raise ValueError('Live policy_file is not the registered final model')


def add_stack():
    sys.path.insert(0, str(ROOT / 'src/f1tenth_ros/f1tenth_stack'))
    sys.path.insert(0, str(DEPLOY))
