import ast
import os
from pathlib import Path

import pytest
import yaml

ROOT=Path(__file__).parents[1]
REPO=ROOT.parents[2]


def launch(context):
    source=ast.parse((ROOT/'launch/monitor_launch.py').read_text())
    funcs=[node for node in source.body if isinstance(node,ast.FunctionDef) and node.name in ('boolean','build_nodes')]
    class LaunchConfiguration:
        def __init__(self,key):self.key=key
        def perform(self,context):return context.get(self.key,'')
    ns=dict(os=os,Path=Path,yaml=yaml,LaunchConfiguration=LaunchConfiguration,
            get_package_share_directory=lambda package:str(ROOT),Node=lambda **kw:kw)
    exec(compile(ast.Module(body=funcs,type_ignores=[]),'<monitor launch>','exec'),ns)
    defaults=dict(project_root=str(REPO),map_yaml='',vesc_config='',rviz='false',
                  use_sim_time='false',port='8765',replay_bag='',replay_rate='1.0')
    defaults.update(context)
    return ns['build_nodes'](defaults)


@pytest.mark.parametrize('distro,model',[('foxy','differential'),('humble','nav2_amcl::DifferentialMotionModel')])
def test_localization_starts_no_driving_nodes_and_reads_calibration(monkeypatch,distro,model):
    monkeypatch.setenv('ROS_DISTRO',distro)
    nodes=launch({})
    assert {n['package'] for n in nodes}=={'nav2_map_server','nav2_amcl','nav2_lifecycle_manager','f1tenth_monitor'}
    amcl=next(n for n in nodes if n['name']=='track_amcl')
    assert amcl['parameters'][0]['robot_model_type']==model
    assert ('initialpose','/track_monitor/initialpose') in amcl['remappings']
    monitor=next(n for n in nodes if n['name']=='track_monitor')
    assert monitor['parameters'][0]['speed_to_erpm_gain']==3350.
    assert monitor['parameters'][0]['use_sim_time'] is False


def test_replay_requires_sim_clock_and_has_separate_command_topic():
    with pytest.raises(ValueError,match='use_sim_time'):
        launch(dict(replay_bag='/tmp/bag'))
    nodes=launch(dict(replay_bag='/tmp/bag',use_sim_time='true'))
    monitor=next(n for n in nodes if n['name']=='track_monitor')
    assert monitor['parameters'][0]['command_topic']=='/track_monitor/recorded_drive'
    assert monitor['parameters'][0]['data_source']=='rosbag'
    player=next(n for n in nodes if n['name']=='monitor_bag_player')
    assert player['parameters'][0]['use_sim_time'] is False
