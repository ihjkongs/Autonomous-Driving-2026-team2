"""Exercise ROS-facing launch and callback contracts without a ROS install.

These use the actual function bodies with small ROS boundary stubs. They do not
replace a colcon build or an integration test on the Jetson.
"""
import ast
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace as NS

import numpy as np
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[4]
PACKAGE = ROOT/'src/f1tenth_ros/f1tenth_stack'
sys.path.insert(0, str(PACKAGE))
from f1tenth_stack.mapped_route import sha


def callback(name):
    cls = next(n for n in ast.parse((PACKAGE/'f1tenth_stack/model25_node.py').read_text()).body if isinstance(n, ast.ClassDef))
    fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == name)
    namespace = dict(np=np, math=math, time=NS(monotonic=lambda:10.))
    exec(compile(ast.Module(body=[fn], type_ignores=[]), '<Model25 callback>', 'exec'), namespace)
    return namespace[name]


def test_calibrated_wheel_proxy_ignores_old_or_implausible_samples():
    motion = NS(wheel=None)
    node = NS(vesc_gain=3350., vesc_offset=0., mapped=NS(localizer=NS(motion=motion)),
              get_clock=lambda:NS(now=lambda:NS(nanoseconds=10_000_000_000)))
    msg = NS(state=NS(speed=6700.), header=NS(stamp=NS(sec=9, nanosec=0)))
    callback('wheel_measurement')(node, msg)
    assert motion.wheel is None
    msg.header.stamp.sec = 10
    callback('wheel_measurement')(node, msg)
    assert motion.wheel == (10., 2.)
    msg.state.speed = float('nan')
    callback('wheel_measurement')(node, msg)
    assert motion.wheel == (10., 2.)


def test_initial_pose_rejected_while_armed_and_normalized_while_stopped():
    calls = []; errors = []
    node = NS(keyboard_enabled=True, mapped=NS(initialize=lambda *x:calls.append(x)),
              get_logger=lambda:NS(error=errors.append, info=lambda x:None))
    msg = NS(header=NS(frame_id='map'), pose=NS(pose=NS(position=NS(x=1., y=2.),
               orientation=NS(x=0., y=0., z=2*math.sin(.3), w=2*math.cos(.3)))))
    callback('initial_pose')(node, msg)
    assert not calls and errors
    node.keyboard_enabled = False
    callback('initial_pose')(node, msg)
    assert calls[0][0] == pytest.approx([1., 2., .6])


def test_launch_owns_exactly_one_agent_and_uses_typed_parameters():
    source = ast.parse((PACKAGE/'launch/model25_launch.py').read_text())
    fn = next(n for n in source.body if isinstance(n, ast.FunctionDef) and n.name == 'build')
    class Config:
        def __init__(self, key): self.key = key
        def perform(self, context): return context[self.key]
    namespace = dict(Path=Path, yaml=yaml, LaunchConfiguration=Config,
        get_package_share_directory=lambda name:str(PACKAGE),
        PythonLaunchDescriptionSource=lambda p:p,
        IncludeLaunchDescription=lambda *a, **kw:dict(hardware=kw), Node=lambda **kw:kw)
    exec(compile(ast.Module(body=[fn], type_ignores=[]), '<Model25 launch>', 'exec'), namespace)
    nodes = namespace['build'](dict(project_root=str(ROOT), map_mode='shadow', dry_run='true',
                                   speed_limit='6.0', agent_python='/venv/python'))
    hardware, agent = nodes
    assert dict(hardware['hardware']['launch_arguments'])['enable_agent'] == 'false'
    assert agent['executable'] == 'model25_agent'
    params = agent['parameters'][0]
    assert params['dry_run'] is True and params['enable_speed_limiter'] is False
    assert type(params['speed_limit']) is float


def test_unqualified_active_drive_is_rejected_before_a_command_is_published():
    cls = next(n for n in ast.parse((PACKAGE/'f1tenth_stack/model25_node.py').read_text()).body if isinstance(n, ast.ClassDef))
    constructor = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == '__init__')
    class FakeAgent:
        def __init__(self):
            self.policy_runtime = object(); self.left_assist = self.response_compensator = None
            self.params = dict(enable_speed_limiter=False, keyboard_control=True, project_root=str(ROOT))
            self.dry_run = False
        def declare_parameter(self, *args): pass
        def get_parameter(self, name):
            if name == 'map_mode': return NS(value='active')
            return NS(value=str(ROOT/'src/f1tenth/results/imitation/25_map_segment_hybrid_model24_1080_270_8mps_4frames/profile.yaml'))
    isolated = ast.ClassDef(name='Model25Node', bases=[ast.Name(id='AgentNode', ctx=ast.Load())],
                           keywords=[], body=[constructor], decorator_list=[])
    tree = ast.fix_missing_locations(ast.Module(body=[isolated], type_ignores=[]))
    namespace = dict(AgentNode=FakeAgent, Path=Path, json=json, sha=sha)
    exec(compile(tree, '<Model25 constructor>', 'exec'), namespace)
    with pytest.raises(ValueError, match='not qualified'):
        namespace['Model25Node']()
