"""Two-terminal final-map operation (final_k9map L-D), optional recording and USB diagnostics.

Copy of k9_trial/tools/race.py (unchanged there). Differences: the policy is a registered final model (release_final.json,
--model), and by default the agent node runs through final_k9map/deploy/agent_closestop.sh (unchanged node code + close-range
stop in the left-assist slot); --no-closestop runs the plain K9 node. Vehicle configs are the K9 trial files.
This supervisor sends only stop controls.
"""
import argparse
from collections import deque
from datetime import datetime
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[3]
TRIAL = ROOT/'k9_trial'
DEPLOY = ROOT/'final_k9map/deploy'
LOCAL = DEPLOY/'local'
WRAPPER = DEPLOY/'agent_closestop.sh'
PORT = Path('/dev/sensors/vesc')
PYTHON = Path.home()/'venv/torch210/bin/python'
CAP = 8.0
DEVICE = 'cpu'
from final_profile import checked_cap, checked_rate, model as final_model
TOPICS = ['/scan', '/agent/prediction', '/agent/nominal_command',
          '/agent/command_preview', '/agent/compensated_candidate',
          '/agent/assist_status', '/agent/control', '/drive', '/ackermann_cmd',
          '/commands/motor/speed', '/commands/servo/position', '/sensors/core',
          '/sensors/servo_position_command', '/odom', '/tf', '/tf_static',
          '/rosout', '/parameter_events', '/diagnostics']


def say(message):
    print(message, flush=True)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n')
    temporary.replace(path)


def boot_id():
    return Path('/proc/sys/kernel/random/boot_id').read_text().strip()


def number_label(value):
    text = str(float(value))
    return text[:-2] if text.endswith('.0') else text


def vesc_check(port=PORT, device_root=Path('/dev')):
    acm = sorted(str(p) for p in device_root.glob('ttyACM*'))
    if not port.exists():
        if acm:
            raise RuntimeError('VESC USB는 보이지만 /dev/sensors/vesc 경로가 없습니다: '+', '.join(acm)+
                               '\nudev 연결 규칙을 확인하세요. 임의의 ttyACM으로 바꾸지 마세요.')
        raise RuntimeError('VESC USB 장치 없음 (/dev/ttyACM* 없음). 차량/VESC 전원과 USB 케이블을 다시 확인하세요.')
    if not stat.S_ISCHR(port.stat().st_mode):
        raise RuntimeError('VESC 경로가 직렬 장치가 아닙니다: '+str(port))
    if not os.access(str(port), os.R_OK | os.W_OK):
        raise RuntimeError('VESC 접근 권한 없음: '+str(port)+'\n확인: id; ls -l /dev/sensors/vesc /dev/ttyACM*')
    return str(port.resolve())


def conflicts(proc_root=Path('/proc')):
    names = {'agent_node', 'agent_keyboard', 'urg_node_driver', 'vesc_driver_node',
             'ackermann_to_vesc_node', 'vesc_to_odom_node', 'ackermann_mux',
             'trial_policy', 'trial_guard', 'model25_agent', 'agent_closestop.py'}
    found = []
    for path in proc_root.glob('[0-9]*/cmdline'):
        try:
            args = path.read_bytes().decode(errors='replace').split('\0')
            if not any(Path(a).name in names for a in args if a):
                continue
            state = next(line.split()[1] for line in (path.parent/'status').read_text().splitlines()
                         if line.startswith('State:'))
            if state != 'Z':
                found.append(dict(pid=int(path.parent.name), state=state, command=' '.join(args).strip()))
        except (OSError, StopIteration):
            continue
    return found


def environment_check(label):
    from ament_index_python.packages import get_package_prefix
    from final_profile import verify_files
    verify_files(label)
    for pkg in ('f1tenth_stack', 'vesc_driver', 'vesc_ackermann', 'vesc_msgs', 'ackermann_mux'):
        if (ROOT/'install').resolve() not in Path(get_package_prefix(pkg)).resolve().parents:
            raise RuntimeError('다른 작업 폴더의 ROS 패키지가 섞였습니다: '+pkg)
    for name in ('agent_node', 'standalone_policy', 'policy_input', 'speed_limiter'):
        spec = importlib.util.find_spec('f1tenth_stack.'+name)
        expected = ROOT/'src/f1tenth_ros/f1tenth_stack/f1tenth_stack'/(name+'.py')
        if spec is None or Path(spec.origin).resolve() != expected.resolve():
            raise RuntimeError('설치된 Python 실행기가 기준 K9 소스를 참조하지 않습니다: '+name)


