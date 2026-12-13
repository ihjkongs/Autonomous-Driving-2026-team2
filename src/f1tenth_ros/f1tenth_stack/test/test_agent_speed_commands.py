"""Verify command routing and stop bypass using ROS stubs and a fixed actor."""
import copy
import importlib.util
import json
import pickle
import sys
import types
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest
import torch
import yaml

PACKAGE = Path(__file__).parents[1] / 'f1tenth_stack'


def test_selected_backend_is_passed_to_runner_and_stop_still_resets(runner,monkeypatch):
    AgentNode, _, _, scan = runner
    module = sys.modules[AgentNode.__module__]
    base=AgentNode.__bases__[0]; original=base.get_parameter
    overrides=dict(policy_file='/model/frozen26.ts',policy_backend='split',device='cpu',
                   enable_speed_limiter=False,speed_limit=8.)
    monkeypatch.setattr(base,'get_parameter',lambda self,key:
                        NS(value=overrides[key]) if key in overrides else original(self,key))
    class Runtime:
        metadata=dict(obs_dim=4320,format='f1tenth-recurrent-lidar-v2')
        recurrent=True
        def __init__(self,*args): self.arguments=args;self.resets=0
        def predict(self,*args): return .2,3.
        def record_command(self,*args): pass
        def reset(self): self.resets+=1
    monkeypatch.setattr(module,'StandalonePolicy',Runtime)
    node=AgentNode();node.scan_callback(scan)
    assert str(node.policy_runtime.arguments[1])=='cpu'
    assert node.policy_runtime.arguments[3]=='split'
    assert node.drive_pub.messages[-1].drive.speed==3.
    node.stop()
    assert node.drive_pub.messages[-1].drive.speed==0. and node.policy_runtime.resets>0


def test_corner_telemetry_reports_selected_trial_without_changing_command(runner, monkeypatch):
    AgentNode, _, _, scan = runner
    module = sys.modules[AgentNode.__module__]
    base = AgentNode.__bases__[0]; original = base.get_parameter
    overrides = dict(policy_file='/model/jturn.ts', enable_speed_limiter=False, speed_limit=8.)
    monkeypatch.setattr(base, 'get_parameter', lambda self, key:
                        NS(value=overrides[key]) if key in overrides else original(self, key))
    class Runtime:
        metadata = dict(obs_dim=4320, format='f1tenth-recurrent-lidar-v2',
                        experiment='model26_single_jturn_predictive_clearance')
        recurrent = True
        def __init__(self, *args): pass
        def predict(self, *args): return .2, 3.
        def record_command(self, *args): pass
        def reset(self): pass
        def corner_status(self):
            return dict(correction_active=1., steering_correction_rad=-.04,
                        route_phase_m=39., acceleration_limit_mps2=3., deceleration_limit_mps2=6.)
    monkeypatch.setattr(module, 'StandalonePolicy', Runtime)
    node = AgentNode(); node.scan_callback(scan)
    status = json.loads(node.corner_status_pub.messages[-1].data)
    assert status['correction_active'] == 1.
    assert status['steering_correction_rad'] == -.04
    assert status['scan_stamp_ns'] == 0 and status['speed_cap_mps'] == 8.
    assert node.drive_pub.messages[-1].drive.speed == 3.
    assert node.drive_pub.messages[-1].drive.steering_angle == .2


def test_optional_segment_telemetry_reports_actual_bound(runner, monkeypatch):
    AgentNode, _, _, scan = runner
    module = sys.modules[AgentNode.__module__]
    base = AgentNode.__bases__[0]; original = base.get_parameter
    def parameter(self, key):
        if key == 'policy_file': return NS(value='/model/segment.ts')
        if key == 'enable_speed_limiter': return NS(value=False)
        if key == 'speed_limit': return NS(value=8.)
        return original(self, key)
    monkeypatch.setattr(base, 'get_parameter', parameter)
    class Runtime:
        metadata = dict(obs_dim=4320, format='f1tenth-recurrent-lidar-v2',
                        acceleration_telemetry_indices=dict(acceleration_limit=305))
        recurrent = True
        def __init__(self, *args): pass
        def predict(self, *args): return .2, 3.
        def record_command(self, *args): pass
        def reset(self): pass
        def acceleration_status(self): return dict(section_id=3, acceleration_limit=6.)
    monkeypatch.setattr(module, 'StandalonePolicy', Runtime)
    node=AgentNode(); node.scan_callback(scan)
    message=json.loads(node.acceleration_status_pub.messages[-1].data)
    assert message['acceleration_limit']==6. and message['section_id']==3
    assert 'scan_stamp_ns' in message and 'speed_cap_mps' in message
    assert node.drive_pub.messages[-1].drive.speed==pytest.approx(3.)


