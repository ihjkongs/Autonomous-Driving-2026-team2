"""Exercise the ROS boundary without pretending ROS or hardware exists locally."""
import importlib
import json
import sys
import time
from types import ModuleType, SimpleNamespace as NS
from unittest.mock import Mock
import numpy as np
import pytest
from trial_profile import ROOT, load_profile, start_pose


class Message:
    def __init__(self, **kw):
        self.header = NS(stamp=NS(sec=100, nanosec=0), frame_id='laser')
        self.drive = NS(steering_angle=0., speed=0.)
        self.pose = NS(position=NS(x=0., y=0.), orientation=NS(z=0., w=1.))
        self.__dict__.update(kw)


class FakeNode:
    live = False

    def __init__(self, name):
        self.params = dict(project_root=str(ROOT), speed_cap=3., live=self.live)
        self.publishers = {}
        self.timers = []
        self._clients = []
        self.logger = Mock()

    @property
    def clients(self):
        # rclpy.Node exposes this as a read-only property in ROS2 Foxy.
        return iter(self._clients)

    def declare_parameter(self, k, default):
        self.params.setdefault(k, default)

    def get_parameter(self, k):
        return NS(value=self.params[k])

    def create_publisher(self, cls, topic, qos):
        pub = NS(messages=[])
        pub.publish = lambda message: pub.messages.append(message)
        self.publishers[topic] = pub
        return pub

    def create_subscription(self, *a):
        return NS()

    def create_timer(self, period, fn):
        self.timers.append((period, fn))

    def get_logger(self):
        return self.logger

    def get_clock(self):
        return NS(now=lambda: NS(nanoseconds=100_000_000_000, to_msg=lambda: NS(sec=100, nanosec=0)))

    def create_client(self, *args):
        client = NS(service_is_ready=lambda: False)
        self._clients.append(client)
        return client


@pytest.fixture
def ros(monkeypatch):
    for name in ['rclpy', 'rclpy.node', 'rclpy.qos', 'std_msgs', 'std_msgs.msg', 'sensor_msgs', 'sensor_msgs.msg',
                 'vesc_msgs', 'vesc_msgs.msg', 'ackermann_msgs', 'ackermann_msgs.msg', 'geometry_msgs',
                 'geometry_msgs.msg', 'rcl_interfaces', 'rcl_interfaces.srv']:
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    sys.modules['rclpy.node'].Node = FakeNode
    sys.modules['rclpy.qos'].qos_profile_sensor_data = object()
    for module, names in {'std_msgs.msg': ['String', 'Bool'], 'sensor_msgs.msg': ['LaserScan'],
                          'vesc_msgs.msg': ['VescStateStamped'], 'ackermann_msgs.msg': ['AckermannDriveStamped'],
                          'geometry_msgs.msg': ['PoseStamped']}.items():
        for name in names:
            setattr(sys.modules[module], name, Message)
    sys.modules['rcl_interfaces.srv'].GetParameters = NS(Request=lambda: NS(names=[]))
    for name in ['external_racing_trial.guard_node', 'external_racing_trial.policy_node']:
        sys.modules.pop(name, None)
    monkeypatch.setattr(FakeNode, 'live', False)


def test_shadow_has_no_motor_command_publisher(ros):
    from external_racing_trial.guard_node import TrialGuard
    node = TrialGuard()
    node.tick()
    assert '/drive' not in node.publishers
    assert node.publishers['/external_trial/armed'].messages[-1].data is False
    assert len(list(node.clients)) == 3
    status = json.loads(node.publishers['/external_trial/status'].messages[-1].data)
    assert status['armed'] is False and status['ready'] is False
    node.gate.armed = True
    node.gate.vehicle_verified = False  # It still disarms without verified drivers.
    node.tick()
    assert not node.gate.armed
    node.stop_output()
    assert '/drive' not in node.publishers


def test_policy_only_publishes_candidates_and_rejects_bad_lidar(ros):
    from external_racing_trial.policy_node import TrialPolicy
    node = TrialPolicy()
    with np.load(ROOT/'fixtures/qualifying_real_900.npz', allow_pickle=False) as d:
        scan = Message(ranges=d['scans'][0], angle_min=float(d['amin']), angle_increment=float(d['ainc']))
    node.on_scan(scan)
    report = json.loads(node.publishers['/external_trial/candidate'].messages[-1].data)
    assert report['valid'] and report['target_speed_mps'] == 0.
    assert report['localization_ms'] >= 0.
    assert type(report['localization_twin_active']) is bool
    assert type(report['localization_challenger_active']) is bool
    assert '/drive' not in node.publishers
    scan.ranges = np.full(1081, np.nan)
    node.on_scan(scan)
    assert not json.loads(node.publishers['/external_trial/candidate'].messages[-1].data)['valid']


