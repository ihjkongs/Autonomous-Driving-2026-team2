"""Start localization and visualization only; never start driving hardware/policy."""
import os
from pathlib import Path
import sys

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import yaml


def boolean(context, name):
    value = LaunchConfiguration(name).perform(context).strip().lower()
    if value not in ('true', 'false'):
        raise ValueError(name+' must be true or false')
    return value=='true'


def build_nodes(context):
    root = Path(LaunchConfiguration('project_root').perform(context)).expanduser().resolve()
    def path_arg(name, default):
        value = LaunchConfiguration(name).perform(context).strip()
        p = Path(value).expanduser() if value else root/default
        return p.resolve()
    map_path = path_arg('map_yaml', 'maps/qualifying_20261201/map.yaml')
    vesc_path = path_arg('vesc_config', 'src/f1tenth_ros/f1tenth_stack/config/vesc.yaml')
    if not map_path.is_file() or not vesc_path.is_file():
        raise ValueError('map_yaml and vesc_config must exist; check project_root')
    share = Path(get_package_share_directory('f1tenth_monitor'))
    cfg = yaml.safe_load((share/'config/localization.yaml').read_text())
    sim = boolean(context, 'use_sim_time')
    amcl = dict(cfg['track_amcl']['ros__parameters'], use_sim_time=sim)
    distro = os.environ.get('ROS_DISTRO', '')
    amcl['robot_model_type'] = ('differential' if distro in ('foxy','galactic')
                                else 'nav2_amcl::DifferentialMotionModel')
    # Calibration is read for telemetry display only. No file/vehicle changes.
    vesc = yaml.safe_load(vesc_path.read_text())['/**']['ros__parameters']
    monitor = dict(cfg['track_monitor']['ros__parameters'],
        use_sim_time=sim, map_yaml=str(map_path),
        port=int(LaunchConfiguration('port').perform(context)),
        speed_to_erpm_gain=float(vesc['speed_to_erpm_gain']),
        speed_to_erpm_offset=float(vesc['speed_to_erpm_offset']))
    replay = LaunchConfiguration('replay_bag').perform(context).strip()
    if replay and not sim:
        raise ValueError('replay_bag requires use_sim_time:=true')
    if replay:
        # A dedicated recorded command topic cannot reach the motor stack.
        monitor['command_topic'] = '/track_monitor/recorded_drive'
        monitor['prediction_topic'] = '/track_monitor/recorded_prediction'
        monitor['data_source'] = 'rosbag'
    nodes = [
        Node(package='nav2_map_server', executable='map_server', name='track_map_server',
             output='screen', parameters=[dict(yaml_filename=str(map_path),
                 topic_name='/track_monitor/map', frame_id='map', use_sim_time=sim)]),
        Node(package='nav2_amcl', executable='amcl', name='track_amcl', output='screen',
             parameters=[amcl], remappings=[('map','/track_monitor/map'),
                 ('scan','/track_monitor/localization_scan'),
                 ('initialpose','/track_monitor/initialpose'),
                 ('amcl_pose','/track_monitor/amcl_pose'),
                 ('particlecloud','/track_monitor/particles')]),
        Node(package='nav2_lifecycle_manager', executable='lifecycle_manager',
             name='track_lifecycle_manager', output='screen', parameters=[dict(
                 use_sim_time=sim, autostart=True,
                 node_names=['track_map_server','track_amcl'])]),
        Node(package='f1tenth_monitor', executable='track_monitor', name='track_monitor',
             prefix=LaunchConfiguration('monitor_python'), output='screen', parameters=[monitor]),
    ]
    if boolean(context, 'rviz'):
        nodes.append(Node(package='rviz2', executable='rviz2', name='track_rviz',
                          arguments=['-d', str(share/'config/monitor.rviz')],
                          parameters=[dict(use_sim_time=sim)], output='screen'))
    if replay:
        nodes.append(Node(package='f1tenth_monitor', executable='monitor_bag_player',
            name='monitor_bag_player', prefix=LaunchConfiguration('monitor_python'),
            output='screen', parameters=[dict(bag_path=str(Path(replay).expanduser().resolve()),
                rate=float(LaunchConfiguration('replay_rate').perform(context)),
                use_sim_time=False)]))
    return nodes


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('project_root', default_value=os.path.expanduser('~/Autonomous-Driving-2026-team2')),
        DeclareLaunchArgument('map_yaml', default_value=''),
        DeclareLaunchArgument('vesc_config', default_value=''),
        DeclareLaunchArgument('monitor_python', default_value=sys.executable),
        DeclareLaunchArgument('port', default_value='8765'),
        DeclareLaunchArgument('use_sim_time', default_value='false'),
        DeclareLaunchArgument('rviz', default_value='false'),
        DeclareLaunchArgument('replay_bag', default_value=''),
        DeclareLaunchArgument('replay_rate', default_value='1.0'),
        OpaqueFunction(function=build_nodes),
    ])