def test_recurrent_policy_remembers_selected_capped_command(runner, monkeypatch):
    AgentNode, clock, _, scan = runner
    module = sys.modules[AgentNode.__module__]
    base = AgentNode.__bases__[0]
    original = base.get_parameter
    def parameter(self, key):
        if key == 'policy_file': return NS(value='/model/recurrent.ts')
        if key == 'enable_speed_limiter': return NS(value=False)
        if key == 'speed_limit': return NS(value=3.)
        return original(self, key)
    monkeypatch.setattr(base, 'get_parameter', parameter)
    class Runtime:
        metadata = dict(obs_dim=4320, format='f1tenth-recurrent-lidar-v2')
        recurrent = True
        def __init__(self,*args): self.commands=[]; self.resets=0
        def predict(self,*args): return .2,5.
        def record_command(self,*command): self.commands.append(command)
        def reset(self): self.resets+=1
    monkeypatch.setattr(module,'StandalonePolicy',Runtime)
    node=AgentNode();node.scan_callback(scan)
    assert node.policy_runtime.commands[-1]==pytest.approx((.2,3.))
    node.stop()
    assert node.policy_runtime.resets>=1 and node.drive_pub.messages[-1].drive.speed==0.


def test_recurrent_policy_rejects_duplicate_response_compensation(runner, monkeypatch):
    AgentNode, _, _, _ = runner
    module=sys.modules[AgentNode.__module__]
    base=AgentNode.__bases__[0]; original=base.get_parameter
    def parameter(self,key):
        if key=='policy_file': return NS(value='/model/recurrent.ts')
        if key=='response_compensation_file': return NS(value='/model/old-profile.json')
        return original(self,key)
    monkeypatch.setattr(base,'get_parameter',parameter)
    monkeypatch.setattr(module.ResponseCompensator,'from_file',lambda *args,**kwargs: object())
    class Runtime:
        metadata=dict(obs_dim=4320,format='f1tenth-recurrent-lidar-v2')
        def __init__(self,*args): pass
    monkeypatch.setattr(module,'StandalonePolicy',Runtime)
    with pytest.raises(ValueError,match='remove response_compensation_file'):
        AgentNode()