def preflight(speed=CAP, label=None, closestop=True):
    """Reuse only a passed, same-boot/current-runtime receipt, at most 12h old."""
    from final_profile import runtime_digest
    label, policy, POLICY_SHA = final_model(label)
    fingerprint = runtime_digest(label)
    speed = checked_cap(speed); cs = 'on' if closestop else 'off'
    receipt = LOCAL/('race_preflight_%s_cs%s_%s_cpu.json'%(label, cs, number_label(speed)))
    key = dict(boot_id=boot_id(), runtime_digest=fingerprint,
               interpreter=str(PYTHON.resolve()), policy_sha256=POLICY_SHA, closestop=cs)
    cache = LOCAL/('race_check_cache_%s_cs%s_%s_cpu.json'%(label, cs, number_label(speed)))
    try:
        stored = json.loads(cache.read_text())
        report = json.loads(receipt.read_text())
        if (stored == key and report.get('passed') is True
                and report.get('runtime_digest') == fingerprint
                and report.get('policy_sha256') == POLICY_SHA
                and report.get('requested_device') == DEVICE
                and report.get('selected_device') == DEVICE
                and report.get('cap_mps') == speed and report.get('closestop') == cs
                and 0 <= time.time()-report.get('created_unix', 0) <= 12*3600):
            say('[OK] 이번 부팅의 동일 모델/CPU 검사 재사용 (반복 벤치마크 생략)')
            return receipt
    except (OSError, ValueError):
        pass
    say('[CHECK] 모델 %s · 근접정지 %s 검사 중 (출력 범위, 정지 자체시험, CPU p95 ≤25ms). 결과는 파일로 저장합니다.'%(label, cs))
    LOCAL.mkdir(parents=True, exist_ok=True)
    with (LOCAL/'race_preflight.log').open('w') as log:
        result = subprocess.run([str(PYTHON), str(DEPLOY/'tools/preflight_final.py'), '--model', label,
            '--cap', str(speed), '--closestop', cs, '--output', str(receipt)],
            stdout=log, stderr=subprocess.STDOUT, timeout=90)
    report = json.loads(receipt.read_text()) if receipt.is_file() else {}
    if result.returncode or not report.get('passed'):
        raise RuntimeError('최종 모델 검사 실패: '+report.get('failure', '로그 확인')+
                           '\n'+str(LOCAL/'race_preflight.log'))
    save(cache, key)
    say('[OK] CPU 계산시간 p95 %.2fms'%report['timing']['p95_ms'])
    return receipt


def launch_command(deceleration=7., speed=CAP, acceleration=4., label=None, closestop=True):
    speed, acceleration, deceleration = checked_cap(speed), checked_rate(acceleration), checked_rate(deceleration)
    label, policy, _ = final_model(label)
    return ['ros2', 'launch', 'f1tenth_stack', 'bringup_launch.py',
        'project_root:='+str(ROOT), 'agent_python:='+str(WRAPPER if closestop else PYTHON),
        'agent_device:=cpu', 'agent_backend:=torchscript',
        'policy_file:='+str(policy),
        'agent_config:='+str(TRIAL/'configs/agent.yaml'),
        'vesc_config:='+str(TRIAL/'configs/vesc.yaml'),
        'sensors_config:='+str(TRIAL/'configs/sensors.yaml'),
        'mux_config:='+str(TRIAL/'configs/mux.yaml'),
        'speed_limit:='+str(speed), 'max_acceleration:='+str(acceleration), 'max_deceleration:='+str(deceleration),
        'enable_agent:=true', 'enable_speed_limiter:=true',
        'left_turn_assist:=false', 'keyboard_control:=true', 'dry_run:=false']


