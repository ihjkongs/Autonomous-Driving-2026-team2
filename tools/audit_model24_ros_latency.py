#!/usr/bin/env python3
"""Replay-only ROS latency audit. Never starts hardware or a drive publisher.

Run from the Jetson repository with Foxy and torch210 sourced. Git supplies the
two historical agents and their helpers without checkout, installation or edits.
Separate processes publish recorded scans and execute the instrumented agent.
"""
import argparse
import bisect
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import sqlite3
import statistics
import subprocess
import sys
import time
import types

PACKAGE = 'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/'
POLICY = ('src/f1tenth/results/imitation/'
          '24_model21_neural_steering_recovery_1080_270_8mps_4frames/'
          'sim2real/driving_policy_exit_release.ts')
EXPECTED_POLICY = '4e389ebf9ce19b8d012f124bb5641d3e07c1a1cf7b15b885ec35486c69ddbde4'
PREFIX = '/runtime_audit/'
TOPICS = {key: PREFIX + key for key in
          ('input_scan', 'prediction', 'preview', 'nominal', 'candidate', 'control')}
ALLOWED_PUBLISHERS = {TOPICS[k] for k in ('prediction', 'preview', 'nominal', 'candidate')}
ALLOWED_PUBLISHERS.add('/agent/assist_status')  # Hardcoded, unused by this policy.


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')
    temporary.replace(path)


def stamp_ns(message):
    return message.header.stamp.sec * 10**9 + message.header.stamp.nanosec


def distribution(values):
    values = sorted(float(v) for v in values)
    if not values:
        return None
    def percentile(q):
        index = (len(values) - 1) * q
        lower = int(index)
        fraction = index - lower
        return values[lower] * (1. - fraction) + values[min(lower + 1, len(values) - 1)] * fraction
    return dict(count=len(values), median=statistics.median(values),
                p95=percentile(.95), maximum=values[-1], minimum=values[0])


def bag_scans(bag, start, duration):
    """Read SQLite in mode=ro; return original payloads and receipt offsets."""
    bag = Path(bag).expanduser().resolve()
    files = sorted(bag.glob('*.db3')) if bag.is_dir() else [bag]
    if not files or any(not f.is_file() or f.suffix != '.db3' for f in files):
        raise ValueError('No SQLite rosbag files: ' + str(bag))
    rows, origins = [], []
    for file in files:
        connection = sqlite3.connect(file.as_uri() + '?mode=ro', uri=True)
        try:
            origin = connection.execute('SELECT min(timestamp) FROM messages').fetchone()[0]
            if origin is not None:
                origins.append(origin)
            rows.extend(connection.execute(
                'SELECT m.timestamp,m.data FROM messages m JOIN topics t ON t.id=m.topic_id '
                'WHERE t.name=? AND t.type=? AND t.serialization_format=? ORDER BY m.timestamp',
                ('/scan', 'sensor_msgs/msg/LaserScan', 'cdr')).fetchall())
        finally:
            connection.close()
    if not rows:
        raise ValueError('Bag has no /scan sensor_msgs/msg/LaserScan in CDR format')
    origin = min(origins)
    selected = [(timestamp, bytes(payload)) for timestamp, payload in sorted(rows)
                if start <= (timestamp - origin) / 1e9 < start + duration]
    if len(selected) < 40:
        raise ValueError('Selected window has fewer than 40 scans')
    first = selected[0][0]
    digest = hashlib.sha256()
    for timestamp, payload in selected:
        digest.update(str(timestamp).encode() + b'\0' + payload)
    return [(timestamp - first, payload) for timestamp, payload in selected], dict(
        bag=str(bag), files=[str(f) for f in files], scans=len(selected),
        start_from_bag_seconds=start, requested_duration_seconds=duration,
        replay_duration_seconds=(selected[-1][0] - first) / 1e9,
        selected_input_sha256=digest.hexdigest())


def git_module(root, revision, name, registry=None):
    source = subprocess.check_output(['git', 'show', revision + ':' + PACKAGE + name + '.py'], cwd=root)
    fullname = ('f1tenth_stack.' + name) if name != 'agent_node' else '_audit_agent_' + revision
    module = types.ModuleType(fullname)
    module.__file__ = str(Path(root) / (PACKAGE + name + '.py'))
    sys.modules[fullname] = module
    exec(compile(source, '<git:' + revision + ':' + name + '>', 'exec'), module.__dict__)
    if registry is not None:
        registry[name] = hashlib.sha256(source).hexdigest()
    return module