@pytest.fixture
def runner(monkeypatch, tmp_path):
    clock = [0.0]
    dry_run = [False]
    for name in ('rclpy', 'rclpy.node', 'rclpy.qos', 'sensor_msgs',
                 'sensor_msgs.msg', 'ackermann_msgs', 'ackermann_msgs.msg',
                 'std_msgs', 'std_msgs.msg'):
        monkeypatch.setitem(sys.modules, name, types.ModuleType(name))

    class Publisher:
        def __init__(self):
            self.messages = []

        def publish(self, msg):
            self.messages.append(copy.deepcopy(msg))

    class Message:
        def __init__(self):
            self.header = NS(stamp=NS(sec=0, nanosec=0), frame_id='laser')
            self.drive = NS(speed=0., steering_angle=0.)

    class Node:
        def __init__(self, name):
            self.parameters, self.publishers = {}, {}

        def declare_parameter(self, key, value):
            self.parameters[key] = value

        def get_parameter(self, key):
            value = self.parameters[key]
            if key == 'project_root':
                value = str(tmp_path)
            elif key == 'dry_run':
                value = dry_run[0]
            elif key == 'keyboard_control':
                value = False  # Existing command tests explicitly exercise automatic mode.
            return NS(value=value)

        def create_publisher(self, kind, topic, depth):
            publisher = Publisher()
            self.publishers[topic] = publisher
            return publisher

        def create_subscription(self, *args):
            pass

        def create_timer(self, *args):
            pass

        def get_clock(self):
            return NS(now=lambda: NS(nanoseconds=int(clock[0]*1e9),
                                     to_msg=lambda: NS(sec=0, nanosec=0)))

        def get_logger(self):
            return NS(info=lambda msg: None, error=lambda msg: None)

    class Actor(torch.nn.Module):
        def forward(self, observation):
            return NS(loc=torch.tensor([[.5, 1.]], device=observation.device))

    sys.modules['rclpy.node'].Node = Node
    sys.modules['rclpy.qos'].qos_profile_sensor_data = None
    sys.modules['sensor_msgs.msg'].LaserScan = object
    sys.modules['ackermann_msgs.msg'].AckermannDriveStamped = Message
    sys.modules['std_msgs.msg'].String = lambda: NS(data='')
    # Install a local package for the relative helper imports, isolated per test.
    package = types.ModuleType('f1tenth_stack')
    package.__path__ = [str(PACKAGE)]
    monkeypatch.setitem(sys.modules, 'f1tenth_stack', package)
    for name in ('policy_input', 'speed_limiter', 'agent_node'):
        fullname = 'f1tenth_stack.' + name
        spec = importlib.util.spec_from_file_location(fullname, PACKAGE/(name+'.py'))
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, fullname, module)
        spec.loader.exec_module(module)
    module = sys.modules['f1tenth_stack.agent_node']
    monkeypatch.setattr(module, 'time', NS(monotonic=lambda: clock[0]))
    monkeypatch.setattr(module.torch, 'load', lambda *args, **kwargs: Actor())
    monkeypatch.setattr(module.torch.cuda, 'is_available', lambda: False)
    run = tmp_path/'src/f1tenth/results/imitation/2'
    (run/'backup').mkdir(parents=True)
    (run/'sim2real').mkdir()
    (run/'backup/f1tenth.yaml').write_text(yaml.safe_dump(
        dict(obs_dim=1080, action_dim=2, max_steer=.48, min_speed=1., max_speed=4.)))
    with (run/'sim2real/agent_obs_scale.pkl').open('wb') as stream:
        pickle.dump([np.zeros(1080), np.ones(1080), 100], stream)
    scan = NS(ranges=[5.]*1080, angle_min=-2.35, angle_increment=4.7/1079,
              range_min=.02, range_max=30., header=Message().header)
    return module.AgentNode, clock, dry_run, scan


def test_predictions_preserved_commands_limited_and_invalid_scan_stops_immediately(runner):
    AgentNode, clock, _, scan = runner
    node = AgentNode()
    for value in np.arange(0, .6, .025):
        clock[0] = float(value)
        node.scan_callback(scan)
    assert node.pred_pub.messages[-1].drive.speed == 4
    # Node default cap is 1 m/s; the actor and normalized prediction stay untouched.
    assert node.drive_pub.messages[-1].drive.speed == pytest.approx(1.)
    assert node.preview_pub.messages[-1].drive.speed == pytest.approx(1.)
    assert node.drive_pub.messages[-1].drive.steering_angle == pytest.approx(.24)
    assert node.nominal_pub.messages[-1].drive.steering_angle == pytest.approx(.24)
    scan.ranges[0] = float('nan')
    clock[0] += .025
    node.scan_callback(scan)
    assert node.drive_pub.messages[-1].drive.speed == 0
    assert node.preview_pub.messages[-1].drive.speed == 0
    assert node.speed_limiter.speed == 0
    scan.ranges[0] = 5.
    clock[0] += .025
    node.scan_callback(scan)
    assert node.drive_pub.messages[-1].drive.speed == 0
    clock[0] += .025
    node.scan_callback(scan)
    assert node.drive_pub.messages[-1].drive.speed == pytest.approx(.05)