def failed_node(log_path):
    """Launch can stay alive after a critical child dies; surface that promptly."""
    text = log_path.read_text(errors='replace')[-24000:]
    match = re.search(r'\[((?:vesc_driver_node|urg_node_driver|agent_node|ackermann_to_vesc_node|vesc_to_odom_node|ackermann_mux)-\d+)\]: process has (?:died|finished)', text)
    return match.group(1) if match else None


def terminate_group(child):
    if child is None:
        return
    def alive():
        # Also find descendants if ros2 launch itself already exited.
        for path in Path('/proc').glob('[0-9]*/stat'):
            try:
                fields = path.read_text().rsplit(')', 1)[1].split()
                if int(fields[2]) == child.pid and fields[0] != 'Z':
                    return True
            except (OSError, ValueError, IndexError):
                continue
        return False
    # A suspended Ctrl+Z job must resume to handle the queued shutdown signal.
    for sig, timeout in ((signal.SIGINT, 15), (signal.SIGTERM, 3), (signal.SIGKILL, 2)):
        try:
            os.killpg(child.pid, sig)
            os.killpg(child.pid, signal.SIGCONT)
            deadline = time.monotonic()+timeout
            while alive() and time.monotonic() < deadline:
                child.poll()
                time.sleep(.05)
            if not alive():
                child.wait(timeout=.5)
                return
        except ProcessLookupError:
            return
        except subprocess.TimeoutExpired:
            continue


