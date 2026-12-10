"""Reject ROS overlay contamination and duplicate live drivers."""
import subprocess
from pathlib import Path
from trial_profile import ROOT, runtime_digest


def verify_install():
    from ament_index_python.packages import get_package_prefix
    install = (ROOT/'ros2_ws/install').resolve()
    for name in ['external_racing_trial', 'f1tenth_stack', 'vesc_ackermann', 'vesc_driver', 'vesc_msgs', 'ackermann_mux']:
        prefix = Path(get_package_prefix(name)).resolve()
        if prefix != install and install not in prefix.parents:
            raise ValueError('Wrong ROS workspace for %s: %s' % (name, prefix))
        print('%s: %s' % (name, prefix))
    stamp = install/'trial_source_digest.txt'
    if not stamp.is_file() or stamp.read_text().strip() != runtime_digest():
        raise ValueError('This worktree changed since build; run bash trial_tools/trial.sh build')


def no_existing_drivers():
    result = subprocess.run(['ros2', 'node', 'list'], check=True, capture_output=True, text=True, timeout=15)
    conflict = {'agent_node', 'race_node', 'external_trial_policy', 'external_trial_guard',
                'ackermann_mux', 'ackermann_to_vesc_node', 'vesc_to_odom_node', 'vesc_driver_node', 'urg_node',
                'key_teleop', 'agent_keyboard', 'external_trial_keyboard', 'keyboard_to_ackermann_drive'}
    active = sorted(set(line.strip().split('/')[-1] for line in result.stdout.splitlines()) & conflict)
    if active:
        raise ValueError('Stop the existing launch first; active vehicle nodes: '+', '.join(active))


if __name__ == '__main__':
    import sys
    verify_install()
    if '--no-running' in sys.argv:
        no_existing_drivers()