def test_watchdog_resets_limiter_and_fresh_scan_after_gap_also_restarts(runner):
    AgentNode, clock, _, scan = runner
    node = AgentNode()
    for value in np.arange(0, .6, .025):
        clock[0] = float(value)
        node.scan_callback(scan)
    clock[0] += .3
    node.watchdog()
    assert node.drive_pub.messages[-1].drive.speed == 0
    assert node.last_valid_scan is None
    node.scan_callback(scan)
    assert node.drive_pub.messages[-1].drive.speed == 0
    clock[0] += .025
    node.scan_callback(scan)
    assert node.drive_pub.messages[-1].drive.speed == pytest.approx(.05)
    # If a fresh scan callback runs before the watchdog, the stale state is reset too.
    clock[0] += .3
    node.scan_callback(scan)
    assert node.drive_pub.messages[-1].drive.speed == 0


def test_dry_run_produces_preview_but_no_vehicle_publisher(runner):
    AgentNode, clock, dry_run, scan = runner
    dry_run[0] = True
    node = AgentNode()
    assert node.drive_pub is None
    assert '/drive' not in node.publishers
    node.scan_callback(scan)
    clock[0] = .025
    node.scan_callback(scan)
    assert node.pred_pub.messages[-1].drive.speed == 4
    assert node.preview_pub.messages[-1].drive.speed == pytest.approx(.05)
    node.stop()
    assert node.preview_pub.messages[-1].drive.speed == 0


@pytest.mark.parametrize('dry_run_enabled', [False, True])
def test_disabled_slew_follows_target_directly_but_preserves_cap_and_stops(
        runner, monkeypatch, dry_run_enabled):
    AgentNode, clock, dry_run, scan = runner
    dry_run[0] = dry_run_enabled
    base = AgentNode.__bases__[0]
    original = base.get_parameter
    monkeypatch.setattr(base, 'get_parameter', lambda self, key:
                        NS(value=False) if key == 'enable_speed_limiter'
                        else original(self, key))
    node = AgentNode()
    node.params['speed_limit'] = 3.
    node.scan_callback(scan)
    assert node.pred_pub.messages[-1].drive.speed == 4.
    # No startup ramp, but the independent speed cap remains effective.
    assert node.preview_pub.messages[-1].drive.speed == 3.
    if dry_run_enabled:
        assert node.drive_pub is None
    else:
        assert node.drive_pub.messages[-1].drive.speed == 3.
    node.actor = lambda observation: NS(loc=torch.tensor([[.5, -1.]]))
    clock[0] += .025
    node.scan_callback(scan)
    # A sudden target reduction bypasses the normal deceleration limit too.
    assert node.preview_pub.messages[-1].drive.speed == 1.
    clock[0] += .3
    node.watchdog()
    assert node.preview_pub.messages[-1].drive.speed == 0.
    if not dry_run_enabled:
        assert node.drive_pub.messages[-1].drive.speed == 0.
    node.scan_callback(scan)
    assert node.preview_pub.messages[-1].drive.speed == 1.
    scan.ranges[0] = float('nan')
    clock[0] += .025
    node.scan_callback(scan)
    assert node.preview_pub.messages[-1].drive.speed == 0.


def test_standalone_policy_needs_no_training_directory_and_preserves_physical_units(runner, monkeypatch):
    AgentNode, clock, _, scan = runner
    module = sys.modules[AgentNode.__module__]
    base = AgentNode.__bases__[0]
    original = base.get_parameter
    def parameter(self, key):
        if key == 'policy_file':
            return NS(value='/model/driving_policy.ts')
        if key == 'project_root':
            return NS(value='/nonexistent-training-directory')
        return original(self, key)
    monkeypatch.setattr(base, 'get_parameter', parameter)
    class Runtime:
        metadata = dict(obs_dim=4320)
        def __init__(self, *args):
            self.resets = 0
        def predict(self, observation, now):
            assert observation.shape == (1080,)
            return .25, 5.
        def reset(self):
            self.resets += 1
    monkeypatch.setattr(module, 'StandalonePolicy', Runtime)
    node = AgentNode()
    node.scan_callback(scan)
    clock[0] = .025
    node.scan_callback(scan)
    assert node.pred_pub.messages[-1].drive.speed == 5.
    assert node.pred_pub.messages[-1].drive.steering_angle == .25
    assert node.drive_pub.messages[-1].drive.speed == pytest.approx(.05)
    assert node.drive_pub.messages[-1].drive.steering_angle == .25
    clock[0] += .3
    node.watchdog()
    assert node.policy_runtime.resets == 1
    assert node.drive_pub.messages[-1].drive.speed == 0.