def monitor_type():
    """ROS imports stay lazy so USB diagnostics work even before build/setup."""
    import rclpy
    from rclpy.node import Node
    from rclpy.qos import QoSProfile, qos_profile_sensor_data
    from sensor_msgs.msg import LaserScan
    from vesc_msgs.msg import VescStateStamped
    from ackermann_msgs.msg import AckermannDriveStamped
    from std_msgs.msg import String
    from rcl_interfaces.srv import GetParameters
    import yaml
    from final_profile import check_agent

    class Monitor(Node):
        def __init__(self, deceleration=7., speed=CAP, acceleration=4., policy=None):
            super().__init__('final_race_monitor_'+uuid.uuid4().hex[:8])
            self.policy = policy
            self.deceleration = deceleration
            self.speed, self.acceleration = speed, acceleration
            self.received = {}
            self.counts = {}
            self.discarded_stale = {}
            self.last_source_age = {}
            self.issue = None
            self.voltage = None
            self.scan_samples = deque(maxlen=80)
            self.stop_publisher = self.create_publisher(String, '/agent/control', 1)
            latest_qos = QoSProfile(depth=1, reliability=qos_profile_sensor_data.reliability,
                                   durability=qos_profile_sensor_data.durability)
            self.subscriptions_kept = [
                self.create_subscription(LaserScan, '/scan', self.scan, latest_qos),
                self.create_subscription(VescStateStamped, '/sensors/core', self.core, latest_qos),
                self.create_subscription(AckermannDriveStamped, '/drive', self.drive, latest_qos)]
            agent = yaml.safe_load((TRIAL/'configs/agent.yaml').read_text())['agent_node']['ros__parameters']
            agent.update(device='cpu', speed_limit=float(speed), dry_run=False, policy_file=str(policy),
                         max_deceleration=float(deceleration), max_acceleration=float(acceleration))
            vehicle = yaml.safe_load((TRIAL/'configs/vesc.yaml').read_text())['/**']['ros__parameters']
            self.expected = {'/agent_node': agent,
                '/ackermann_to_vesc_node': {k: vehicle[k] for k in ('speed_to_erpm_gain', 'speed_to_erpm_offset', 'steering_angle_to_servo_gain', 'steering_angle_to_servo_offset')},
                '/vesc_to_odom_node': {k: vehicle[k] for k in ('speed_to_erpm_gain', 'speed_to_erpm_offset')},
                '/vesc_driver_node': {k: vehicle[k] for k in ('port', 'speed_max', 'speed_min')}}
            self.parameter_clients = {n: self.create_client(GetParameters, n+'/get_parameters') for n in self.expected}
            self.pending = {}
            self.actual = {}

        def seen(self, topic, msg, max_age):
            age = (self.get_clock().now().nanoseconds-msg.header.stamp.sec*10**9-msg.header.stamp.nanosec)/1e9
            self.last_source_age[topic] = age
            if not -.1 <= age <= max_age:
                # An old queued sample must not poison the entire session,
                # and must never refresh the healthy-data watchdog either.
                self.discarded_stale[topic] = self.discarded_stale.get(topic, 0)+1
                return False
            self.received[topic] = time.monotonic()
            self.counts[topic] = self.counts.get(topic, 0)+1
            return True

        def scan(self, msg):
            self.seen('/scan', msg, .2)
            self.scan_samples.append(time.monotonic())
            if len(msg.ranges) != 1081:
                self.issue = '라이다 포인트 수가 기준1081과 다릅니다: '+str(len(msg.ranges))

        def core(self, msg):
            self.seen('/sensors/core', msg, 1.)
            self.voltage = msg.state.voltage_input
            if msg.state.fault_code:
                self.issue = 'VESC fault_code='+str(msg.state.fault_code)

        def drive(self, msg):
            # The frozen K9 publishes zero commands, but no predictions, before
            # L and after S. Command heartbeat proves the warmed-up node runs.
            self.seen('/drive', msg, .2)

        def get_parameters_once(self):
            for name, client in self.parameter_clients.items():
                if name not in self.pending and client.service_is_ready():
                    req = GetParameters.Request()
                    req.names = list(self.expected[name])
                    self.pending[name] = client.call_async(req)
                future = self.pending.get(name)
                if name in self.actual or future is None or not future.done():
                    continue
                values = future.result().values
                fields = {1: 'bool_value', 2: 'integer_value', 3: 'double_value', 4: 'string_value'}
                actual = {key: getattr(value, fields[value.type], None) if value.type in fields else None
                          for key, value in zip(self.expected[name], values)}
                for key, expected in self.expected[name].items():
                    if type(actual.get(key)) is not type(expected) or actual[key] != expected:
                        raise RuntimeError('실제 설정 불일치: %s/%s=%r (기준 %r)'%(name, key, actual.get(key), expected))
                if name == '/agent_node':
                    check_agent(actual, self.speed, self.policy, max_deceleration=self.deceleration,
                                max_acceleration=self.acceleration)
                self.actual[name] = actual

        def stop(self):
            msg = String()
            msg.data = 'stop'
            self.stop_publisher.publish(msg)

        def health(self, ready=False):
            if self.issue:
                raise RuntimeError(self.issue)
            if not PORT.exists():
                raise RuntimeError('VESC USB 연결이 끊겼습니다: /dev/sensors/vesc 없음')
            now = time.monotonic()
            missing = [topic for topic, timeout in (('/scan', .2), ('/sensors/core', 1.), ('/drive', .2))
                       if now-self.received.get(topic, -1e9) > timeout or self.counts.get(topic, 0) < 4]
            if missing and ready:
                raise RuntimeError('실제 데이터 수신 끊김: '+', '.join(missing))
            return missing

        def endpoints_ready(self):
            for topic in ('/scan', '/sensors/core', '/drive'):
                count = self.count_publishers(topic)
                if count > 1:
                    raise RuntimeError('중복 publisher: '+topic)
                if count != 1:
                    return False
            return True

    return rclpy, Monitor


def spin_latest(rclpy, node):
    # Drain the three latest topic samples and parameter replies before checking
    # health. A paused observer must not check one topic while others are queued.
    rclpy.spin_once(node, timeout_sec=.05)
    for _ in range(7):
        rclpy.spin_once(node, timeout_sec=0.)


