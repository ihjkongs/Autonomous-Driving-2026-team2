#!/usr/bin/env python3
"""Verify isolated ROS packages and snapshot actual K9 launch parameters."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess

import yaml

from k9_profile import (ROOT, TRIAL, POLICY, POLICY_SHA, CALIBRATION, verify_files,
                     checked_cap, check_agent, check_vehicle, runtime_digest, PROFILE)


def run(args):
    return subprocess.check_output(args, text=True, timeout=30).strip()


def dump(node):
    options = ['--print'] if '--print' in run(['ros2', 'param', 'dump', '--help']) else []
    text = run(['ros2', 'param', 'dump', node]+options)
    value = yaml.safe_load(text)
    for key, params in value.items():
        if key.strip('/') == node.strip('/'):
            return params['ros__parameters'], text
    raise ValueError('No parameter dump for '+node)


def check_environment(no_running=False):
    verify_files()
    for pkg in ('f1tenth_stack', 'vesc_driver', 'vesc_msgs', 'vesc_ackermann', 'ackermann_mux'):
        prefix = Path(run(['ros2', 'pkg', 'prefix', pkg])).resolve()
        if not (ROOT/'install').resolve() in prefix.parents:
            raise ValueError('Another workspace shadows %s: %s' % (pkg, prefix))
        print('%s: %s' % (pkg, prefix))
    frozen = json.loads((TRIAL/'runtime_base.json').read_text())['files']
    from k9_profile import digest
    for name in ('agent_node', 'standalone_policy', 'policy_input', 'speed_limiter', 'straight_steering_smoother'):
        spec = importlib.util.find_spec('f1tenth_stack.'+name)
        actual = Path(spec.origin).resolve()
        relative = 'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/'+name+'.py'
        if ROOT not in actual.parents or digest(actual) != frozen[relative]:
            raise ValueError('PyTorch interpreter imports another runtime: '+str(actual))
    if no_running:
        nodes = {n.strip('/') for n in run(['ros2', 'node', 'list']).splitlines()}
        blocked = nodes.intersection({'agent_node', 'trial_policy', 'external_trial_policy', 'external_trial_guard',
            'model25_agent', 'key_teleop', 'vesc_driver_node', 'ackermann_to_vesc_node', 'urg_node', 'ackermann_mux'})
        if blocked: raise ValueError('Stop the existing launch with Ctrl-C first: '+', '.join(sorted(blocked)))
    cfg = yaml.safe_load((TRIAL/'configs/vesc.yaml').read_text())['/**']['ros__parameters']
    check_vehicle(cfg)
    port = Path(cfg['port'])
    if not port.exists() or not os.access(str(port), os.R_OK | os.W_OK):
        raise ValueError('VESC device missing or inaccessible: '+str(port))
    print('VESC port: %s -> %s' % (port, port.resolve()))


def snapshot(cap, device, output):
    check_environment()
    agent, agent_text = dump('/agent_node')
    check_agent(agent, cap)
    if device != 'auto' and agent.get('device') != device:
        raise ValueError('Live device differs from record label')
    dumps = {'agent_node': agent_text}
    for name in ('ackermann_to_vesc_node', 'vesc_to_odom_node', 'vesc_driver_node'):
        params, text = dump('/'+name)
        if name != 'vesc_driver_node':
            for key in ('speed_to_erpm_gain', 'speed_to_erpm_offset'):
                if params.get(key) != CALIBRATION[key]: raise ValueError('Actual conversion differs: '+name+'/'+key)
        if name == 'ackermann_to_vesc_node':
            for key in ('steering_angle_to_servo_gain', 'steering_angle_to_servo_offset'):
                if params.get(key) != CALIBRATION[key]: raise ValueError('Actual steering calibration differs')
        if name == 'vesc_driver_node':
            if params.get('port') != '/dev/sensors/vesc': raise ValueError('Actual VESC port differs')
            if params.get('speed_max') != 30000.: raise ValueError('Actual VESC speed bound differs')
        dumps[name] = text
    nodes = run(['ros2', 'node', 'list'])
    publishers = {t: run(['ros2', 'topic', 'info', t, '-v']) for t in ('/scan', '/sensors/core', '/drive')}
    # A duplicated sensor publisher would make input/telemetry comparisons invalid.
    for topic, info in publishers.items():
        if re.search(r'(?m)^Publisher count:\s*1\s*$', info) is None:
            raise ValueError('Expected exactly one publisher for '+topic)
    if output.exists(): raise ValueError('Snapshot directory already exists')
    output.mkdir(parents=True)
    for name, text in dumps.items(): (output/(name+'.actual.yaml')).write_text(text+'\n')
    for name in ('vesc.yaml', 'sensors.yaml', 'agent.yaml', 'mux.yaml'):
        shutil.copy2(TRIAL/'configs'/name, output/name)
    for name in ('release.json', 'runtime_base.json'): shutil.copy2(TRIAL/name, output/name)
    for topic, info in publishers.items(): (output/(topic.strip('/').replace('/', '_')+'.publishers.txt')).write_text(info+'\n')
    (output/'nodes.txt').write_text(nodes+'\n')
    (output/'git_commit.txt').write_text(run(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'])+'\n')
    (output/'git_status.txt').write_text(run(['git', '-C', str(ROOT), 'status', '--short'])+'\n')
    (output/'runtime.json').write_text(json.dumps(dict(profile=PROFILE, policy_sha256=POLICY_SHA,
        runtime_digest=runtime_digest(), cap_mps=cap, acceleration_mps2=4., deceleration_mps2=7.,
        smoothing_mode=agent['steering_smoothing_mode'],
        smoothing_tau_s=agent['steering_smoothing_tau'],
        smoothing_max_correction_rad=agent['steering_smoothing_max_correction'],
        gate_sha256=hashlib.sha256((TRIAL/'reference/straight_end_gate.npz').read_bytes()).hexdigest(),
        limiter=True, requested_device=device, observed_agent_device_parameter=agent.get('device'),
        ros_domain_id=os.environ.get('ROS_DOMAIN_ID', '0'), created_at=datetime.now(timezone.utc).isoformat()), indent=2)+'\n')
    # Read-only system evidence; failure to read a privileged query is recorded.
    for key, cmd in (('power_mode', ['nvpmodel', '-q']), ('clocks', ['jetson_clocks', '--show'])):
        try: text = run(cmd)
        except Exception as exc: text = 'Not captured (no settings changed): '+str(exc)
        (output/(key+'.txt')).write_text(text+'\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--no-running', action='store_true')
    p.add_argument('--snapshot', type=Path)
    p.add_argument('--cap', type=checked_cap, default=3.)
    p.add_argument('--device', default='auto')
    a = p.parse_args()
    if a.snapshot: snapshot(a.cap, a.device, a.snapshot)
    else: check_environment(a.no_running)


if __name__ == '__main__': main()