@pytest.mark.parametrize('mode',['active','shadow'])
def test_smoothing_keeps_speed_and_prediction_and_resets_on_s_and_watchdog(runner,monkeypatch,mode):
    AgentNode,clock,_,scan=runner
    module=sys.modules[AgentNode.__module__];base=AgentNode.__bases__[0];original=base.get_parameter
    overrides=dict(policy_file='/model/K9.ts', steering_smoothing_mode=mode,
                   speed_limit=8.,max_acceleration=4.,max_deceleration=7.,keyboard_control=True)
    monkeypatch.setattr(base,'get_parameter',lambda self,key:
        NS(value=overrides[key]) if key in overrides else original(self,key))
    class Runtime:
        metadata=dict(obs_dim=4320)
        recurrent=False
        def __init__(self,*args): pass
        def predict(self,obs,now): return .06 if round(now/.025)%2 else -.06, 8.
        def reset(self): pass
    monkeypatch.setattr(module,'StandalonePolicy',Runtime)
    node=AgentNode()
    monkeypatch.setattr(node.steering_smoother,'corridor',lambda obs:
        dict(valid=True,front_m=10.,heading_rad=0.,width_m=1.6,side_min_m=.8))
    node.control_callback(NS(data='start'))
    for i in range(90):
        clock[0]=i*.025;node.control_callback(NS(data='heartbeat'));node.scan_callback(scan)
    status=json.loads(node.smoothing_status_pub.messages[-1].data)
    assert status['active']
    assert node.drive_pub.messages[-1].drive.speed == node.nominal_pub.messages[-1].drive.speed
    assert node.pred_pub.messages[-1].drive.speed == 8.
    raw=node.pred_pub.messages[-1].drive.steering_angle
    issued=node.drive_pub.messages[-1].drive.steering_angle
    if mode=='active':
        assert 0 < abs(issued-raw) <= .010000001
    else:
        assert issued == raw
    node.control_callback(NS(data='stop'))
    assert node.drive_pub.messages[-1].drive.speed == 0.
    assert node.steering_smoother.previous_time is None
    assert not json.loads(node.smoothing_status_pub.messages[-1].data)['active']
    node.control_callback(NS(data='start'));clock[0]+=.025;node.scan_callback(scan)
    assert node.drive_pub.messages[-1].drive.speed == 0.
    assert not json.loads(node.smoothing_status_pub.messages[-1].data)['active']
    clock[0]+=.3;node.watchdog()
    assert node.steering_smoother.previous_time is None
    assert node.drive_pub.messages[-1].drive.speed == 0.


def test_number_resolves_renamed_model_directory(runner):
    AgentNode, _, _, _ = runner
    # The fixture supplies a numeric directory, as on the existing Jetson.
    node = AgentNode()
    parent = Path(node.params['project_root'])/'src/f1tenth/results/imitation'
    (parent/'2').rename(parent/'2_bc_mlp_4mps_verified_1080pts_1frame_realtest_20261110')
    renamed = AgentNode()
    assert renamed.obs_dim == 1080


def test_number_automatically_selects_standalone_export(runner, monkeypatch):
    AgentNode, _, _, _ = runner
    module = sys.modules[AgentNode.__module__]
    node = AgentNode()
    parent = Path(node.params['project_root'])/'src/f1tenth/results/imitation'
    (parent/'2').rename(parent/'5_bc_cnn_6mps_dagger_avgpool4_270pts')
    policy = parent/'5_bc_cnn_6mps_dagger_avgpool4_270pts/sim2real/driving_policy.ts'
    policy.touch()
    base = AgentNode.__bases__[0]
    original = base.get_parameter
    monkeypatch.setattr(base, 'get_parameter', lambda self, key:
                        NS(value=5) if key == 'algo_idx' else original(self, key))
    class Runtime:
        metadata = dict(obs_dim=4320)
        def __init__(self, path, *args):
            assert Path(path) == policy
    monkeypatch.setattr(module, 'StandalonePolicy', Runtime)
    selected = AgentNode()
    assert selected.obs_dim == 4320 and selected.policy_runtime is not None