def start(deceleration=7., speed=CAP, acceleration=4., label=None, closestop=True):
    speed, acceleration, deceleration = checked_cap(speed), checked_rate(acceleration), checked_rate(deceleration)
    label, policy, _ = final_model(label)
    from final_profile import checked_model_cap
    status = checked_model_cap(label, speed)
    if status:
        say('[INFO] 모델 %s 상태: %s'%(label, status))
    command = launch_command(deceleration, speed, acceleration, label, closestop)
    LOCAL.mkdir(parents=True, exist_ok=True)
    with (LOCAL/'race.lock').open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('final start가 이미 실행 중입니다. 기존 start 창을 사용하세요.')
        say('[OK] VESC USB: '+vesc_check())
        running = conflicts()
        if running:
            raise RuntimeError('기존 주행/키보드 프로세스를 Ctrl+C로 종료하세요. T는 종료가 아닌 일시정지입니다:\n'+
                               '\n'.join('%(pid)s [%(state)s] %(command)s'%p for p in running))
        environment_check(label)
        if not PYTHON.is_file():
            raise RuntimeError('PyTorch 실행기 없음: '+str(PYTHON))
        receipt = preflight(speed, label, closestop)
        session_name = datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+str(os.getpid())
        settings = LOCAL/'sessions'/session_name
        settings.mkdir(parents=True)
        for file in ('agent.yaml', 'vesc.yaml', 'sensors.yaml', 'mux.yaml'):
            shutil.copy2(TRIAL/'configs'/file, settings/file)
        for file in ('release.json', 'runtime_base.json'):
            shutil.copy2(TRIAL/file, settings/file)
        shutil.copy2(DEPLOY/'release_final.json', settings/'release_final.json')
        shutil.copy2(receipt, settings/'preflight.json')
        state = dict(pid=os.getpid(), boot_id=boot_id(), ready=False, bag=None, settings=str(settings),
                     cap_mps=speed, requested_device=DEVICE, ros_domain_id=2, model=label, policy_file=str(policy),
                     closestop='on' if closestop else 'off',
                     acceleration_mps2=acceleration, deceleration_mps2=deceleration,
                     policy_sha256=json.loads(receipt.read_text())['policy_sha256'],
                     runtime_digest=json.loads(receipt.read_text())['runtime_digest'],
                     observed_agent_device_parameter=DEVICE,
                     launch_command=command, created_unix=time.time())
        for filename, cmd in (('git_commit.txt', ['git', 'rev-parse', 'HEAD']),
                              ('power_mode.txt', ['nvpmodel', '-q']),
                              ('clocks.txt', ['jetson_clocks', '--show'])):
            try:
                result = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True, timeout=2)
                text = result.stdout
            except (OSError, subprocess.SubprocessError) as exc:
                text = '상태 조회 실패 (설정은 변경하지 않음): '+str(exc)
            (settings/filename).write_text(text)
        session = LOCAL/'race_session.json'
        save(session, state)
        rclpy, Monitor = monitor_type()
        node = None
        launch = None
        reason = 'operator_interrupt'
        try:
            rclpy.init()
            node = Monitor(deceleration, speed, acceleration, policy)
            with (settings/'launch.log').open('w') as launch_log:
                launch = subprocess.Popen(command, cwd=str(ROOT), stdout=launch_log,
                    stderr=subprocess.STDOUT, start_new_session=True)
                say('[WAIT] VESC 통신 / 라이다 / 모델 %s 로딩 확인 중... (녹화 없음)'%label)
                say('로그: '+str(settings/'launch.log'))
                beginning = last_notice = last_save = time.monotonic()
                last_log_check = beginning-1
                ready = False
                while rclpy.ok():
                    spin_latest(rclpy, node)
                    if launch.poll() is not None:
                        raise RuntimeError('주행 런치 종료. '+str(settings/'launch.log'))
                    missing = node.health(ready)
                    now = time.monotonic()
                    if now-last_log_check >= 1:
                        failed = failed_node(settings/'launch.log')
                        if failed:
                            raise RuntimeError('주요 노드 종료: '+failed+'; '+str(settings/'launch.log'))
                        last_log_check = now
                    if not ready:
                        node.get_parameters_once()
                        if not missing and len(node.actual) == 4 and node.endpoints_ready():
                            ready = True
                            for name, params in node.actual.items():
                                import yaml
                                (settings/(name.strip('/')+'.actual.yaml')).write_text(yaml.safe_dump({name.strip('/'): {'ros__parameters': params}}))
                            state.update(ready=True, updated_unix=time.time(), voltage=node.voltage,
                                         message_counts=node.counts, actual_parameters=node.actual)
                            save(session, state)
                            say('[READY] VESC %.1fV · 모델 %s CPU · 근접정지 %s · 상한%s / 가속%s / 감속%s · L 입력 대기'%(
                                node.voltage, label, 'on' if closestop else 'off', number_label(speed), number_label(acceleration), number_label(deceleration)))
                            say('다른 SSH 창: bash final_k9map/deploy/final.sh key  →  L 출발 / S 정지')
                            say('녹화는 선택: 별도 SSH 창에서 bash final_k9map/deploy/final.sh record')
                        elif now-beginning > 10 and '/sensors/core' in missing:
                            raise RuntimeError('VESC 실제 통신 없음 (10초). USB가 보여도 펌웨어 통신은 실패할 수 있습니다. '+str(settings/'launch.log'))
                        elif now-beginning > 10 and '/scan' in missing:
                            raise RuntimeError('라이다 실제 데이터 없음 (10초). '+str(settings/'launch.log'))
                        elif now-beginning > 90:
                            raise RuntimeError('90초 준비 시간 초과. 미수신: '+str(missing)+'; '+str(settings/'launch.log'))
                        elif now-last_notice > 5:
                            say('[WAIT] 미수신: '+(', '.join(missing) or '없음')+' / 실제 설정 %d/4 확인'%len(node.actual))
                            last_notice = now
                    if now-last_save > .5:
                        state.update(ready=ready, updated_unix=time.time(), voltage=node.voltage,
                                     message_counts=node.counts, actual_parameters=node.actual,
                                     discarded_stale_samples=getattr(node, 'discarded_stale', {}),
                                     last_source_age_s=getattr(node, 'last_source_age', {}))
                        save(session, state)
                        last_save = now
        except BaseException as exc:
            if not isinstance(exc, KeyboardInterrupt):
                reason = str(exc)
                say('[STOP] '+reason)
                if (settings/'launch.log').is_file():
                    say('--- 런치 마지막 로그 ---\n'+'\n'.join((settings/'launch.log').read_text(errors='replace').splitlines()[-12:]))
                raise
        finally:
            state.update(ready=False, stopped_unix=time.time(), stop_reason=reason)
            try:
                save(session, state)
            except OSError as exc:
                say('상태 파일 저장 실패: '+str(exc))
            try:
                if node is not None and rclpy.ok():
                    for _ in range(3):
                        node.stop()
                        rclpy.spin_once(node, timeout_sec=.05)
            except Exception as exc:
                say('ROS 정지 요청 전송 실패; 런치 프로세스를 종료합니다: '+str(exc))
            terminate_group(launch)
            if node is not None:
                node.destroy_node()
            if rclpy.ok():
                rclpy.shutdown()
            save(settings/'runtime.json', dict(state, profile='final_out',
                 limiter=True, physical_vehicle_validated=False))
            say('[STOPPED] 주행 런치 종료. 별도 녹화 창은 Ctrl+C로 마쳐 주세요.')
            say('설정·런치 로그: '+str(settings))


