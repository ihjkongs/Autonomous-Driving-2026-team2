"""Live data/snapshot and recorder confirmation, independent of ros2 daemon cache."""
import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import time
import uuid

import yaml

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ROOT/'survey/local'
TOPICS = ['/scan', '/sensors/core', '/odom', '/tf', '/tf_static', '/drive',
          '/teleop', '/key_vel', '/survey/keyboard_status',
          '/ackermann_cmd', '/agent/prediction', '/agent/command_preview',
          '/agent/assist_status', '/agent/control', '/commands/motor/speed',
          '/commands/servo/position', '/sensors/servo_position_command',
          '/rosout', '/parameter_events', '/diagnostics']


def agent_processes():
    """Find this workspace's real agent processes, including stopped jobs."""
    result = []
    for proc in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            arguments = proc.read_bytes().decode(errors='replace').split('\0')
            owned = any(str(ROOT) in a and Path(a).name == 'agent_node'
                        for a in arguments if a)
            if not owned:
                continue
            status = (proc.parent/'status').read_text().splitlines()
            state = next(line.split()[1] for line in status if line.startswith('State:'))
            parent = next(line.split()[1] for line in status if line.startswith('PPid:'))
            result.append(dict(pid=int(proc.parent.name), ppid=int(parent), state=state))
        except (OSError, ProcessLookupError, StopIteration):
            continue
    return result


def wait_for_agent_ready(node, spin_once, timeout=90.):
    """The historical agent creates /drive only after policy loading/warmup."""
    start = time.monotonic()
    last_notice = -10.
    while time.monotonic()-start < timeout:
        agents = agent_processes()
        stopped = [p for p in agents if p['state'] in ('T', 't')]
        if stopped:
            raise ValueError('Agent is suspended (not exited): %s. '
                             'Return to the launch terminal and use fg; '
                             'keep launch in its own foreground SSH terminal.' % stopped)
        publishers = node.count_publishers('/drive')
        if publishers > 1:
            raise ValueError('More than one /drive publisher; close duplicate launches.')
        if publishers == 1:
            return
        elapsed = time.monotonic()-start
        if elapsed > 5. and not agents:
            raise ValueError('Survey agent process is missing. Inspect the launch terminal logs.')
        if elapsed-last_notice >= 5.:
            print('Waiting for Model5 loading/warmup and /drive readiness (%.0fs/%.0fs)...'
                  % (elapsed, timeout), flush=True)
            last_notice = elapsed
        spin_once(node, timeout_sec=.1)
    raise ValueError('Model5 did not become ready within%.0fs. '
                     'Inspect the launch terminal; no recording was started.' % timeout)


def package_check():
    from ament_index_python.packages import get_package_prefix
    for package in ('f1tenth_stack', 'vesc_driver', 'vesc_ackermann', 'vesc_msgs', 'ackermann_mux'):
        prefix = Path(get_package_prefix(package)).resolve()
        if ROOT not in prefix.parents:
            raise ValueError('Package comes from another workspace: %s: %s' % (package, prefix))
    if not Path('/dev/sensors/vesc').exists():
        raise ValueError('VESC device is unavailable: /dev/sensors/vesc')


def idle():
    package_check()
    found = []
    names = {'agent_node', 'agent_keyboard', 'control_web.py', 'control_ssh.py', 'urg_node_driver', 'vesc_driver_node',
             'ackermann_to_vesc_node', 'vesc_to_odom_node', 'trial_policy', 'trial_guard'}
    for proc in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            arguments = proc.read_bytes().decode(errors='replace').split('\0')
        except (OSError, ProcessLookupError):
            continue
        if any(Path(a).name in names for a in arguments if a):
            found.append((proc.parent.name, ' '.join(arguments)))
    if found:
        raise ValueError('Close existing driving/LiDAR/keyboard programs first: '+str(found))
    print('Isolated packages and VESC device checked; no driving processes running.')


