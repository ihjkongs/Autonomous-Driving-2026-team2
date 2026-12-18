"""External U19-P6 on the Team2 car (Team2 tool). Started only by u19.sh start.

Our bringup with the K9 vehicle configs we race with (VESC, LiDAR, mux), the Team2 agent OFF, plus the external
package's own race_node.py from U19_DIR, unchanged, with its output moved to /u19/drive. Only u19_key.py
forwards /u19/drive to /drive. The external package's u19.launch.py is not used: it starts our bringup with its
defaults, which also starts a Team2 agent node.
"""
import os
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import ExecuteProcess, IncludeLaunchDescription, SetEnvironmentVariable
from launch.launch_description_sources import PythonLaunchDescriptionSource

REPO = Path(__file__).resolve().parents[2]
CONFIGS = REPO / 'k9_trial/configs'


def generate_launch_description():
    u19 = Path(os.environ['U19_DIR']).resolve()
    speed = '%.2f' % float(os.environ['U19_SPEED'])
    bringup = Path(get_package_share_directory('f1tenth_stack')) / 'launch/bringup_launch.py'
    threads = [SetEnvironmentVariable(k, '1') for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS')]
    return LaunchDescription(threads + [
        IncludeLaunchDescription(PythonLaunchDescriptionSource(str(bringup)), launch_arguments={
            'enable_agent': 'false',
            'vesc_config': str(CONFIGS / 'vesc.yaml'),
            'sensors_config': str(CONFIGS / 'sensors.yaml'),
            'mux_config': str(CONFIGS / 'mux.yaml'),
        }.items()),
        ExecuteProcess(cmd=['/usr/bin/python3', str(u19 / 'race_node.py'), '--ros-args',
                            '--params-file', str(u19 / 'race_u19.yaml'),
                            '-p', 'drive_topic:=/u19/drive', '-p', 'v_limit:=' + speed],
                       cwd=str(u19), output='screen'),
    ])