@pytest.mark.parametrize('limiter', [True, False])
@pytest.mark.parametrize('preview_only', [True, False])
def test_keyboard_wait_start_stop_heartbeat_and_rearming(
        runner, limiter, preview_only):
    AgentNode, clock, dry_run, scan = runner
    dry_run[0] = preview_only
    node = AgentNode()
    node.params['keyboard_control'] = True
    node.params['enable_speed_limiter'] = limiter
    node.scan_callback(scan)
    assert node.preview_pub.messages[-1].drive.speed == 0
    assert not node.pred_pub.messages
    # Heartbeat alone never starts a vehicle.
    node.control_callback(NS(data='heartbeat'))
    node.scan_callback(scan)
    assert node.preview_pub.messages[-1].drive.speed == 0
    node.control_callback(NS(data='start'))
    node.scan_callback(scan)
    clock[0] += .025
    node.scan_callback(scan)
    assert node.preview_pub.messages[-1].drive.speed > 0
    node.control_callback(NS(data='stop'))
    assert node.preview_pub.messages[-1].drive.speed == 0
    clock[0] += .025
    node.scan_callback(scan)
    assert node.preview_pub.messages[-1].drive.speed == 0
    assert node.keyboard_enabled is False
    node.control_callback(NS(data='start'))
    node.scan_callback(scan)
    clock[0] += .025
    node.scan_callback(scan)
    assert node.preview_pub.messages[-1].drive.speed > 0
    # Continued scans cannot keep drive enabled after keyboard loss.
    clock[0] += .6
    node.watchdog()
    assert not node.keyboard_enabled
    assert node.preview_pub.messages[-1].drive.speed == 0
    node.control_callback(NS(data='heartbeat'))
    node.scan_callback(scan)
    assert node.preview_pub.messages[-1].drive.speed == 0
    # Expire even if the next heartbeat beats the watchdog callback to the queue.
    node.control_callback(NS(data='start'))
    clock[0] += .6
    node.control_callback(NS(data='heartbeat'))
    assert not node.keyboard_enabled
    node.control_callback(NS(data='start'))
    node.scan_callback(scan)
    clock[0] += .025
    node.scan_callback(scan)
    assert node.preview_pub.messages[-1].drive.speed > 0
    if preview_only:
        assert node.drive_pub is None
    else:
        assert node.drive_pub.messages[-1].drive.speed > 0