class PublisherTap:
    def __init__(self, publisher, owner, topic):
        self.publisher, self.owner, self.topic = publisher, owner, topic

    def publish(self, message):
        before = time.monotonic_ns()
        self.publisher.publish(message)
        after = time.monotonic_ns()
        sample = self.owner.audit_current
        if sample is not None and stamp_ns(message) == sample['stamp_ns']:
            key = self.topic.rsplit('/', 1)[-1]
            sample[key + '_publish_start_ns'] = before
            sample[key + '_publish_end_ns'] = after
            sample[key + '_command'] = [float(message.drive.steering_angle), float(message.drive.speed)]

    def __getattr__(self, name):
        return getattr(self.publisher, name)


def instrument_agent(base):
    """Observe original callbacks without replacing their decisions or clocks."""
    class AuditAgent(base):
        def __init__(self):
            self.audit_samples, self.audit_current = [], None
            super().__init__()
            if not self.dry_run or self.drive_pub is not None:
                raise RuntimeError('Audit requires dry_run and no drive publisher')
            if self.params['keyboard_control'] or self.params['enable_speed_limiter']:
                raise RuntimeError('Unexpected audit parameter overrides')
            if self.params['left_turn_assist'] or self.params['response_compensation_file']:
                raise RuntimeError('Unexpected assist or response compensation')
            original = self.policy_runtime.predict
            def timed_predict(scan, now):
                before = time.monotonic_ns()
                try:
                    return original(scan, now)
                finally:
                    if self.audit_current is not None:
                        self.audit_current['predict_start_ns'] = before
                        self.audit_current['predict_end_ns'] = time.monotonic_ns()
            self.policy_runtime.predict = timed_predict

        def create_publisher(self, message_type, topic, qos, **kwargs):
            if topic.lstrip('/') in ('parameter_events', 'rosout'):
                return super().create_publisher(message_type, topic, qos, **kwargs)
            if topic not in ALLOWED_PUBLISHERS:
                raise RuntimeError('Publisher blocked by audit: ' + topic)
            actual = super().create_publisher(message_type, topic, qos, **kwargs)
            return PublisherTap(actual, self, topic)

        def getObs(self, scan):
            before = time.monotonic_ns()
            try:
                return super().getObs(scan)
            finally:
                if self.audit_current is not None:
                    self.audit_current['preprocess_start_ns'] = before
                    self.audit_current['preprocess_end_ns'] = time.monotonic_ns()

        def scan_callback(self, scan):
            sample = dict(stamp_ns=stamp_ns(scan), callback_entry_ns=time.monotonic_ns())
            self.audit_current = sample
            try:
                super().scan_callback(scan)
            finally:
                sample['callback_exit_ns'] = time.monotonic_ns()
                self.audit_samples.append(sample)
                self.audit_current = None
    return AuditAgent


def agent_worker(args):
    import rclpy
    sys.path.insert(0, str(args.project_root / 'src/f1tenth_ros/f1tenth_stack'))
    hashes = {}
    for name in ('policy_input', 'speed_limiter', 'left_turn_assist',
                 'response_compensation', 'standalone_policy'):
        git_module(args.project_root, args.revision, name, hashes)
    module = git_module(args.project_root, args.revision, 'agent_node', hashes)
    overrides = dict(
        project_root=str(args.project_root), policy_file=str(args.project_root / POLICY),
        device=args.device, dry_run=True, keyboard_control=False,
        speed_limit=args.cap, enable_speed_limiter=False, left_turn_assist=False,
        max_acceleration=6., max_deceleration=6., scan_timeout=.2,
        scan_topic=TOPICS['input_scan'], prediction_topic=TOPICS['prediction'],
        command_preview_topic=TOPICS['preview'], nominal_command_topic=TOPICS['nominal'],
        compensated_candidate_topic=TOPICS['candidate'], control_topic=TOPICS['control'],
        drive_topic=PREFIX + 'drive_disabled')
    ros_args = ['--ros-args', '-r', '__ns:=/runtime_audit']
    for key, value in overrides.items():
        if type(value) is bool:
            value = str(value).lower()
        ros_args += ['-p', key + ':=' + str(value)]
    rclpy.init(args=ros_args)
    node = None
    try:
        node = instrument_agent(module.AgentNode)()
        write_json(args.ready, dict(ready=True, source_sha256=hashes))
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            samples = node.audit_samples
            startup = node.policy_runtime.startup_stats
            write_json(args.worker_output, dict(revision=args.revision, source_sha256=hashes,
                parameters=node.params, startup=startup, samples=samples,
                runtime=dict(torch=module.torch.__version__, device=str(node.device),
                    backend=getattr(node.policy_runtime, 'backend', 'torchscript'),
                    cuda_device=(module.torch.cuda.get_device_name(node.device)
                                 if node.device.type == 'cuda' else None)),
                drive_publisher_created=False))
            if rclpy.ok():
                node.stop()
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


