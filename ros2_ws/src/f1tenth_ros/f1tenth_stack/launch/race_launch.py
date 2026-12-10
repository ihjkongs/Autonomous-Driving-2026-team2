"""bringup (VESC, LiDAR, mux, teleop) + race_node (localization + racing policy).

ros2 launch f1tenth_stack race_launch.py                       # run from the workspace root (race.yaml: sim_path)
ros2 launch f1tenth_stack race_launch.py race_config:=/path/to/my_race.yaml
then, with the car on the start straight:  ros2 topic pub --once /race_enable std_msgs/Bool "{data: true}"
"""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    share = get_package_share_directory('f1tenth_stack')
    race_la = DeclareLaunchArgument('race_config', default_value=os.path.join(share, 'config', 'race.yaml'),
                                    description='race_node parameters')
    bringup = IncludeLaunchDescription(PythonLaunchDescriptionSource(os.path.join(share, 'launch', 'bringup_launch.py')))
    race_node = Node(package='f1tenth_stack', executable='race_node', name='race_node',
                     parameters=[LaunchConfiguration('race_config')], output='screen')
    return LaunchDescription([race_la, bringup, race_node])