def live_session():
    state = json.loads((LOCAL/'race_session.json').read_text())
    if (state.get('boot_id') != boot_id() or not state.get('ready')
            or not 0 <= time.time()-state.get('updated_unix', 0) < 3):
        raise RuntimeError('start 창의 [READY]를 먼저 확인하세요.')
    os.kill(state['pid'], 0)
    return state


def record():
    state = live_session()
    speed = checked_cap(state.get('cap_mps', CAP))
    acceleration = checked_rate(state.get('acceleration_mps2', 4.))
    deceleration = checked_rate(state.get('deceleration_mps2', 7.))
    actual = state.get('actual_parameters', {}).get('/agent_node', {})
    for key, value in (('speed_limit', speed), ('max_acceleration', acceleration), ('max_deceleration', deceleration)):
        if actual.get(key, value) != value:
            raise RuntimeError('기록용 설정이 실제 주행과 다릅니다: '+key)
    name = ('drive_final_%s_cs%s_limit%s_a%s_d%s_cpu_'%(state.get('model'), state.get('closestop'), number_label(speed), number_label(acceleration), number_label(deceleration)))+datetime.now().strftime('%Y%m%d_%H%M%S')
    bag = Path.home()/name
    settings = Path(str(bag)+'_settings')
    if bag.exists() or settings.exists():
        raise RuntimeError('같은 시각의 기록 폴더가 있습니다. 잠시 후 재실행하세요.')
    source = Path(state['settings'])
    shutil.copytree(source, settings)
    save(settings/'runtime.json', dict(state, settings=str(settings), bag=str(bag),
         source_session_directory=str(source), recording_started_unix=time.time(),
         profile='final_out', cap_mps=speed, acceleration_mps2=acceleration, deceleration_mps2=deceleration, limiter=True,
         physical_vehicle_validated=False))
    say('[RECORD] '+str(bag))
    say('이 창에서 녹화 시작·topic 구독 메시지를 확인한 뒤 키보드 창에서 L을 누르세요.')
    say('녹화 종료는 이 창에서 Ctrl+C. 주행 준비/키보드와 독립된 명령입니다.')
    os.execvp('ros2', ['ros2', 'bag', 'record', '-o', str(bag)]+TOPICS)


