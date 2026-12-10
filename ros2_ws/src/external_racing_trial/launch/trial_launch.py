"""Independent drivers, frozen external policy, separate command gate."""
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
    # Paths are supplied by the clean-environment wrapper, without a shell expansion in YAML.
    hardware = IncludeLaunchDescription(PythonLaunchDescriptionSource(os.path.join(
        get_package_share_directory('f1tenth_stack'), 'launch', 'bringup_launch.py')),
        launch_arguments={'vesc_config': value('vesc_config'),
                          'sensors_config': value('sensors_config')}.items())
    params = {'project_root': root,
              'speed_cap': float(value('speed_cap')),
              'live': value('live').lower() == 'true'}
    return [hardware,
        Node(package='external_racing_trial', executable='trial_policy', name='external_trial_policy',
             parameters=[params], output='screen'),
        Node(package='external_racing_trial', executable='trial_guard', name='external_trial_guard',
             parameters=[params], output='screen')]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('project_root'), DeclareLaunchArgument('vesc_config'),
        DeclareLaunchArgument('sensors_config'), DeclareLaunchArgument('speed_cap', default_value='3.0'),
        DeclareLaunchArgument('live', default_value='false'), OpaqueFunction(function=launch_nodes)])
