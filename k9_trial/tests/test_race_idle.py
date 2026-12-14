"""Frozen K9's idle contract and readiness must agree before L and after S."""
import ast
from pathlib import Path
import sys
import time
from types import ModuleType, SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import race


def test_real_k9_callback_does_not_infer_before_L_or_after_S():
    source = race.ROOT/'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py'
    tree = ast.parse(source.read_text())
    original = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'AgentNode')
    methods = [m for m in original.body if isinstance(m, ast.FunctionDef)
               and m.name in ('keyboard_ready', 'scan_callback', 'control_callback')]
    cls = ast.ClassDef(name='FrozenGate', bases=[], keywords=[], body=methods, decorator_list=[])
    module = ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[]))
    scope = {'time': time}
    exec(compile(module, str(source), 'exec'), scope)
    node = scope['FrozenGate']()
    node.params = dict(keyboard_control=True, keyboard_timeout=.5)
    node.keyboard_enabled = False
    node.last_keyboard = None
    stops = []
    node.stop = lambda: stops.append('zero')
    node.get_logger = lambda: SimpleNamespace(info=lambda *a: None)
    node.scan_callback(object())
    assert stops == ['zero']
    node.control_callback(SimpleNamespace(data='start'))
    assert node.keyboard_ready(time.monotonic()) is True
    node.control_callback(SimpleNamespace(data='stop'))
    node.scan_callback(object())
    assert node.keyboard_enabled is False
    assert stops[-1] == 'zero'


def make_monitor(monkeypatch, **profile):
    class Node:
        def __init__(self, name):
            self.subscribed = []
            self.subscription_depths = []
        def create_publisher(self, *args):
            return SimpleNamespace(publish=lambda *a: None)
        def create_subscription(self, kind, topic, callback, qos):
            self.subscribed.append(topic)
            self.subscription_depths.append(qos.depth)
            return callback
        def create_client(self, *args):
            return object()
        def get_clock(self):
            return SimpleNamespace(now=lambda: SimpleNamespace(nanoseconds=100_000_000_000))
        def count_publishers(self, topic):
            return 1
    exports = {
        'rclpy': {}, 'rclpy.node': {'Node': Node},
        'rclpy.qos': {'qos_profile_sensor_data': SimpleNamespace(reliability=2, durability=2),
                      'QoSProfile': lambda **kwargs: SimpleNamespace(**kwargs)},
        'sensor_msgs': {}, 'sensor_msgs.msg': {'LaserScan': object},
        'vesc_msgs': {}, 'vesc_msgs.msg': {'VescStateStamped': object},
        'ackermann_msgs': {}, 'ackermann_msgs.msg': {'AckermannDriveStamped': object},
        'std_msgs': {}, 'std_msgs.msg': {'String': object},
        'rcl_interfaces': {}, 'rcl_interfaces.srv': {'GetParameters': object},
    }
    for name, values in exports.items():
        module = ModuleType(name)
        module.__dict__.update(values)
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.setattr(race, 'PORT', Path('/dev/null'))
    _, Monitor = race.monitor_type()
    return Monitor(**profile)


@pytest.mark.parametrize('phase', ['before_L', 'after_S'])
def test_monitor_ready_with_zero_commands_and_no_prediction_or_recorder(monkeypatch, phase):
    node = make_monitor(monkeypatch)
    header = SimpleNamespace(stamp=SimpleNamespace(sec=100, nanosec=0))
    for _ in range(4):
        node.scan(SimpleNamespace(header=header, ranges=[1.]*1081))
        node.core(SimpleNamespace(header=header, state=SimpleNamespace(voltage_input=16., fault_code=0)))
        node.drive(SimpleNamespace(header=header, drive=SimpleNamespace(speed=0.)))
    assert '/agent/prediction' not in node.subscribed
    assert node.health(ready=phase == 'after_S') == []
    assert node.endpoints_ready() is True


