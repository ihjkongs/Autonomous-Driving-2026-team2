"""Race supervisor regressions: hardware errors, stale checks, recording and exit."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import race
import k9_profile


def test_usb_missing_and_missing_udev_are_distinct(tmp_path):
    with pytest.raises(RuntimeError, match='USB 장치 없음'):
        race.vesc_check(tmp_path/'sensors/vesc', tmp_path)
    (tmp_path/'ttyACM0').touch()
    with pytest.raises(RuntimeError, match='USB는 보이지만'):
        race.vesc_check(tmp_path/'sensors/vesc', tmp_path)


def test_wrong_port_type_and_permissions_are_rejected(tmp_path, monkeypatch):
    port = tmp_path/'vesc'
    port.touch()
    with pytest.raises(RuntimeError, match='직렬 장치가 아닙니다'):
        race.vesc_check(port)
    port.unlink()
    port.symlink_to('/dev/null')
    assert race.vesc_check(port) == '/dev/null'
    monkeypatch.setattr(os, 'access', lambda *a: False)
    with pytest.raises(RuntimeError, match='접근 권한 없음'):
        race.vesc_check(port)


def test_stopped_conflicts_are_not_mistaken_for_exited_jobs(tmp_path):
    for pid, name, state in [(1, 'agent_node', 'T'), (2, 'vesc_driver_node', 'S'), (3, 'agent_node', 'Z')]:
        folder = tmp_path/str(pid)
        folder.mkdir()
        (folder/'cmdline').write_bytes(('/project/'+name+'\0--ros-args\0').encode())
        (folder/'status').write_text('State:\t'+state+'\n')
    assert sorted((p['pid'], p['state']) for p in race.conflicts(tmp_path)) == [(1, 'T'), (2, 'S')]


def test_fixed_reference_launch_parameters():
    cmd = race.launch_command()
    for value in ('agent_device:=cpu', 'speed_limit:=8.0', 'max_acceleration:=4.0',
                  'max_deceleration:=7.0', 'enable_speed_limiter:=true',
                  'keyboard_control:=true', 'left_turn_assist:=false', 'dry_run:=false'):
        assert value in cmd
    assert any('driving_policy_99d_K9_A7_0039m_off.ts' in arg for arg in cmd)
    assert all('smooth' not in arg and 'G3' not in arg for arg in cmd)


def test_d8_launch_changes_only_deceleration():
    reference, trial = race.launch_command(), race.launch_command(8.)
    assert [(a, b) for a, b in zip(reference, trial) if a != b] == [('max_deceleration:=7.0', 'max_deceleration:=8.0')]


def test_d8_agent_check_is_explicit_and_reference_stays_7():
    import yaml
    params = yaml.safe_load((race.TRIAL/'configs/agent.yaml').read_text())['agent_node']['ros__parameters']
    params.update(policy_file=str(k9_profile.POLICY), speed_limit=8., dry_run=False, max_deceleration=8.)
    with pytest.raises(ValueError, match='max_deceleration'):
        k9_profile.check_agent(params, 8.)
    k9_profile.check_agent(params, 8., max_deceleration=8.)
    params['max_acceleration'] = 5.
    with pytest.raises(ValueError, match='max_acceleration'):
        k9_profile.check_agent(params, 8., max_deceleration=8.)


def test_driver_death_detected_even_if_ros2_launch_stays_alive(tmp_path):
    log = tmp_path/'launch.log'
    log.write_text('[vesc_driver_node-4] Connected to VESC\n')
    assert race.failed_node(log) is None
    log.write_text('[ERROR] [vesc_driver_node-4]: process has died [pid 123, exit code 1]\n')
    assert race.failed_node(log) == 'vesc_driver_node-4'


@pytest.mark.parametrize('sig', [signal.SIGTSTP, signal.SIGHUP, signal.SIGTERM])
def test_supervisor_interrupt_signals_trigger_cleanup_instead_of_suspension(monkeypatch, sig):
    def interrupted_start(**kwargs):
        os.kill(os.getpid(), sig)
        pytest.fail('Stop signal was ignored')
    monkeypatch.setattr(race, 'start', interrupted_start)
    monkeypatch.setattr(sys, 'argv', ['race.py', 'start'])
    assert race.main() == 130


@pytest.mark.parametrize('mutation', ['ready', 'stale', 'old_boot', 'duplicate'])
def test_keyboard_requires_live_ready_session_and_single_keyboard(tmp_path, monkeypatch, mutation):
    monkeypatch.setattr(race, 'LOCAL', tmp_path)
    monkeypatch.setattr(race, 'boot_id', lambda: 'current')
    state = dict(pid=os.getpid(), boot_id='current', ready=True, updated_unix=time.time())
    if mutation == 'ready': state['ready'] = False
    if mutation == 'stale': state['updated_unix'] -= 10
    if mutation == 'old_boot': state['boot_id'] = 'old'
    race.save(tmp_path/'race_session.json', state)
    monkeypatch.setattr(race, 'conflicts', lambda: [{'command': '/a/agent_keyboard'}] if mutation == 'duplicate' else [])
    with pytest.raises(RuntimeError):
        race.key()


@pytest.mark.parametrize('mutation', ['same', 'boot', 'runtime', 'failed', 'expired', 'cap', 'device'])
def test_check_cache_is_limited_to_current_boot_runtime_and_profile(tmp_path, monkeypatch, mutation):
    monkeypatch.setattr(race, 'LOCAL', tmp_path)
    monkeypatch.setattr(race, 'boot_id', lambda: 'current-boot')
    monkeypatch.setattr(k9_profile, 'runtime_digest', lambda: 'current-runtime')
    key = dict(boot_id='current-boot', runtime_digest='current-runtime',
               interpreter=str(race.PYTHON.resolve()), policy_sha256=k9_profile.POLICY_SHA)
    report = dict(passed=True, runtime_digest='current-runtime', requested_device='cpu',
                  selected_device='cpu', policy_sha256=k9_profile.POLICY_SHA,
                  cap_mps=8., created_unix=time.time(), timing={'p95_ms': 12.})
    if mutation == 'boot': key['boot_id'] = 'old-boot'
    if mutation == 'runtime': key['runtime_digest'] = 'old-runtime'
    if mutation == 'failed': report['passed'] = False
    if mutation == 'expired': report['created_unix'] = 1
    if mutation == 'cap': report['cap_mps'] = 6.
    if mutation == 'device': report['requested_device'] = 'cuda:0'
    race.save(tmp_path/'race_check_cache.json', key)
    race.save(tmp_path/'race_preflight_8_cpu.json', report)
    calls = []
    def fake_check(args, **kwargs):
        calls.append(args)
        race.save(tmp_path/'race_preflight_8_cpu.json', dict(report, passed=True, timing={'p95_ms': 12.}))
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(subprocess, 'run', fake_check)
    race.preflight()
    assert len(calls) == (0 if mutation == 'same' else 1)


def test_failed_preflight_cannot_start_a_launch(tmp_path, monkeypatch):
    monkeypatch.setattr(race, 'LOCAL', tmp_path)
    monkeypatch.setattr(k9_profile, 'runtime_digest', lambda: 'current')
    def failed_check(args, **kwargs):
        race.save(tmp_path/'race_preflight_8_cpu.json', {'passed': False, 'failure': 'timing p95 exceeded'})
        return SimpleNamespace(returncode=1)
    monkeypatch.setattr(subprocess, 'run', failed_check)
    with pytest.raises(RuntimeError, match='timing p95 exceeded'):
        race.preflight()
    assert not (tmp_path/'race_check_cache.json').exists()


def test_suspended_process_group_can_exit_without_kill9():
    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'],
                             start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(.1)
        os.killpg(child.pid, signal.SIGSTOP)
        before = time.monotonic()
        race.terminate_group(child)
        assert child.poll() is not None
        assert time.monotonic()-before < 3
    finally:
        if child.poll() is None:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()


@pytest.mark.parametrize('failure', [False, True])
@pytest.mark.parametrize('stop_error', [False, True])
@pytest.mark.parametrize('speed,acceleration,deceleration', [(8.,4.,7.), (8.,4.,8.), (8.,3.,8.), (6.,2.5,6.5)])
def test_start_without_recording_and_finalize_launch(tmp_path, monkeypatch, failure, stop_error, speed, acceleration, deceleration):
    home = tmp_path/'home'
    home.mkdir()
    local = tmp_path/'local'
    monkeypatch.setattr(race, 'LOCAL', local)
    monkeypatch.setattr(Path, 'home', lambda: home)
    monkeypatch.setattr(race, 'vesc_check', lambda: '/dev/ttyACM0')
    monkeypatch.setattr(race, 'conflicts', lambda: [])
    monkeypatch.setattr(race, 'environment_check', lambda: None)
    monkeypatch.setattr(race, 'PYTHON', Path(sys.executable))
    receipt = tmp_path/'receipt.json'
    race.save(receipt, dict(policy_sha256=k9_profile.POLICY_SHA, runtime_digest='frozen-runtime'))
    monkeypatch.setattr(race, 'preflight', lambda *args: receipt)
    monkeypatch.setattr(subprocess, 'run', lambda *a, **k: SimpleNamespace(stdout='read-only evidence'))
    children = []
    def spawn(args, **kwargs):
        assert args[:2] == ['ros2', 'launch']
        assert 'max_deceleration:='+str(deceleration) in args
        assert 'max_acceleration:='+str(acceleration) in args
        assert 'speed_limit:='+str(speed) in args
        child = SimpleNamespace(pid=100, poll=lambda: 1 if failure else None)
        children.append(child)
        return child
    monkeypatch.setattr(subprocess, 'Popen', spawn)
    stopped = []
    monkeypatch.setattr(race, 'terminate_group', lambda child: stopped.append(child))
    class FakeMonitor:
        actual = {name: {} for name in ('/agent_node', '/ackermann_to_vesc_node', '/vesc_to_odom_node', '/vesc_driver_node')}
        voltage = 16.
        counts = {'/scan': 10}
        stop_calls = 0
        def get_parameters_once(self): pass
        def health(self, ready=False): return []
        def endpoints_ready(self): return True
        def stop(self):
            self.stop_calls += 1
            if stop_error:
                raise RuntimeError('ROS context closed')
        def destroy_node(self): pass
    node = FakeMonitor()
    spins = []
    def spin(*args, **kwargs):
        spins.append(1)
        if len(spins) == 10 and not failure:
            raise KeyboardInterrupt
    monkeypatch.setattr(race, 'monitor_type', lambda: (
        SimpleNamespace(init=lambda: None, spin_once=spin, ok=lambda: True, shutdown=lambda: None), lambda *profile: node))
    if failure:
        with pytest.raises(RuntimeError, match='주행 런치 종료'):
            race.start(deceleration, speed, acceleration)
    else:
        race.start(deceleration, speed, acceleration)
    assert len(children) == 1 and [c.pid for c in stopped] == [100]
    assert not list(home.glob('drive_k9_*'))
    state = json.loads((local/'race_session.json').read_text())
    assert state['ready'] is False
    assert state['deceleration_mps2'] == deceleration
    assert state['acceleration_mps2'] == acceleration
    assert state['cap_mps'] == speed
    assert Path(state['settings'], 'runtime.json').is_file()
    assert node.stop_calls == (1 if stop_error else 3)
