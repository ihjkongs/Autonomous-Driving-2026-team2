"""The field trial is separate, immutable and delivered without report-data imports."""
import json
from pathlib import Path
import subprocess
import sys

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools'))
import model26_jturn_profile as profile
import driving_model_registry as registry


def test_trial_preserves_reference_and_calibration_but_selects_distinct_artifact():
    trial=profile.resolve(); reference=registry.resolve(26)
    assert trial['parent_policy_sha256']==reference['policy_sha256']
    assert trial['policy_relative']!=reference['policy_relative']
    assert trial['vehicle_config_relative']==reference['vehicle_config_relative']
    assert not trial['physical_vehicle_validated']
    config=yaml.safe_load((ROOT/trial['agent_config_relative']).read_text())['agent_node']['ros__parameters']
    assert config['policy_file']==trial['policy_relative']
    assert config['keyboard_control'] and config['dry_run']
    assert not config['enable_speed_limiter'] and not config['left_turn_assist']
    assert config['response_compensation_file']=='' and config['speed_limit']==8.


def test_modified_trial_configuration_is_rejected(tmp_path, monkeypatch):
    original=profile.resolve()
    # Copy only what verification needs; a changed local agent file cannot be mislabeled.
    for key in ('policy','agent_config','vehicle_config','preflight_fixture','parent_policy'):
        relative=original[key+'_relative']
        file=tmp_path/relative; file.parent.mkdir(parents=True,exist_ok=True)
        file.write_bytes((ROOT/relative).read_bytes())
    manifest=tmp_path/'deployment.json'; manifest.write_text(json.dumps(original))
    monkeypatch.setattr(profile,'ROOT',tmp_path); monkeypatch.setattr(profile,'MANIFEST',manifest)
    assert profile.resolve()['profile']=='model26_jturn'
    (tmp_path/original['agent_config_relative']).write_text('changed')
    with pytest.raises(ValueError,match='agent_config'):
        profile.resolve()


def test_helper_lists_only_trial_bags_and_keeps_settings_together(tmp_path):
    bag=tmp_path/'drive_model26_jturn_limit8_20261208_200001'
    bag.mkdir(); (tmp_path/(bag.name+'_settings')).mkdir()
    (tmp_path/'drive_model26_reference_limit8_20261208_200002').mkdir()
    cpu_bag=tmp_path/'drive_model26_jturn_cpu_limit8_20261208_201101'
    cpu_bag.mkdir(); (tmp_path/(cpu_bag.name+'_settings')).mkdir()
    import os
    result=subprocess.run(['bash',str(ROOT/'tools/model26_jturn_test.sh'),'list'],
                          env=dict(os.environ,HOME=str(tmp_path)),capture_output=True,text=True,check=True)
    assert str(bag)+'\n' in result.stdout
    assert str(bag)+'_settings' in result.stdout
    assert 'reference' not in result.stdout
    assert str(cpu_bag)+'\n' in result.stdout


@pytest.mark.parametrize('helper', ['model26_jturn_test.sh', 'model26_test.sh'])
@pytest.mark.parametrize('action', ['check', 'drive', 'record'])
def test_selected_cpu_reaches_shared_check_launch_and_record_path(tmp_path, helper, action):
    # Exercise real wrapper argument handling; the shared helper is replaced
    # at the process boundary to avoid any ROS or hardware dependency.
    tools=tmp_path/'tools'; tools.mkdir()
    for name in [helper, 'registered_model_test.sh']:
        (tools/name).write_bytes((ROOT/'tools'/name).read_bytes())
    (tools/'model24_exit_test.sh').write_text('printf "%s\\n" "$@"\n')
    result=subprocess.run(['bash',str(tools/helper),action,'8','cpu'],
                          capture_output=True,text=True,check=True)
    assert result.stdout.splitlines()==[action,'8','cpu','torchscript']


@pytest.mark.parametrize('action',['check','drive','record'])
def test_split_helper_uses_the_same_backend_and_device_for_each_action(tmp_path,action):
    tools=tmp_path/'tools';tools.mkdir()
    for name in ['model26_jturn_fast_test.sh','model26_jturn_test.sh']:
        (tools/name).write_bytes((ROOT/'tools'/name).read_bytes())
    (tools/'model24_exit_test.sh').write_text('printf "%s\\n" "$@"\n')
    result=subprocess.run(['bash',str(tools/'model26_jturn_fast_test.sh'),action,'8'],
                          capture_output=True,text=True,check=True)
    assert result.stdout.splitlines()==[action,'8','cuda:0','split']
