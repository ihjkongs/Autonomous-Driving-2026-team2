import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from types import ModuleType
import pytest
from trial_profile import ROOT


def test_help_is_available_without_ros_and_ignores_the_old_workspace():
    env = dict(os.environ, PYTHONPATH='/old/project', AMENT_PREFIX_PATH='/old/install',
               COLCON_PREFIX_PATH='/old/install', VIRTUAL_ENV='/old/venv')
    p = subprocess.run(['bash', str(ROOT/'trial_tools/trial.sh'), 'help'], env=env,
                       text=True, capture_output=True, check=True)
    assert 'dry-run never publishes /drive' in p.stdout
    assert not p.stderr


def test_colcon_console_entry_uses_trial_python_and_propagates_failure(monkeypatch):
    core, command = ModuleType('colcon_core'), ModuleType('colcon_core.command')
    seen = []
    def main():
        seen.append(sys.argv.copy())
        return 7
    command.main = main
    monkeypatch.setitem(sys.modules, 'colcon_core', core)
    monkeypatch.setitem(sys.modules, 'colcon_core.command', command)
    monkeypatch.setattr(sys, 'argv', ['script', 'build', '--symlink-install'])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(ROOT/'trial_tools/build_workspace.py'), run_name='__main__')
    assert exc.value.code == 7
    assert seen == [['colcon', 'build', '--symlink-install']]


def test_guard_and_policy_are_different_processes_and_upstream_is_not_launched():
    text = (ROOT/'ros2_ws/src/external_racing_trial/launch/trial_launch.py').read_text()
    assert "executable='trial_policy'" in text and "executable='trial_guard'" in text
    assert "executable='race_node'" not in text and "executable='agent_node'" not in text