def test_guard_reports_core_receive_age_separately_from_source_age(ros, monkeypatch):
    from external_racing_trial.guard_node import TrialGuard
    node = TrialGuard()
    monkeypatch.setattr('external_racing_trial.guard_node.time.monotonic', lambda: 12.)
    message = Message(state=NS(speed=0., fault_code=0))
    message.header.stamp = NS(sec=99, nanosec=990_000_000)
    node.on_core(message)
    monkeypatch.setattr('external_racing_trial.guard_node.time.monotonic', lambda: 12.02)
    node.on_core(message)
    node.tick()
    status = json.loads(node.publishers['/external_trial/status'].messages[-1].data)
    assert status['vesc_receive_age_ms'] == 0.
    assert status['vesc_source_age_at_receive_ms'] == pytest.approx(10.)
    assert status['vesc_max_receive_gap_ms'] == pytest.approx(20.)


def test_live_guard_checks_receipt_and_s_stops_without_scan(ros, monkeypatch):
    import preflight
    receipt = Mock()
    monkeypatch.setattr(preflight, 'validate_receipt', receipt)
    monkeypatch.setattr(FakeNode, 'live', True)
    from external_racing_trial.guard_node import TrialGuard
    node = TrialGuard()
    assert receipt.call_count == 1
    g = node.gate
    now = time.monotonic(); x, y, yaw = start_pose()
    g.vehicle_verified = True
    for i in range(100):
        t = now-2.5+i*.025
        g.on_core(t, 0., 0, 2950.)
        p = dict(valid=True, seq=i, input_stamp=97.5+i*.025, quality=.9, x=x, y=y, yaw=yaw,
                 compute_ms=10., steering_rad=.1, command_speed_mps=2.,
                 target_speed_mps=2.*3350/2950, speed_cap_mps=3., model_enabled=True)
        g.on_candidate(p, t, p['input_stamp'])
    assert g.on_key('start1', True, now)
    node.tick()
    assert node.publishers['/drive'].messages[-1].drive.speed == 2.
    node.on_key(Message(data=json.dumps(dict(enabled=False, token='stop1', stamp=100.))))
    assert node.publishers['/drive'].messages[-1].drive.speed == 0.
    assert not g.armed


def test_guard_services_verify_exact_vehicle_types_and_values(ros):
    from external_racing_trial.guard_node import TrialGuard
    node = TrialGuard()
    for name, expected in node.queries.items():
        values = [NS(type=4, string_value=v) if isinstance(v, str) else NS(type=3, double_value=v)
                  for v in expected.values()]
        node.pending[name] = (NS(done=lambda: True, result=lambda values=values: NS(values=values)), time.monotonic())
        node._vehicle_parameter_clients[name] = NS(
            service_is_ready=lambda: True, call_async=lambda r: NS(done=lambda: False))
    node.query_vehicle()
    assert node.gate.vehicle_verified
    for name in node.queries:
        node.pending[name] = (NS(done=lambda: True, result=lambda: NS(values=[])), time.monotonic())
    node.query_vehicle()
    assert not node.gate.vehicle_verified


def test_foxy_launch_uses_concrete_boolean_and_floats(monkeypatch):
    def call(kind):
        return lambda *args, **kwargs: NS(kind=kind, args=args, kwargs=kwargs)
    for name in ['launch', 'launch.actions', 'launch.launch_description_sources', 'launch.substitutions',
                 'launch_ros', 'launch_ros.actions', 'ament_index_python', 'ament_index_python.packages']:
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    sys.modules['launch'].LaunchDescription = call('description')
    for name in ['DeclareLaunchArgument', 'IncludeLaunchDescription', 'OpaqueFunction']:
        setattr(sys.modules['launch.actions'], name, call(name))
    sys.modules['launch.launch_description_sources'].PythonLaunchDescriptionSource = call('source')
    sys.modules['launch.substitutions'].LaunchConfiguration = lambda key: NS(perform=lambda context: context[key])
    sys.modules['launch_ros.actions'].Node = call('node')
    sys.modules['ament_index_python.packages'].get_package_share_directory = lambda name: '/test/'+name
    path = ROOT/'ros2_ws/src/external_racing_trial/launch/trial_launch.py'
    spec = importlib.util.spec_from_file_location('tested_trial_launch', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    for value, expected in [('false', False), ('true', True)]:
        nodes = module.launch_nodes(dict(project_root=str(ROOT), vesc_config='vehicle', sensors_config='lidar',
                                         speed_cap='3.0', live=value))
        assert len(nodes) == 3
        for n in nodes[1:]:
            p = n.kwargs['parameters'][0]
            assert p['live'] is expected
            assert type(p['speed_cap']) is float and p['speed_cap'] == 3.