def feed_worker(args):
    import rclpy
    from rclpy.node import Node
    from rclpy.qos import QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
    from rclpy.serialization import deserialize_message
    from sensor_msgs.msg import LaserScan
    from ackermann_msgs.msg import AckermannDriveStamped
    scans, provenance = bag_scans(args.bag, args.start, args.duration)
    messages = [deserialize_message(payload, LaserScan) for _, payload in scans]
    rclpy.init(args=[])
    node = Node('replay', namespace='/runtime_audit')
    qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE)
    publisher = node.create_publisher(LaserScan, TOPICS['input_scan'], qos)
    observed = {}
    def received(kind):
        def callback(message):
            observed.setdefault(stamp_ns(message), {})[kind + '_receive_ns'] = time.monotonic_ns()
        return callback
    subscriptions = [node.create_subscription(LaserScan, TOPICS['input_scan'], received('scan'), qos_profile_sensor_data)]
    subscriptions += [node.create_subscription(AckermannDriveStamped, TOPICS[key], received(key), 100)
                      for key in ('prediction', 'preview')]
    sent = []
    try:
        deadline = time.monotonic() + 15.
        while publisher.get_subscription_count() < 2:
            if time.monotonic() > deadline:
                raise RuntimeError('Agent and observer scan subscriptions were not discovered')
            rclpy.spin_once(node, timeout_sec=.05)
        until = time.monotonic() + .3
        while time.monotonic() < until:
            rclpy.spin_once(node, timeout_sec=.01)
        allowed_nodes = {('agent_node', '/runtime_audit'), ('replay', '/runtime_audit')}
        unexpected = set(node.get_node_names_and_namespaces()) - allowed_nodes
        if unexpected:
            raise RuntimeError('Audit ROS domain is in use by other nodes: ' + repr(unexpected))
        origin = time.monotonic_ns()
        for index, ((relative_ns, _), message) in enumerate(zip(scans, messages)):
            target = origin + relative_ns
            while time.monotonic_ns() < target:
                remaining = (target - time.monotonic_ns()) / 1e9
                rclpy.spin_once(node, timeout_sec=max(0., min(.02, remaining)))
            message.header.stamp = node.get_clock().now().to_msg()
            before = time.monotonic_ns()
            publisher.publish(message)
            sent.append(dict(index=index, stamp_ns=stamp_ns(message), publish_ns=before,
                             target_ns=target, publish_end_ns=time.monotonic_ns()))
            rclpy.spin_once(node, timeout_sec=0.)
        until = time.monotonic() + 1.
        while time.monotonic() < until:
            rclpy.spin_once(node, timeout_sec=.01)
        write_json(args.worker_output, dict(provenance=provenance, sent=sent,
            observed={str(key): value for key, value in observed.items()}))
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


