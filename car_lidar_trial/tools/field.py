"""Check the active ROS installation and device ownership; no commands sent."""
import argparse
import subprocess
from pathlib import Path
from model_profile import ROOT, TRIAL, runtime_digest


def verify_install():
    from ament_index_python.packages import get_package_prefix
    install = (ROOT/'install').resolve()
    for name in ('car_lidar_field', 'f1tenth_stack', 'vesc_ackermann', 'vesc_driver', 'vesc_msgs', 'ackermann_mux'):
        prefix = Path(get_package_prefix(name)).resolve()
        if prefix != install and install not in prefix.parents:
            raise ValueError('Wrong workspace for %s: %s' % (name, prefix))
        print('%s: %s' % (name, prefix))
    stamp = install/'car_lidar_source_digest.txt'
    if not stamp.is_file() or stamp.read_text().strip() != runtime_digest():
        raise ValueError('Runtime changed after build; run bash car_lidar_trial/run.sh build')


def no_existing_drivers():
    # A different ROS domain can hide an old launch from `ros2 node list`.
    import os
    for proc in Path('/proc').iterdir():
        if not proc.name.isdigit() or int(proc.name) == os.getpid():
            continue
        try:
            args=(proc/'cmdline').read_bytes().replace(b'\0',b' ').decode(errors='replace')
        except (OSError, PermissionError):
            continue
        if '/vesc_driver_node' in args or '/urg_node_driver' in args:
            raise ValueError('An existing vehicle driver is running, possibly in another ROS domain: PID '+proc.name)
    result = subprocess.run(['ros2', 'node', 'list'], check=True, capture_output=True, text=True, timeout=15)
    conflict = {'agent_node', 'race_node', 'car_lidar_policy', 'car_lidar_guard',
        'external_trial_policy', 'external_trial_guard', 'key_teleop', 'agent_keyboard',
        'car_lidar_keyboard', 'external_trial_keyboard', 'ackermann_mux', 'vesc_driver_node',
        'ackermann_to_vesc_node', 'vesc_to_odom_node', 'urg_node', 'keyboard_to_ackermann_drive'}
    active = sorted({line.strip().split('/')[-1] for line in result.stdout.splitlines()} & conflict)
    if active:
        raise ValueError('Stop other vehicle launches first: '+', '.join(active))


if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('--no-running',action='store_true');a=p.parse_args()
    verify_install()
    if a.no_running:
        no_existing_drivers()
