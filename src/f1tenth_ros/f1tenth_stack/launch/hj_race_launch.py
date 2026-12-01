"""One command for a policy run: main's bringup (with its own agent_node disabled) + hj speed agent
+ optional rosbag. Nothing in main's files or configs is changed; vesc.yaml / agent.yaml are used as they are.

  ros2 launch f1tenth_stack hj_race_launch.py policy_file:=/path/driving_policy.ts            # dry run (default)
  ros2 launch f1tenth_stack hj_race_launch.py policy_file:=... dry_run:=false speed_limit:=1.0 record:=true

Safety defaults are unchanged from hj_speed_agent_launch.py: dry_run defaults to true, speed_limit comes from the
hj agent config (1.0 m/s) unless given, acceleration/deceleration limits and the V2f guard stay as configured.
"""
import os
import sys
import time

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

TOPICS = ['/scan', '/odom', '/sensors/core', '/drive', '/ackermann_cmd', '/agent/prediction',
          '/agent/command_preview', '/commands/motor/speed', '/commands/servo/position', '/sensors/servo_position_command', '/diagnostics', '/rosout']
FORWARD = ('policy_file', 'dry_run', 'agent_python', 'hj_agent_config', 'guard_enabled', 'guard_variant',
           'speed_source', 'speed_limit', 'max_acceleration', 'max_deceleration', 'odom_timeout', 'odom_max_skew')


def _record(context):
    record = LaunchConfiguration('record').perform(context).strip().lower()
    if record not in ('true', 'false'):
        raise ValueError('record must be true or false')
    if record == 'false':
        return []
    tag = LaunchConfiguration('bag_tag').perform(context).strip() or 'hj'
    out = os.path.join(os.path.expanduser(LaunchConfiguration('bag_dir').perform(context)),
                       '%s_%s' % (tag, time.strftime('%Y%m%d_%H%M%S')))
    return [ExecuteProcess(cmd=['ros2', 'bag', 'record', '-o', out] + TOPICS, output='screen')]


def generate_launch_description():
    share = get_package_share_directory('f1tenth_stack')
    default_config = os.path.join(share, 'config', 'hj_speed_agent_auto.yaml')
    bringup = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(share, 'launch', 'bringup_launch.py')),
        launch_arguments={'enable_agent': 'false'}.items())   # main's agent_node must not publish /drive too
    agent = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(share, 'launch', 'hj_speed_agent_launch.py')),
        launch_arguments={k: LaunchConfiguration(k) for k in FORWARD}.items())
    return LaunchDescription([
        DeclareLaunchArgument('policy_file', default_value=''),
        DeclareLaunchArgument('dry_run', default_value='true'),
        DeclareLaunchArgument('agent_python', default_value=sys.executable),
        DeclareLaunchArgument('hj_agent_config', default_value=default_config),
        DeclareLaunchArgument('guard_enabled', default_value=''),
        DeclareLaunchArgument('guard_variant', default_value=''),
        DeclareLaunchArgument('speed_source', default_value=''),
        DeclareLaunchArgument('speed_limit', default_value=''),
        DeclareLaunchArgument('max_acceleration', default_value=''),
        DeclareLaunchArgument('max_deceleration', default_value=''),
        DeclareLaunchArgument('odom_timeout', default_value=''),
        DeclareLaunchArgument('odom_max_skew', default_value=''),
        DeclareLaunchArgument('record', default_value='false'),
        DeclareLaunchArgument('bag_dir', default_value='~'),
        DeclareLaunchArgument('bag_tag', default_value='hj'),
        bringup, agent, OpaqueFunction(function=_record),
    ])