def test_keyboard_client_does_not_queue_start_before_agent_subscribes(runner, monkeypatch):
    runner  # ROS stubs installed by the fixture.
    spec = importlib.util.spec_from_file_location('agent_keyboard_test', PACKAGE/'agent_keyboard.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    node = object.__new__(module.AgentKeyboard)
    node.requested_running = False
    sent, subscribers = [], [0]
    node.publisher = NS(get_subscription_count=lambda: subscribers[0],
                        publish=lambda msg: sent.append(msg.data))
    node.key('l')
    assert sent == []
    subscribers[0] = 1
    node.key('L')
    node.heartbeat()
    node.key('s')
    node.heartbeat()
    assert sent == ['start', 'heartbeat', 'stop', 'stop']


@pytest.mark.parametrize('preview_only', [False, True])
def test_slow_inference_disarms_and_never_resumes_on_heartbeat(runner, preview_only):
    AgentNode, clock, dry_run, scan = runner
    dry_run[0] = preview_only
    node = AgentNode()
    node.params['keyboard_control'] = True
    node.params['enable_speed_limiter'] = False
    actor = node.actor
    def delayed_actor(observation):
        clock[0] += .3  # Exceeds scan timeout, but not keyboard timeout.
        return actor(observation)
    node.actor = delayed_actor
    node.control_callback(NS(data='start'))
    node.scan_callback(scan)
    assert not node.keyboard_enabled
    assert node.preview_pub.messages[-1].drive.speed == 0.
    assert not node.pred_pub.messages
    node.actor = actor
    node.control_callback(NS(data='heartbeat'))
    clock[0] += .025
    node.scan_callback(scan)
    assert not node.keyboard_enabled and not node.pred_pub.messages
    assert node.preview_pub.messages[-1].drive.speed == 0.
    # Only a new explicit l is allowed to authorize another attempt.
    node.control_callback(NS(data='start'))
    clock[0] += .025
    node.scan_callback(scan)
    assert node.keyboard_enabled and node.pred_pub.messages
    assert node.preview_pub.messages[-1].drive.speed > 0.
    if not preview_only:
        assert node.drive_pub.messages[-1].drive.speed > 0.


@pytest.mark.parametrize('preview_only', [True, False])
def test_left_assist_preserves_raw_predictions_and_bypasses_slew_on_block(runner, preview_only):
    AgentNode, clock, dry_run, scan = runner
    dry_run[0] = preview_only
    node = AgentNode()
    module = sys.modules[AgentNode.__module__]
    node.left_assist = module.LeftTurnAssist()
    node.actor = lambda observation: NS(loc=torch.tensor([[.2, 1.]]))
    angles = np.linspace(-2.35, 2.35, 1080)
    values = np.ones(1080)
    values[np.abs(angles) <= np.deg2rad(10)] = 2.
    values[(angles >= np.deg2rad(85)) & (angles <= np.deg2rad(95))] = 6.
    scan.ranges = values.tolist()
    for t in [0., .025, .05, .075]:
        clock[0] = t
        node.scan_callback(scan)
    assert node.pred_pub.messages[-1].drive.steering_angle == pytest.approx(.096)
    assert node.pred_pub.messages[-1].drive.speed == 4.
    assert node.preview_pub.messages[-1].drive.steering_angle == .45
    assert node.preview_pub.messages[-1].drive.speed > 0
    values[np.abs(angles) <= np.deg2rad(10)] = .3
    scan.ranges = values.tolist()
    clock[0] += .025
    node.scan_callback(scan)
    assert node.left_assist.blocked
    assert node.preview_pub.messages[-1].drive.speed == 0
    assert node.speed_limiter.speed == 0
    if preview_only:
        assert node.drive_pub is None
    else:
        assert node.drive_pub.messages[-1].drive.speed == 0
    node.stop()
    assert node.left_assist.state == 'idle'


@pytest.mark.parametrize('state', ['idle', 'cooldown'])
def test_front_stop_bypasses_deceleration_even_without_turn_trigger(runner, state):
    AgentNode, clock, dry_run, scan = runner
    dry_run[0] = False
    node = AgentNode()
    module = sys.modules[AgentNode.__module__]
    node.left_assist = module.LeftTurnAssist()
    node.left_assist.state = state
    node.actor = lambda observation: NS(loc=torch.tensor([[.8, 1.]]))
    node.speed_limiter.speed = 3.
    node.speed_limiter.last_time = 0.
    values = np.ones(1080)
    values[np.abs(np.linspace(-2.35, 2.35, 1080)) <= np.deg2rad(10)] = .3
    scan.ranges = values.tolist()
    clock[0] = .025
    node.scan_callback(scan)
    assert node.left_assist.state == 'blocked_front'
    assert node.pred_pub.messages[-1].drive.speed == 4.
    assert node.drive_pub.messages[-1].drive.speed == 0.
    assert node.speed_limiter.speed == 0.


@pytest.mark.parametrize('preview_only', [True, False])
@pytest.mark.parametrize('mode', ['shadow', 'active'])
def test_response_correction_preserves_nominal_and_prediction_and_stop(runner, preview_only, mode):
    AgentNode, clock, dry_run, scan = runner
    dry_run[0] = preview_only
    node = AgentNode()
    node.params['response_compensation_mode'] = mode
    module = sys.modules[AgentNode.__module__]
    profile = dict(
        schema='f1tenth-response-compensation-v1', max_input_speed_mps=3.,
        steering=dict(gain=1.1, offset_rad=.01, lead_s=.05,
                      derivative_filter_s=.03, max_correction_rad=.12,
                      max_output_rad=.48),
        speed=dict(gain=.93, offset_mps=.1))
    node.response_compensator = module.ResponseCompensator(profile, 1., 2., 3.)
    for t in np.arange(0., 1., .025):
        clock[0] = float(t)
        node.scan_callback(scan)
    assert node.pred_pub.messages[-1].drive.steering_angle == pytest.approx(.24)
    assert node.pred_pub.messages[-1].drive.speed == 4.
    assert node.nominal_pub.messages[-1].drive.steering_angle == pytest.approx(.24)
    assert node.nominal_pub.messages[-1].drive.speed == 1.
    assert node.candidate_pub.messages[-1].drive.steering_angle == pytest.approx(.274)
    expected = .274 if mode == 'active' else .24
    assert node.preview_pub.messages[-1].drive.steering_angle == pytest.approx(expected)
    assert node.preview_pub.messages[-1].drive.speed <= 1.
    assert (node.drive_pub is None) == preview_only
    node.stop()
    assert node.preview_pub.messages[-1].drive.speed == 0.
    assert node.preview_pub.messages[-1].drive.steering_angle == 0.
    assert node.nominal_pub.messages[-1].drive.speed == 0.
    assert node.candidate_pub.messages[-1].drive.speed == 0.
    assert node.response_compensator.previous is None
    # A stale/invalid scan still bypasses the correction and its slew guard.
    clock[0] += .025
    scan.ranges[0] = float('nan')
    node.scan_callback(scan)
    assert node.preview_pub.messages[-1].drive.speed == 0.


def test_six_mps_profile_requires_explicit_experiment_and_keyboard_still_stops(
        runner, monkeypatch, tmp_path):
    AgentNode, clock, _, scan = runner
    module = sys.modules[AgentNode.__module__]
    profile = tmp_path/'response.json'
    profile.write_text(json.dumps(dict(
        schema='f1tenth-response-compensation-v1', max_input_speed_mps=3.,
        closed_loop_gate_passed=False,
        steering=dict(gain=1.1, offset_rad=.01, lead_s=.05,
                      derivative_filter_s=.03, max_correction_rad=.12, max_output_rad=.48),
        speed=dict(gain=.93, offset_mps=.1))))
    overrides = dict(policy_file='/model/driving_policy.ts', speed_limit=6.,
                     response_compensation_file=str(profile),
                     response_compensation_mode='active', keyboard_control=True)
    base = AgentNode.__bases__[0]
    original = base.get_parameter
    monkeypatch.setattr(base, 'get_parameter', lambda self, key:
                        NS(value=overrides[key]) if key in overrides else original(self, key))

    class Runtime:
        metadata = dict(obs_dim=4320)
        def __init__(self, *args):
            pass
        def predict(self, *args):
            return .25, 6.
        def reset(self):
            pass

    monkeypatch.setattr(module, 'StandalonePolicy', Runtime)
    with pytest.raises(ValueError, match='data range'):
        AgentNode()
    overrides['response_compensation_experimental_max_speed'] = 6.
    node = AgentNode()
    assert node.response_compensator.extrapolating
    node.scan_callback(scan)
    assert node.drive_pub.messages[-1].drive.speed == 0.
    node.control_callback(NS(data='start'))
    for t in np.arange(0., 4., .025):
        clock[0] = float(t)
        node.control_callback(NS(data='heartbeat'))
        node.scan_callback(scan)
    assert node.pred_pub.messages[-1].drive.speed == 6.
    assert node.nominal_pub.messages[-1].drive.speed == 6.
    assert node.drive_pub.messages[-1].drive.speed == pytest.approx(5.68)
    node.control_callback(NS(data='stop'))
    assert node.drive_pub.messages[-1].drive.speed == 0.
    node.control_callback(NS(data='start'))
    clock[0] += .025
    node.scan_callback(scan)
    assert node.drive_pub.messages[-1].drive.speed == 0.
    clock[0] += .6
    node.watchdog()
    assert not node.keyboard_enabled
    assert node.drive_pub.messages[-1].drive.speed == 0.