def summarize(feed, agent):
    sent = feed['sent']
    by_stamp = {row['stamp_ns']: row for row in agent['samples']}
    publish_times = [row['publish_ns'] for row in sent]
    stages = {}
    matched = rejected = 0
    for source in sent[8:]:  # Exclude startup inputs, keeping them in raw files.
        key = source['stamp_ns']
        sample = by_stamp.get(key)
        spy = feed['observed'].get(str(key), {})
        values = dict(publisher_lateness_ms=(source['publish_ns'] - source['target_ns']) / 1e6)
        if sample:
            matched += 1
            values['publish_to_callback_ms'] = (sample['callback_entry_ns'] - source['publish_ns']) / 1e6
            values['callback_total_ms'] = (sample['callback_exit_ns'] - sample['callback_entry_ns']) / 1e6
            for name in ('preprocess', 'predict'):
                if name + '_end_ns' in sample:
                    values[name + '_ms'] = (sample[name + '_end_ns'] - sample[name + '_start_ns']) / 1e6
            if 'preview_publish_end_ns' in sample:
                end = sample['preview_publish_end_ns']
                values['callback_to_command_publish_ms'] = (end - sample['callback_entry_ns']) / 1e6
                values['publish_to_command_publish_ms'] = (end - source['publish_ns']) / 1e6
                values['newer_scans_at_command'] = max(0, bisect.bisect_right(publish_times, end) - source['index'] - 1)
                if 'predict_end_ns' in sample:
                    values['predict_end_to_command_ms'] = (end - sample['predict_end_ns']) / 1e6
            else:
                rejected += 1
        if 'preview_receive_ns' in spy:
            values['publish_to_observed_command_ms'] = (spy['preview_receive_ns'] - source['publish_ns']) / 1e6
            if 'scan_receive_ns' in spy:
                values['observer_scan_to_command_ms'] = (spy['preview_receive_ns'] - spy['scan_receive_ns']) / 1e6
        for name, value in values.items():
            stages.setdefault(name, []).append(value)
    pacing = distribution(stages.get('publisher_lateness_ms', []))
    return dict(input_count=len(sent), excluded_initial_inputs=8,
        callback_count=len(agent['samples']), matched_callbacks_after_exclusion=matched,
        callbacks_without_matching_command_after_exclusion=rejected,
        unobserved_command_count=sum(str(row['stamp_ns']) not in feed['observed'] or
            'preview_receive_ns' not in feed['observed'][str(row['stamp_ns'])] for row in sent),
        stages={key: distribution(values) for key, values in stages.items()},
        replay_pacing_p95_lateness_under_5ms=(pacing['p95'] <= 5. if pacing else False),
        callback_over_25ms_fraction=(sum(v > 25. for v in stages['callback_total_ms']) / len(stages['callback_total_ms'])
                                   if stages.get('callback_total_ms') else None))


def hardware_snapshot():
    result = {}
    for pattern in ('/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_*_freq',
                    '/sys/class/devfreq/*/*_freq', '/sys/class/thermal/thermal_zone*/temp'):
        import glob
        for path in sorted(glob.glob(pattern)):
            try:
                result[path] = Path(path).read_text().strip()
            except OSError:
                pass
    return result


def stop_process(process):
    if process is not None and process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGINT)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=8.)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()