def live_snapshot(manual_only=False):
    import rclpy
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import LaserScan
    from vesc_msgs.msg import VescStateStamped
    from rcl_interfaces.srv import GetParameters, ListParameters
    from rcl_interfaces.msg import ParameterType
    rclpy.init()
    node = Node('model5_survey_snapshot_'+uuid.uuid4().hex[:8])
    counts = Counter()
    stamps = {}
    errors = []
    meta = {}
    values = {'/scan': [], '/sensors/core': []}

    def callback(topic, msg):
        counts[topic] += 1
        stamps[topic] = msg.header.stamp.sec*10**9+msg.header.stamp.nanosec
        age = (node.get_clock().now().nanoseconds-stamps[topic])/1e9
        values[topic].append(age)
        if age < -.05 or age > .2:
            errors.append('Stale or future '+topic)
        if topic == '/scan':
            if (len(msg.ranges) != 1081 or msg.header.frame_id != 'laser'
                    or abs(msg.scan_time-.025) > .002
                    or msg.range_max < 30.
                    or abs(msg.angle_min+math.pi*.75) > .01
                    or abs(msg.angle_max-math.pi*.75) > .01):
                errors.append('Unexpected LiDAR contract')
            if any(math.isnan(x) or x < msg.range_min for x in msg.ranges):
                errors.append('Invalid LiDAR return')
            meta.update(rays=len(msg.ranges), frame=msg.header.frame_id,
                        angle_min=msg.angle_min, angle_max=msg.angle_max,
                        time_increment=msg.time_increment, scan_time=msg.scan_time)
        elif msg.state.fault_code:
            errors.append('VESC fault: '+str(msg.state.fault_code))

    subscriptions = [node.create_subscription(LaserScan, '/scan',
        lambda msg: callback('/scan', msg), qos_profile_sensor_data),
        node.create_subscription(VescStateStamped, '/sensors/core',
        lambda msg: callback('/sensors/core', msg), qos_profile_sensor_data)]

    def request(service, typ, req):
        client = node.create_client(typ, service)
        try:
            if not client.wait_for_service(timeout_sec=10.):
                raise ValueError('ROS parameter service not found: '+service)
            future = client.call_async(req)
            rclpy.spin_until_future_complete(node, future, timeout_sec=10.)
            if not future.done() or future.exception():
                raise ValueError('ROS parameter response timed out: '+service+
                                 '; agent processes='+str(agent_processes()))
            return future.result()
        finally:
            node.destroy_client(client)

    try:
        if manual_only:
            if agent_processes():
                raise ValueError('Manual-only survey: close the existing Model5/agent launch first.')
        else:
            wait_for_agent_ready(node, rclpy.spin_once)
        # Inspect actual endpoint discovery and real messages, without a ROS CLI daemon.
        start = time.monotonic()
        while time.monotonic()-start < 15.:
            rclpy.spin_once(node, timeout_sec=.1)
            if time.monotonic()-start > 3 and counts['/scan'] >= 60 and counts['/sensors/core'] >= 20:
                break
        for topic in values:
            if counts[topic] < (60 if topic == '/scan' else 20):
                raise ValueError('No stable live stream: '+topic)
            pubs = node.get_publishers_info_by_topic(topic)
            if len(pubs) != 1:
                raise ValueError('Expected one live publisher: %s, found%d' % (topic, len(pubs)))
        if errors:
            raise ValueError(str(Counter(errors)))
        snapshot = {}
        fields = {ParameterType.PARAMETER_BOOL: 'bool_value', ParameterType.PARAMETER_INTEGER: 'integer_value',
                  ParameterType.PARAMETER_DOUBLE: 'double_value', ParameterType.PARAMETER_STRING: 'string_value',
                  ParameterType.PARAMETER_BYTE_ARRAY: 'byte_array_value',
                  ParameterType.PARAMETER_BOOL_ARRAY: 'bool_array_value',
                  ParameterType.PARAMETER_INTEGER_ARRAY: 'integer_array_value',
                  ParameterType.PARAMETER_DOUBLE_ARRAY: 'double_array_value',
                  ParameterType.PARAMETER_STRING_ARRAY: 'string_array_value'}
        names = ['ackermann_to_vesc_node', 'vesc_to_odom_node', 'vesc_driver_node', 'urg_node']
        if not manual_only:
            names.insert(0, 'agent_node')
        for name in names:
            req = ListParameters.Request()
            req.depth = 0
            keys = request('/'+name+'/list_parameters', ListParameters, req).result.names
            req2 = GetParameters.Request()
            req2.names = keys
            params = request('/'+name+'/get_parameters', GetParameters, req2).values
            snapshot[name] = {}
            for key, value in zip(keys, params):
                result = getattr(value, fields[value.type]) if value.type in fields else None
                if value.type >= ParameterType.PARAMETER_BYTE_ARRAY:
                    result = list(result)
                snapshot[name][key] = result
        if not manual_only:
            expected = yaml.safe_load((ROOT/'survey/configs/agent.yaml').read_text())['agent_node']['ros__parameters']
            for key, value in dict(expected, dry_run=False).items():
                if snapshot['agent_node'].get(key) != value:
                    raise ValueError('Actual agent setting differs: '+key)
            policy = ROOT/'src/f1tenth/results/imitation/5_bc_cnn_6mps_dagger_avgpool4_270pts/sim2real/driving_policy.ts'
            if Path(snapshot['agent_node'].get('policy_file', '')).resolve() != policy:
                raise ValueError('Actual policy differs from Model5')
        expected_vehicle = yaml.safe_load((ROOT/'survey/configs/vesc.yaml').read_text())['/**']['ros__parameters']
        for name in ('ackermann_to_vesc_node', 'vesc_to_odom_node'):
            keys = ['speed_to_erpm_gain', 'speed_to_erpm_offset']
            if name == 'ackermann_to_vesc_node':
                keys += ['steering_angle_to_servo_gain', 'steering_angle_to_servo_offset']
            for key in keys:
                if snapshot[name].get(key) != expected_vehicle[key]:
                    raise ValueError('Actual vehicle setting differs: '+name+'/'+key)
        if snapshot['vesc_driver_node'].get('port') != '/dev/sensors/vesc':
            raise ValueError('Unexpected VESC port')
        if snapshot['urg_node'].get('ip_address') != '192.168.0.10':
            raise ValueError('Unexpected LiDAR IP')
        # No competing control publisher should be able to start the car during this setup.
        if node.count_publishers('/agent/control') != 0:
            raise ValueError('Close the existing keyboard before starting a new recording.')
        for topic, expected_count in (('/drive', 0 if manual_only else 1), ('/ackermann_cmd', 1)):
            if node.count_publishers(topic) != expected_count:
                raise ValueError('Expected %d command publishers: %s' % (expected_count, topic))
        return dict(parameters=snapshot, live_messages=dict(counts), scan=meta,
                    ros_domain_id=os.environ.get('ROS_DOMAIN_ID'), project_root=str(ROOT),
                    power_settings_changed=False, manual_only=manual_only, policy_enabled=not manual_only)
    finally:
        node.destroy_node()
        rclpy.shutdown()