def key():
    live_session()
    if any('agent_keyboard' in p['command'] for p in conflicts()):
        raise RuntimeError('키보드가 이미 실행 중입니다. 기존 키보드 창에서 L/S를 누르세요.')
    # Match the frozen environment/interpreter used by the existing console script.
    os.execvp('ros2', ['ros2', 'run', 'f1tenth_stack', 'agent_keyboard'])


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['start', 'check', 'key', 'record', 'vesc', 'list'])
    p.add_argument('--model', default=None, help='release_final.json에 등록된 모델 이름 (기본: default_model)')
    p.add_argument('--no-closestop', action='store_true', help='근접 정지 끄기 (기본: 켬)')
    p.add_argument('--speed', type=checked_cap, default=None, help='속도 상한 m/s (기본8, 범위1.1~8.9)')
    p.add_argument('--accel', type=checked_rate, default=None, help='가속 명령 제한 m/s² (기본4)')
    p.add_argument('--decel', type=checked_rate, default=None, help='감속 명령 제한 m/s² (기본7)')
    args = p.parse_args(argv)
    if args.action not in ('start', 'check') and (any(v is not None for v in (args.speed, args.accel, args.decel)) or args.model or args.no_closestop):
        p.error('모델·근접정지·속도·가감속 옵션은 start/check에서만 지정합니다. key/record는 현재 실행 설정을 사용합니다.')
    args.speed = CAP if args.speed is None else args.speed
    args.accel = 4. if args.accel is None else args.accel
    args.decel = 7. if args.decel is None else args.decel
    return args


def main():
    args = parse_args()
    previous_signals = {}
    if args.action == 'start':
        def stop_signal(signum, frame):
            raise KeyboardInterrupt
        # Never leave a foreground supervisor suspended while its launch lives.
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGTSTP):
            previous_signals[sig] = signal.signal(sig, stop_signal)
    try:
        if args.action == 'start':
            start(deceleration=args.decel, speed=args.speed, acceleration=args.accel, label=args.model, closestop=not args.no_closestop)
        elif args.action == 'check':
            label = final_model(args.model)[0]
            from final_profile import checked_model_cap
            status = checked_model_cap(label, checked_cap(args.speed))
            environment_check(label)
            say('[OK] 파일·설치 경로 확인: 모델 %s'%label)
            if status:
                say('[INFO] 모델 %s 상태: %s'%(label, status))
            say('[OK] 검사 결과: '+str(preflight(args.speed, label, not args.no_closestop)))
        elif args.action == 'key':
            key()
        elif args.action == 'record':
            record()
        elif args.action == 'vesc':
            say('[OK] VESC USB 경로/권한: '+vesc_check())
            say('USB 확인 완료. VESC 실제 통신은 start의 /sensors/core 수신으로 확인합니다.')
        else:
            bags = sorted((v for v in Path.home().glob('drive_final_*_limit*_a*_d*_*')
                          if v.is_dir() and not v.name.endswith('_settings')), key=lambda v: v.stat().st_mtime, reverse=True)
            for bag in bags[:5]:
                say(str(bag))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        say('[FAIL] '+str(exc))
        if args.action == 'vesc':
            say('USB 재연결 뒤에도 실패하면: sudo dmesg -T | tail -n 25')
        return 1
    except KeyboardInterrupt:
        say('[STOP] 준비를 취소했습니다.')
        return 130
    finally:
        for sig, previous in previous_signals.items():
            signal.signal(sig, previous)
    return 0


if __name__ == '__main__':
    sys.exit(main())