def audit(args):
    args.output.mkdir(parents=True, exist_ok=False)
    scans, provenance = bag_scans(args.bag, args.start, args.duration)
    policy_hash = hashlib.sha256((args.project_root / POLICY).read_bytes()).hexdigest()
    if policy_hash != EXPECTED_POLICY:
        raise ValueError('Original Model24 exit policy SHA mismatch')
    revisions = [args.old, args.new, args.new, args.old]
    commits = {revision: subprocess.check_output(
        ['git', 'rev-parse', '--verify', revision + '^{commit}'], cwd=args.project_root).decode().strip()
        for revision in revisions[:2]}
    environment = dict(os.environ, ROS_DOMAIN_ID=str(args.domain_id),
                       OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
    report = dict(completed=False, scope='Isolated ROS replay; no hardware nodes or drive publishers',
        physical_vehicle_validated=False, policy_sha256=policy_hash, input=provenance,
        device=args.device, speed_cap_mps=args.cap, ros_domain_id=args.domain_id, commits=commits,
        hardware_before=hardware_snapshot(), trials=[],
        environment={key: environment.get(key) for key in ('ROS_DOMAIN_ID', 'RMW_IMPLEMENTATION',
            'ROS_LOCALHOST_ONLY', 'OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
            'CUDA_VISIBLE_DEVICES', 'CUDA_LAUNCH_BLOCKING', 'CUDA_MODULE_LOADING')},
        limits=['No LiDAR Ethernet acquisition, VESC/odometry/mux workload or rosbag recorder load.',
                'Recorded receipt spacing is replayed; headers are rebased to the current ROS clock.',
                'Publish-to-callback includes DDS transport and process scheduling; it is not pure queue time.',
                'Callback timestamps are observed; controller dt and outputs are not forced to identical values.',
                'Keyboard is disabled and dry_run forced; this does not reproduce heartbeat handling.',
                'Instrumentation adds small measurement overhead, equally for both versions.',
                'No runtime, policy, calibration, power mode or clock settings are modified.'])
    common = [sys.executable, str(Path(__file__).resolve()), '--project-root', str(args.project_root),
              '--bag', str(args.bag), '--start', str(args.start), '--duration', str(args.duration),
              '--device', args.device, '--cap', str(args.cap)]
    active_agent = active_feed = None
    try:
        for order, revision in enumerate(revisions, 1):
            trial = args.output / ('%d_%s' % (order, revision))
            trial.mkdir()
            ready, agent_file, feed_file = trial / 'ready.json', trial / 'agent.json', trial / 'feed.json'
            print('ROS replay %d/4: %s; loading policy (no vehicle commands)' % (order, revision), flush=True)
            with (trial / 'agent.log').open('w') as agent_log, (trial / 'feed.log').open('w') as feed_log:
                active_agent = subprocess.Popen(common + ['--role', 'agent', '--revision', revision,
                    '--ready', str(ready), '--worker-output', str(agent_file)], env=environment,
                    stdout=agent_log, stderr=subprocess.STDOUT, start_new_session=True)
                deadline = time.monotonic() + 90.
                while not ready.exists():
                    if active_agent.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError('Agent startup failed or timed out; inspect ' + str(trial / 'agent.log'))
                    time.sleep(.1)
                active_feed = subprocess.Popen(common + ['--role', 'feed', '--worker-output', str(feed_file)],
                    env=environment, stdout=feed_log, stderr=subprocess.STDOUT, start_new_session=True)
                try:
                    code = active_feed.wait(timeout=args.duration + 30.)
                finally:
                    stop_process(active_feed)
                    stop_process(active_agent)
                if code != 0 or not feed_file.is_file() or not agent_file.is_file():
                    raise RuntimeError('Replay worker failed; inspect logs in ' + str(trial))
            feed, agent = json.loads(feed_file.read_text()), json.loads(agent_file.read_text())
            if feed['provenance']['selected_input_sha256'] != provenance['selected_input_sha256']:
                raise RuntimeError('Replay inputs changed between trials')
            result = dict(order=order, revision=revision, source_sha256=agent['source_sha256'],
                          runtime=agent['runtime'], startup=agent['startup'],
                          **summarize(feed, agent))
            if result['matched_callbacks_after_exclusion'] < 20:
                raise RuntimeError('Too few matching agent callbacks; inspect ' + str(trial))
            report['trials'].append(result)
            write_json(trial / 'summary.json', result)
            parts = []
            for key in ('publish_to_callback_ms', 'preprocess_ms', 'predict_ms',
                        'observer_scan_to_command_ms', 'newer_scans_at_command'):
                value = result['stages'].get(key)
                parts.append('%s=%s' % (key, 'missing' if value is None else '%.2f/%.2f' % (value['median'], value['p95'])))
            print(revision + ' median/p95: ' + ' | '.join(parts), flush=True)
            if not result['replay_pacing_p95_lateness_under_5ms']:
                print('Replay publisher was delayed >5ms at p95; inspect publisher_lateness_ms before comparing runtimes.', flush=True)
            active_agent = active_feed = None
        report['completed'] = True
    except BaseException as exc:
        report['error'] = type(exc).__name__ + ': ' + str(exc)
        raise
    finally:
        stop_process(active_feed)
        stop_process(active_agent)
        report['hardware_after'] = hardware_snapshot()
        write_json(args.output / 'summary.json', report)
        print('Report: ' + str(args.output / 'summary.json'), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root', type=Path, default=Path.cwd())
    parser.add_argument('--bag', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--old', default='502b628')
    parser.add_argument('--new', default='7f5ce87')
    parser.add_argument('--device', choices=('cpu', 'cuda:0'), default='cuda:0')
    parser.add_argument('--cap', type=float, default=6.)
    parser.add_argument('--start', type=float, default=4.3)
    parser.add_argument('--duration', type=float, default=12.)
    parser.add_argument('--domain-id', type=int, default=87)
    parser.add_argument('--role', choices=('audit', 'agent', 'feed'), default='audit', help=argparse.SUPPRESS)
    parser.add_argument('--revision', help=argparse.SUPPRESS)
    parser.add_argument('--ready', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--worker-output', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.project_root = args.project_root.expanduser().resolve()
    args.bag = args.bag.expanduser().resolve()
    if not (0 < args.cap <= 8 and 0 <= args.start and .5 <= args.duration <= 60 and 0 <= args.domain_id <= 100):
        parser.error('Invalid speed cap, time window or ROS domain')
    if args.role == 'audit':
        if args.output is None:
            parser.error('--output is required')
        args.output = args.output.expanduser().resolve()
        audit(args)
    elif args.role == 'agent':
        agent_worker(args)
    else:
        feed_worker(args)


if __name__ == '__main__':
    main()
