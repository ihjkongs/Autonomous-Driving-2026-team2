"""One immutable model/map bundle; a separate, explicit vehicle trial profile."""
import hashlib
import importlib
import json
from pathlib import Path
import sys

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / 'trial_configs/team2.yaml'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_profile():
    data = yaml.safe_load(PROFILE.read_text())
    if data['schema'] != 1:
        raise ValueError('Unknown trial profile schema')
    return data


def runtime_files():
    files = [PROFILE, ROOT/'trial_configs/vesc.yaml', ROOT/'trial_configs/sensors.yaml',
             ROOT/'fixtures/qualifying_real_900.npz']
    files += sorted((ROOT/'trial_tools').glob('*.py'))
    files += sorted((ROOT/'trial_tools').glob('*.sh'))
    files += sorted((ROOT/'trial_tools').glob('*.cpp'))
    files += sorted((ROOT/'ros2_ws/src/external_racing_trial').rglob('*.py'))
    base = ROOT/'ros2_ws/src/f1tenth'
    files += [base/'racing'/n for n in ['car_driver.py', 'numpy_policy.py', 'obs.py']]
    files += [base/'tools/mapping/loc_filter.py']
    hardware = ROOT/'ros2_ws/src/f1tenth_ros'
    files += sorted((hardware/'vesc').rglob('*.cpp'))
    files += sorted((hardware/'vesc').rglob('*.hpp'))
    files += sorted((hardware/'vesc').rglob('*.h'))
    files += [hardware/'f1tenth_stack/launch/bringup_launch.py', hardware/'f1tenth_stack/config/mux.yaml']
    p = load_profile()['model']
    files += [base/p['policy'], base/p['raceline'], Path(str(base/p['hits'])+'_hits.npz')]
    files += sorted((base/p['map']).glob('*_map.*'))
    if localization_backend() == 'native_wallmap':
        from native_wallmap import artifact_paths, validate_build
        validate_build()
        files += list(artifact_paths())
    return sorted(set(files))


def localization_backend():
    value = load_profile().get('execution', {}).get('localization_backend', 'numpy')
    if value not in ('numpy', 'native_wallmap'):
        raise ValueError('Unknown localization backend')
    return value


def runtime_digest():
    rows = {str(p.relative_to(ROOT)): digest(p) for p in runtime_files()}
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def verify_bundle():
    p = load_profile()
    base = ROOT/p['model']['sim_path']
    policy = base/p['model']['policy']
    if digest(policy) != p['model']['policy_sha256']:
        raise ValueError('Selected external policy hash changed')
    manifest = json.loads((ROOT/'provenance/upstream_archive.json').read_text())
    required = [base/'racing'/n for n in ['car_driver.py', 'obs.py', 'numpy_policy.py']]
    required += [base/'tools/mapping/loc_filter.py', policy, base/p['model']['raceline'],
                 Path(str(base/p['model']['hits'])+'_hits.npz')]
    required += sorted((base/p['model']['map']).glob('*_map.*'))
    required += sorted((ROOT/'ros2_ws/src/f1tenth_ros/vesc').rglob('*.cpp'))
    for f in required:
        if digest(f) != manifest['files_sha256'][str(f.relative_to(ROOT))]:
            raise ValueError('Upstream runtime file changed: '+str(f))
    with np.load(policy, allow_pickle=False) as weights:
        if weights['obs_mean'].shape != (119,) or weights['bc_W0'].shape != (256, 119):
            raise ValueError('Unexpected external model observation contract')
        for name in weights.files:
            if not np.isfinite(weights[name]).all():
                raise ValueError('Invalid external weights: '+name)
        if (weights['obs_std'] <= 0).any():
            raise ValueError('Invalid normalization scale')
    expected = {k: p['vehicle'][k] for k in ['speed_to_erpm_gain', 'speed_to_erpm_offset',
                'steering_angle_to_servo_gain', 'steering_angle_to_servo_offset']}
    vehicle = yaml.safe_load((ROOT/'trial_configs/vesc.yaml').read_text())['/**']['ros__parameters']
    if any(type(vehicle[k]) is not float or vehicle[k] != v for k, v in expected.items()):
        raise ValueError('Vehicle YAML calibration mismatch or incorrect YAML numeric type')
    return p


def checked_cap(value):
    cap = float(value)
    if not np.isfinite(cap) or not 0 < cap <= load_profile()['control']['max_speed_cap_mps']:
        raise ValueError('Speed cap must be in (0, 8] m/s')
    return cap


def make_driver(cap, start_pose=None, backend=None, verify_native=False):
    p = verify_bundle()
    cap = checked_cap(cap)
    base = (ROOT/p['model']['sim_path']).resolve()
    sys.path.insert(0, str(base))
    module = importlib.import_module('racing.car_driver')
    if Path(module.__file__).resolve() != base/'racing/car_driver.py':
        raise ValueError('A different racing package contaminated this Python environment')
    options = dict(p['driver'])
    if start_pose is not None:
        options.pop('start_s')
        options['start_pose'] = start_pose
    driver = module.CarDriver(str(base/p['model']['map']), str(base/p['model']['policy']),
                            raceline_path=str(base/p['model']['raceline']), hits=str(base/p['model']['hits']),
                            v_limit=cap, erpm_per_mps=p['vehicle']['erpm_per_mps'],
                            cmd_erpm_gain=p['vehicle']['speed_to_erpm_gain'], log=lambda _: None, **options)
    backend = localization_backend() if backend is None else backend
    if backend == 'native_wallmap':
        from native_wallmap import accelerate_driver
        accelerate_driver(driver, verify=verify_native)
    elif backend != 'numpy' or verify_native:
        raise ValueError('Invalid localization execution/verification selection')
    driver._localization_backend = backend
    return driver


def start_pose():
    p = load_profile()
    line = np.loadtxt(ROOT/p['model']['sim_path']/p['model']['raceline'], delimiter=';')
    i = int(np.argmin(abs(line[:, 0]-p['driver']['start_s'])))
    return line[i, 1:4].tolist()