def test_delayed_startup_zero_command_does_not_latch_failure(monkeypatch):
    node = make_monitor(monkeypatch)
    stale = SimpleNamespace(header=SimpleNamespace(stamp=SimpleNamespace(sec=99, nanosec=754_000_000)),
                            drive=SimpleNamespace(speed=0.))
    node.drive(stale)
    assert node.issue is None
    assert '/drive' not in node.received
    assert node.discarded_stale['/drive'] == 1
    header = SimpleNamespace(stamp=SimpleNamespace(sec=100, nanosec=0))
    for _ in range(4):
        node.scan(SimpleNamespace(header=header, ranges=[1.]*1081))
        node.core(SimpleNamespace(header=header, state=SimpleNamespace(voltage_input=16., fault_code=0)))
        node.drive(SimpleNamespace(header=header, drive=SimpleNamespace(speed=0.)))
    assert node.health(ready=True) == []
    assert node.subscription_depths == [1, 1, 1]


def test_stale_commands_cannot_keep_watchdog_alive(monkeypatch):
    node = make_monitor(monkeypatch)
    monkeypatch.setattr(race.time, 'monotonic', lambda: 0.)
    fresh = SimpleNamespace(header=SimpleNamespace(stamp=SimpleNamespace(sec=100, nanosec=0)))
    for _ in range(4):
        node.drive(fresh)
    monkeypatch.setattr(race.time, 'monotonic', lambda: .246)
    node.received.update({'/scan': .246, '/sensors/core': .246})
    node.counts.update({'/scan': 4, '/sensors/core': 4})
    stale = SimpleNamespace(header=SimpleNamespace(stamp=SimpleNamespace(sec=99, nanosec=754_000_000)))
    node.drive(stale)
    assert node.received['/drive'] == 0.
    with pytest.raises(RuntimeError, match='/drive'):
        node.health(ready=True)


def test_vesc_fault_still_stops_monitor(monkeypatch):
    node = make_monitor(monkeypatch)
    node.core(SimpleNamespace(header=SimpleNamespace(stamp=SimpleNamespace(sec=100, nanosec=0)),
                             state=SimpleNamespace(voltage_input=16., fault_code=3)))
    with pytest.raises(RuntimeError, match='VESC fault_code=3'):
        node.health()


def test_queued_fresh_topics_drained_before_watchdog_check(monkeypatch):
    node = make_monitor(monkeypatch)
    node.received = {'/scan': 0., '/drive': 0., '/sensors/core': 0.}
    node.counts = {'/scan': 4, '/drive': 4, '/sensors/core': 4}
    monkeypatch.setattr(race.time, 'monotonic', lambda: .246)
    header = SimpleNamespace(stamp=SimpleNamespace(sec=100, nanosec=0))
    queued = [lambda: node.scan(SimpleNamespace(header=header, ranges=[1.]*1081)),
              lambda: node.drive(SimpleNamespace(header=header)),
              lambda: node.core(SimpleNamespace(header=header, state=SimpleNamespace(voltage_input=16., fault_code=0)))]
    def spin_once(node, timeout_sec):
        if queued:
            queued.pop(0)()
    with pytest.raises(RuntimeError):
        node.health(ready=True)
    race.spin_latest(SimpleNamespace(spin_once=spin_once), node)
    assert node.health(ready=True) == []


@pytest.mark.parametrize('speed,acceleration,deceleration', [(8.,4.,7.), (8.,4.,8.), (8.,3.,8.), (6.,2.5,6.5)])
def test_record_is_separate_and_uses_current_settings(tmp_path, monkeypatch, speed, acceleration, deceleration):
    source = tmp_path/'session'
    source.mkdir()
    (source/'vesc.yaml').write_text('speed_to_erpm_gain: 3350.0\n')
    state = dict(settings=str(source), ready=True, policy_sha256='frozen', deceleration_mps2=deceleration,
                 cap_mps=speed, acceleration_mps2=acceleration,
                 actual_parameters={'/agent_node': {'max_deceleration': deceleration, 'max_acceleration': acceleration, 'speed_limit': speed}})
    monkeypatch.setattr(race, 'live_session', lambda: state)
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    commands = []
    monkeypatch.setattr(race.os, 'execvp', lambda executable, args: commands.append(args))
    race.record()
    assert len(commands) == 1 and commands[0][:3] == ['ros2', 'bag', 'record']
    settings = next(tmp_path.glob('drive_k9_*_settings'))
    assert 'limit%s_a%s_d%s_cpu_'%(race.number_label(speed), race.number_label(acceleration), race.number_label(deceleration)) in settings.name
    assert (settings/'vesc.yaml').read_bytes() == (source/'vesc.yaml').read_bytes()
    assert '/scan' in commands[0] and '/agent/prediction' in commands[0]
