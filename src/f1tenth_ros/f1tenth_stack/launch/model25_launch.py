"""Model25 explicit opt-in launch; hardware and hybrid agent have one owner."""
import os
from pathlib import Path
import sys
import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def build(context):
    def value(name):
        return LaunchConfiguration(name).perform(context)
    root = Path(value('project_root')).expanduser().resolve()
    config = yaml.safe_load((root/'src/f1tenth_ros/f1tenth_stack/config/agent_model25.yaml').read_text())
    p = config['agent_node']['ros__parameters']
    mode = value('map_mode')
    if mode not in ('shadow', 'active'):
        raise ValueError('map_mode must be shadow or active')
    dry = value('dry_run').lower()
    if dry not in ('true', 'false'):
        raise ValueError('dry_run must be true or false')
    p.update(project_root=str(root), map_mode=mode, dry_run=dry=='true',
             speed_limit=float(value('speed_limit')))
    p['policy_file'] = str(root/p['policy_file'])
    p['map_profile_file'] = str(root/p['map_profile_file'])
    hardware = IncludeLaunchDescription(PythonLaunchDescriptionSource(str(
        Path(get_package_share_directory('f1tenth_stack'))/'launch/bringup_launch.py')),
        launch_arguments=dict(enable_agent='false', project_root=str(root),
            vesc_config=str(root/'src/f1tenth_ros/f1tenth_stack/config/vesc.yaml'),
            sensors_config=str(root/'src/f1tenth_ros/f1tenth_stack/config/sensors.yaml')).items())
    agent = Node(package='f1tenth_stack', executable='model25_agent', name='agent_node',
                 prefix=value('agent_python'), output='screen', parameters=[p])
    return [hardware, agent]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('project_root', default_value=os.path.expanduser('~/Autonomous-Driving-2026-team2')),
        DeclareLaunchArgument('agent_python', default_value=sys.executable),
        DeclareLaunchArgument('speed_limit', default_value='6.0'),
        DeclareLaunchArgument('map_mode', default_value='shadow'),
        DeclareLaunchArgument('dry_run', default_value='true'),
        OpaqueFunction(function=build),
    ])