def bag_counts(bag):
    counts = Counter()
    for db in Path(bag).glob('*.db3'):
        with sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True, timeout=2.) as con:
            for name, n in con.execute('SELECT t.name, COUNT(*) FROM messages m JOIN topics t ON t.id=m.topic_id GROUP BY t.id'):
                counts[name] += n
    return counts


def verify_record_growth(before, after):
    for topic in ('/scan', '/sensors/core'):
        if after.get(topic, 0) <= before.get(topic, 0):
            raise ValueError('Recording is not growing: '+topic)


def recording():
    r = json.loads((LOCAL/'latest_record.json').read_text())
    if r['boot_id'] != Path('/proc/sys/kernel/random/boot_id').read_text().strip():
        raise ValueError('Recording is from a previous boot')
    os.kill(r['pid'], 0)
    before = bag_counts(r['bag'])
    time.sleep(2.)
    after = bag_counts(r['bag'])
    verify_record_growth(before, after)
    print('Recording confirmed:', r['bag'])
    print('Message counts:', dict(after))
    if r.get('coverage'):
        print('Island survey: record both normal and shortcut paths, including their junctions; S=stop.')
    else:
        print('After the initial baseline, complete14 full laps; s=stop. Do not move walls during this survey.')


def record(coverage=False, manual_only=False):
    coverage = coverage or manual_only
    package_check()
    snapshot = live_snapshot(manual_only=manual_only)
    stamp = time.strftime('%Y%m%d_%H%M%S')
    prefix = 'survey_island_manual_' if manual_only else ('survey_island_model5_' if coverage else 'survey_model5_v1_')
    bag = Path.home()/(prefix+stamp)
    settings = Path(str(bag)+'_settings')
    settings.mkdir(exist_ok=False)
    snapshot.update(created_unix=time.time(), target_complete_laps=None if coverage else 14,
                    coverage=coverage, goal='all branches and island faces' if coverage else 'historical loop reproduction',
                    controller_topics=['/teleop', '/survey/keyboard_status', '/agent/control'])
    (settings/'live_snapshot.json').write_text(json.dumps(snapshot, indent=2)+'\n')
    import shutil
    if not manual_only:
        shutil.copy2(ROOT/'survey/reference/original_session.json', settings/'original_session.json')
        shutil.copy2(LOCAL/'preflight.json', settings/'preflight.json')
    shutil.copytree(ROOT/'survey/configs', settings/'configs')
    shutil.copytree(ROOT/'survey/web', settings/'controller_web')
    for name in ('keyboard_control.py', 'control_web.py', 'control_ros.py', 'control_ssh.py', 'terminal_input.py'):
        shutil.copy2(ROOT/'survey/tools'/name, settings/name)
    (settings/'git_head.txt').write_text(subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True))
    for name, command in (('power_mode', ['nvpmodel', '-q']), ('clocks', ['jetson_clocks', '--show'])):
        try:
            output = subprocess.check_output(command, stderr=subprocess.STDOUT, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError) as exc:
            output = 'Read-only capture unavailable; no settings changed: '+str(exc)
        (settings/(name+'.txt')).write_text(output+'\n')
    proc = subprocess.Popen(['ros2', 'bag', 'record', '-o', str(bag),
        '--qos-profile-overrides-path', str(ROOT/'survey/configs/record_qos.yaml')]+TOPICS, cwd=ROOT)
    LOCAL.mkdir(parents=True, exist_ok=True)
    (LOCAL/'latest_record.json').write_text(json.dumps(dict(bag=str(bag), settings=str(settings),
        pid=proc.pid, boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        coverage=coverage, manual_only=manual_only))+'\n')
    print('Recording:', bag, '\nSettings:', settings, flush=True)
    print('Open terminal C: bash survey/run.sh %s. It verifies recording growth.'
          % ('control' if coverage else 'keyboard'), flush=True)
    try:
        code = proc.wait()
    except KeyboardInterrupt:
        if proc.poll() is None:
            proc.send_signal(signal.SIGINT)
        code = proc.wait(timeout=30)
    print('Final recorded counts:', dict(bag_counts(bag)))
    print('Bag:', bag)
    if code not in (0, -signal.SIGINT, 130):
        raise SystemExit('Recorder exited with code'+str(code))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('action', choices=['idle', 'record', 'recording'])
    p.add_argument('--coverage', action='store_true', help='Collect all island paths instead of14 reference laps')
    p.add_argument('--manual-only', action='store_true', help='Sensor/vehicle recording without a policy node')
    args = p.parse_args()
    try:
        if args.action == 'record':
            record(coverage=args.coverage or args.manual_only, manual_only=args.manual_only)
        else:
            globals()[args.action]()
    except (ValueError, OSError, KeyError) as exc:
        raise SystemExit(str(exc))


if __name__ == '__main__':
    main()
