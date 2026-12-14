"""Team2 hardware and isolated LiDAR policy/command-watchdog processes."""
import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory


def launch_nodes(context):
    value = lambda name: LaunchConfiguration(name).perform(context)
    root = os.path.realpath(value('project_root'))
    config = os.path.join(root, 'car_lidar_trial', 'configs')
    hardware = IncludeLaunchDescription(PythonLaunchDescriptionSource(os.path.join(
        get_package_share_directory('f1tenth_stack'), 'launch', 'bringup_launch.py')),
        launch_arguments={'vesc_config': os.path.join(config, 'vesc.yaml'),
                          'sensors_config': os.path.join(config, 'sensors.yaml'),
                          'mux_config': os.path.join(config, 'mux.yaml'),
                          'enable_agent': 'false', 'keyboard_control': 'false'}.items())
    params = {'project_root': root, 'speed_cap': float(value('speed_cap')),
              'solo': value('solo'), 'gate': value('gate'), 'live': value('live').lower() == 'true'}
    return [hardware,
        Node(package='car_lidar_field', executable='trial_policy', name='car_lidar_policy',
             parameters=[params], output='screen'),
        Node(package='car_lidar_field', executable='trial_guard', name='car_lidar_guard',
             parameters=[params], output='screen')]


def generate_launch_description():
    return LaunchDescription([DeclareLaunchArgument('project_root'),
        DeclareLaunchArgument('speed_cap', default_value='3.0'),
        DeclareLaunchArgument('solo', default_value='it0650'),
        DeclareLaunchArgument('gate', default_value='off'),
        DeclareLaunchArgument('live', default_value='false'), OpaqueFunction(function=launch_nodes)])
