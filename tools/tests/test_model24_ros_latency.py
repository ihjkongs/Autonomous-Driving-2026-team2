"""Verify bag parsing, latency joins and fail-closed publisher instrumentation.

ROS transport is not available in this laptop environment. The original Git
agent callbacks are exercised with ROS stubs; this is not a Foxy transport test.
"""
import hashlib
import importlib.util
from pathlib import Path
import sqlite3
import sys
import types
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('ros_latency_audit', ROOT / 'tools/audit_model24_ros_latency.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_bag_window_uses_bag_origin_and_leaves_database_unchanged(tmp_path):
    file = tmp_path / 'recording.db3'
    db = sqlite3.connect(str(file))
    db.executescript('CREATE TABLE topics(id INTEGER,name TEXT,type TEXT,serialization_format TEXT);'
                     'CREATE TABLE messages(timestamp INTEGER,topic_id INTEGER,data BLOB);')
    db.execute('INSERT INTO topics VALUES(1,?,?,?)', ('/scan', 'sensor_msgs/msg/LaserScan', 'cdr'))
    db.execute('INSERT INTO topics VALUES(2,?,?,?)', ('/rosout', 'rcl_interfaces/msg/Log', 'cdr'))
    origin = 100000000000
    db.execute('INSERT INTO messages VALUES(?,?,?)', (origin, 2, b'origin'))
    for i in range(100):
        db.execute('INSERT INTO messages VALUES(?,?,?)', (origin + 1000000000 + i * 25000000, 1, b'scan' + bytes([i])))
    db.commit()
    db.close()
    before = hashlib.sha256(file.read_bytes()).hexdigest()
    scans, provenance = audit.bag_scans(tmp_path, 1.5, 1.1)
    assert len(scans) == 44 and scans[0] == (0, b'scan' + bytes([20]))
    assert scans[-1][0] == 1075000000
    assert provenance['selected_input_sha256'] == audit.bag_scans(file, 1.5, 1.1)[1]['selected_input_sha256']
    assert hashlib.sha256(file.read_bytes()).hexdigest() == before


def test_distribution_interpolates_and_missing_values_are_explicit():
    assert audit.distribution([]) is None
    assert audit.distribution([4, 1, 3, 2])['median'] == 2.5
    assert audit.distribution([4, 1, 3, 2])['p95'] == pytest.approx(3.85)


def test_join_excludes_startup_reports_losses_and_counts_newer_inputs():
    sent, samples, observed = [], [], {}
    for i in range(12):
        key, start = 10**12 + i, 10**9 + i * 25000000
        sent.append(dict(index=i, stamp_ns=key, publish_ns=start, target_ns=start))
        sample = dict(stamp_ns=key, callback_entry_ns=start + 2000000,
                      callback_exit_ns=start + 22000000,
                      preprocess_start_ns=start + 2000000, preprocess_end_ns=start + 3000000,
                      predict_start_ns=start + 3000000, predict_end_ns=start + 18000000)
        observed[str(key)] = dict(scan_receive_ns=start + 100000)
        if i != 9:
            sample['preview_publish_end_ns'] = start + (60000000 if i == 8 else 20000000)
            observed[str(key)]['preview_receive_ns'] = sample['preview_publish_end_ns'] + 1000000
        samples.append(sample)
    summary = audit.summarize(dict(sent=sent, observed=observed), dict(samples=samples))
    assert summary['matched_callbacks_after_exclusion'] == 4
    assert summary['callbacks_without_matching_command_after_exclusion'] == 1
    assert summary['unobserved_command_count'] == 1
    assert summary['stages']['predict_ms']['median'] == 15.
    assert summary['stages']['preprocess_ms']['median'] == 1.
    assert summary['stages']['newer_scans_at_command']['maximum'] == 2.
    assert summary['stages']['observer_scan_to_command_ms']['count'] == 3


@pytest.fixture
def ros_stubs(monkeypatch):
    previous_helpers = {key: value for key, value in sys.modules.items()
                        if key.startswith(('f1tenth_stack', '_audit_agent_'))}
    overrides = dict(project_root=str(ROOT), policy_file=str(ROOT / audit.POLICY),
        dry_run=True, keyboard_control=False, enable_speed_limiter=False, speed_limit=2.,
        device='cpu', scan_topic=audit.TOPICS['input_scan'],
        prediction_topic=audit.TOPICS['prediction'], command_preview_topic=audit.TOPICS['preview'],
        nominal_command_topic=audit.TOPICS['nominal'], compensated_candidate_topic=audit.TOPICS['candidate'],
        drive_topic=audit.PREFIX + 'drive_disabled')
    for name in ('rclpy', 'rclpy.node', 'rclpy.qos', 'sensor_msgs', 'sensor_msgs.msg',
                 'ackermann_msgs', 'ackermann_msgs.msg', 'std_msgs', 'std_msgs.msg'):
        monkeypatch.setitem(sys.modules, name, types.ModuleType(name))

    class Publisher:
        def __init__(self): self.messages = []
        def publish(self, message): self.messages.append(message)

    class Message:
        def __init__(self):
            self.header = NS(stamp=NS(sec=0, nanosec=0), frame_id='laser')
            self.drive = NS(speed=0., steering_angle=0.)

    class Node:
        def __init__(self, name):
            self.parameters, self.publishers = {}, {}
            # Real rclpy may create this publisher during Node construction.
            self.parameter_events = self.create_publisher(object, '/parameter_events', 1)
        def declare_parameter(self, key, value): self.parameters[key] = value
        def get_parameter(self, key): return NS(value=overrides.get(key, self.parameters[key]))
        def create_publisher(self, kind, topic, depth, **kwargs):
            self.publishers[topic] = Publisher()
            return self.publishers[topic]
        def create_subscription(self, *args): pass
        def create_timer(self, *args): pass
        def get_clock(self): return NS(now=lambda: NS(nanoseconds=0, to_msg=lambda: Message().header.stamp))
        def get_logger(self): return NS(info=lambda message: None, error=lambda message: None)

    class Runtime:
        metadata = dict(format='f1tenth-recurrent-lidar-v2', obs_dim=4320)
        recurrent = True
        startup_stats = dict(calls=12, last_window_max_ms=1., accepted_max_ms=50.)
        def __init__(self, *args): self.commands = []
        def predict(self, observation, now): return .2, 3.
        def record_command(self, *command): self.commands.append(command)
        def reset(self): pass

    sys.modules['rclpy.node'].Node = Node
    sys.modules['rclpy.qos'].qos_profile_sensor_data = object()
    sys.modules['sensor_msgs.msg'].LaserScan = object
    sys.modules['ackermann_msgs.msg'].AckermannDriveStamped = Message
    sys.modules['std_msgs.msg'].String = lambda: NS(data='')
    package = types.ModuleType('f1tenth_stack')
    package.__path__ = [str(ROOT / audit.PACKAGE)]
    monkeypatch.setitem(sys.modules, 'f1tenth_stack', package)
    try:
        yield Runtime, Message, overrides
    finally:
        for key in list(sys.modules):
            if key.startswith(('f1tenth_stack', '_audit_agent_')):
                sys.modules.pop(key, None)
        sys.modules.update(previous_helpers)


@pytest.mark.parametrize('revision', ['502b628', '7f5ce87'])
def test_original_git_callbacks_preserve_outputs_and_cannot_create_drive_publisher(ros_stubs, revision):
    runtime, Message, overrides = ros_stubs
    for name in ('policy_input', 'speed_limiter', 'left_turn_assist',
                 'response_compensation', 'standalone_policy'):
        audit.git_module(ROOT, revision, name)
    module = audit.git_module(ROOT, revision, 'agent_node')
    module.StandalonePolicy = runtime
    original = module.AgentNode()
    instrumented = audit.instrument_agent(module.AgentNode)()
    scan = NS(ranges=[5.] * 1081, angle_min=-2.35619449, angle_increment=4.71238898 / 1080,
              range_min=.02, range_max=30., header=Message().header)
    original.scan_callback(scan)
    instrumented.scan_callback(scan)
    for key in ('prediction', 'preview', 'nominal', 'candidate'):
        before = original.publishers[audit.TOPICS[key]].messages[-1].drive
        after = instrumented.publishers[audit.TOPICS[key]].messages[-1].drive
        assert (after.steering_angle, after.speed) == (before.steering_angle, before.speed)
    assert instrumented.policy_runtime.commands[-1] == (.2, 2.)
    assert instrumented.drive_pub is None
    assert instrumented.audit_samples[0]['preview_command'] == [.2, 2.]
    assert 'predict_end_ns' in instrumented.audit_samples[0]
    assert 'preprocess_end_ns' in instrumented.audit_samples[0]
    for topic in ('/drive', '/ackermann_cmd', '/commands/motor/speed', audit.PREFIX + 'drive_disabled'):
        with pytest.raises(RuntimeError, match='Publisher blocked'):
            instrumented.create_publisher(Message, topic, 1)
        assert topic not in instrumented.publishers
    # A mistaken dry_run override fails before any vehicle command publisher exists.
    overrides['dry_run'] = False
    with pytest.raises(RuntimeError, match='Publisher blocked'):
        audit.instrument_agent(module.AgentNode)()


@pytest.mark.parametrize('revision', ['502b628', '7f5ce87'])
def test_instrumentation_preserves_real_policy_sequence_with_fixed_clock(ros_stubs, revision):
    import numpy as np
    _, Message, overrides = ros_stubs
    overrides['speed_limit'] = 6.
    for name in ('policy_input', 'speed_limiter', 'left_turn_assist',
                 'response_compensation', 'standalone_policy'):
        audit.git_module(ROOT, revision, name)
    module = audit.git_module(ROOT, revision, 'agent_node')
    clock = [10.]
    module.time = NS(monotonic=lambda: clock[0])
    original = module.AgentNode()
    instrumented = audit.instrument_agent(module.AgentNode)()
    fixture = np.load((ROOT / audit.POLICY).parent / 'preflight_exit_scans.npz')['scans'][:24]
    for i, values in enumerate(fixture):
        clock[0] = 10. + i * .025
        scan = NS(ranges=values.tolist(), angle_min=-2.35, angle_increment=4.7 / 1079,
                  range_min=.0, range_max=30., header=Message().header)
        original.scan_callback(scan)
        instrumented.scan_callback(scan)
        for key in ('prediction', 'preview'):
            before = original.publishers[audit.TOPICS[key]].messages[-1].drive
            after = instrumented.publishers[audit.TOPICS[key]].messages[-1].drive
            assert (after.steering_angle, after.speed) == (before.steering_angle, before.speed)
    assert original.scan_count == instrumented.scan_count == 24
