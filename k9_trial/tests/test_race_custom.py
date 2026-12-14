"""Requested custom limits must survive CLI, validation, launch and snapshots."""
import json
from pathlib import Path
import subprocess
import sys

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import race
import k9_profile
from test_race_idle import make_monitor


def test_custom_cli_and_legacy_defaults():
    args = race.parse_args(['start', '--speed', '8', '--accel', '3', '--decel', '8'])
    assert (args.speed, args.accel, args.decel) == (8., 3., 8.)
    default = race.parse_args(['start'])
    assert (default.speed, default.accel, default.decel) == (8., 4., 7.)
    assert race.parse_args(['start-d8']).decel == 8.


@pytest.mark.parametrize('option,value', [('--speed','9'), ('--speed','0'), ('--speed','nan'),
    ('--accel','0'), ('--accel','-1'), ('--accel','inf'), ('--decel','0'), ('--decel','nan')])
def test_invalid_custom_values_rejected_before_launch(option, value):
    with pytest.raises(SystemExit):
        race.parse_args(['start', option, value])


def test_record_does_not_accept_a_different_profile_label():
    with pytest.raises(SystemExit):
        race.parse_args(['record', '--accel', '3'])


@pytest.mark.parametrize('speed,acceleration,deceleration', [(8.,3.,8.), (6.,2.5,6.5)])
def test_monitor_and_checker_use_same_requested_limits(monkeypatch, speed, acceleration, deceleration):
    node = make_monitor(monkeypatch, speed=speed, acceleration=acceleration, deceleration=deceleration)
    params = node.expected['/agent_node']
    assert (params['speed_limit'], params['max_acceleration'], params['max_deceleration']) == (speed, acceleration, deceleration)
    k9_profile.check_agent(params, speed, max_acceleration=acceleration, max_deceleration=deceleration)
    params['max_acceleration'] += 1.
    with pytest.raises(ValueError, match='max_acceleration'):
        k9_profile.check_agent(params, speed, max_acceleration=acceleration, max_deceleration=deceleration)


def test_real_shell_wrapper_forwards_all_custom_arguments(tmp_path):
    root = tmp_path/'workspace'
    (root/'k9_trial/tools').mkdir(parents=True)
    (root/'install').mkdir()
    (root/'install/setup.bash').write_text('')
    setup = tmp_path/'ros_setup.bash'
    setup.write_text('')
    script = (race.TRIAL/'race.sh').read_text().replace('/opt/ros/foxy/setup.bash', str(setup))
    wrapper = root/'k9_trial/race.sh'
    wrapper.write_text(script)
    # Only this spy executes; no ROS or motor code is imported.
    (root/'k9_trial/tools/race.py').write_text('import json,sys; print(json.dumps(sys.argv[1:]))\n')
    args = ['start', '--speed', '6', '--accel', '2.5', '--decel', '6.5']
    result = subprocess.run(['bash', str(wrapper)]+args, check=True, capture_output=True, text=True)
    assert json.loads(result.stdout) == args


def test_rate_changes_preserve_reference_vehicle_calibration():
    cfg = yaml.safe_load((race.TRIAL/'configs/vesc.yaml').read_text())['/**']['ros__parameters']
    k9_profile.check_vehicle(cfg)
    assert cfg['speed_to_erpm_gain'] == 3350.
