"""Freeze the selected exit controller and author a separate Jetson test helper."""
import argparse
from collections import deque
from datetime import datetime
import hashlib
import json
from pathlib import Path
import numpy as np
import torch

ROOT=Path(__file__).resolve().parents[1]
DIRECTORY=ROOT/'src/f1tenth/results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=ROOT/'reports/data/model24_exit_20261207/candidates/original_release.ts')
    p.add_argument('--evaluation',type=Path,default=ROOT/'reports/data/model24_exit_20261207/release_final')
    a=p.parse_args();torch.set_num_threads(1)
    source=a.source.resolve();extra={'metadata.json':''}
    module=torch.jit.load(str(source),map_location='cpu',_extra_files=extra).eval();old=json.loads(extra['metadata.json'])
    parent=DIRECTORY/'driving_policy_decel6.ts';base=torch.jit.load(str(parent)).eval()
    for k,v in base.base.state_dict().items():
        if not torch.equal(v,module.base.state_dict()[k]):raise ValueError('This variant must preserve Model24 neural weights')
    paths=sorted((a.evaluation/source.stem).glob('*/cap*/*.json'))
    rows=[json.loads(f.read_text()) for f in paths]
    if len(rows)!=32 or any(r['outcome']!='complete' or r['required_laps']!=10 or r['policy_sha256']!=sha(source) for r in rows):
        raise ValueError('Require all32 frozen-response ten-lap trials before packaging this controller')
    metadata=dict(format='f1tenth-recurrent-lidar-v2',model_number=24,experiment='model24_corridor_exit_release',
        lidar_frames=4,obs_dim=4320,rays_per_frame=1080,fov_rad=4.7,max_range_m=30.,timestep_s=.025,
        max_steer=.48,min_speed=0.,max_speed=8.,hidden_size=59,lidar_spatial_branches=[1080,270],
        frame_order='oldest_to_newest',initial_history='repeat_first_scan',input='raw_lidar_metres',
        output=['steering_angle_rad','target_speed_mps'],retrained=False,neural_weights_unchanged=True,
        runtime_map=False,runtime_expert=False,runtime_ground_truth=False,learned_gru=False,live_icp=False,
        external_response_compensation=False,physical_vehicle_validated=False,
        internal_command_rates=dict(steering_radps=3.5,acceleration_mps2=6.,deceleration_mps2=6.),
        acceleration_schedule=dict(normal_mps2=3.,aligned_corridor_max_mps2=6.,
            note='Command rate only; actual acceleration is determined by the vehicle'),
        controller=old['experiment_parameters'],parent_policy_sha256=sha(parent),
        validated_experiment_sha256=sha(source),metadata_only_freeze=True,
        internal_state='16 timestamped selected commands, approximate actuator response and corridor confidence; no learned RNN',
        controller_state_indices=dict(steering_estimate=48,speed_estimate=49,confidence=50,corridor_gate=51,
            predicted_heading_error=52,geometric_steering=53,speed_gate=54,corridor_width=55),
        simulator_validation=dict(required_continuous_laps=10,trials=32,completed=32,speed_caps_mps=[6.,8.],
            independent_seeds=sorted({r['seed'] for r in rows}),
            includes='old/current response and randomized response families, original sensor observations',
            statement='Finite simulation evidence; sensor faults and real driving are separate validation domains'))
    output=DIRECTORY/'driving_policy_exit_release.ts'
    torch.jit.save(module,str(output),_extra_files={'metadata.json':json.dumps(metadata)})
    # Serialization/metadata edits must not change any control or neural state.
    frozen=torch.jit.load(str(output)).eval()
    for k,v in module.state_dict().items():assert torch.equal(v,frozen.state_dict()[k])
    record=ROOT.parent/'drive_model24_decel6_straight35_limit8_20261207_135705_analysis'
    z=np.load(record/'policy_reconstruction.npz');observations=np.load(record/'observations.npz')['obs']
    first=int(np.searchsorted(z['t'],117.));ids=z['scan_indices'][first:first+128]
    scans=observations[ids].astype(np.float16)
    fixture=DIRECTORY/'preflight_exit_scans.npz';np.savez_compressed(fixture,scans=scans)
    h1=torch.zeros(1,1,59);h2=h1.clone();previous=torch.tensor([[0.,-1.]]);history=deque(maxlen=4)
    with torch.inference_mode(),torch.jit.optimized_execution(False):
        for scan in scans.astype(np.float32):
            if not history:history.extend([scan.copy() for _ in range(4)])
            else:history.append(scan.copy())
            x=torch.from_numpy(np.concatenate(history))[None];dt=torch.tensor([[.025]])
            y1,h1=module(x,h1,previous,dt);y2,h2=frozen(x,h2,previous,dt)
            assert torch.equal(y1,y2) and torch.equal(h1,h2)
            previous=torch.stack([y1[:,0]/.48,y1[:,1].clamp_max(6.)/4.-1.],1)
    config=ROOT/'src/f1tenth_ros/f1tenth_stack/config/agent_model24_exit.yaml'
    manifest=dict(model_number=24,variant='exit_release',created_at=datetime.now().astimezone().isoformat(),
        policy_relative=str(output.relative_to(ROOT)),policy_sha256=sha(output),
        parent_policy_sha256=sha(parent),neural_weights_unchanged=True,retrained=False,
        validated_experiment_sha256=sha(source),
        source_evaluation_directory=str(a.evaluation.relative_to(ROOT)),
        source_episodes=[dict(path=str(f.relative_to(ROOT)),sha256=sha(f)) for f in paths],
        simulation_trials=32,simulation_complete=32,continuous_laps_per_trial=10,
        physical_vehicle_validated=False,broad_sensor_robustness_qualified=False,
        status='controlled physical experiment candidate; not an all-track guarantee',
        preflight_fixture_sha256=sha(fixture),fixture_scope='Interface and CPU/CUDA comparison only',
        agent_config_relative=str(config.relative_to(ROOT)),agent_config_sha256=sha(config),
        expected_vehicle_calibration=dict(speed_to_erpm_gain=3350.,speed_to_erpm_offset=0.,
            steering_angle_to_servo_gain=1.,steering_angle_to_servo_offset=.512),
        metadata_freeze_control_equivalence=dict(test_frames=128,bit_exact_outputs_and_states=True),
        current_export_tool_sha256=sha(ROOT/'tools/export_model24_exit.py'),
        serialized_forward_code_sha256=hashlib.sha256(module.code.encode()).hexdigest())
    (DIRECTORY/'deployment_exit_release.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    # Keep the installed/current Model24 helper untouched. The new helper is a
    # separate snapshot using the same established drive/recording behavior.
    helper=(ROOT/'tools/model24_test.sh').read_text()
    start=helper.index('TASK_VARIANT=');end=helper.index('TASK_VESC_CONFIG=',start)
    settings='\n'.join([
        'TASK_VARIANT=exit_release',
        'TASK_POLICY="$TASK_ROOT/'+str(output.relative_to(ROOT))+'"',
        'TASK_AGENT_CONFIG="$TASK_ROOT/'+str(config.relative_to(ROOT))+'"',
        'TASK_MANIFEST="$(dirname "$TASK_POLICY")/deployment_exit_release.json"',
        'TASK_EXPECTED_SHA='+sha(output),'TASK_DECELERATION=6.0','TASK_LABEL=model24_exit',''])
    helper=helper[:start]+settings+helper[end:]
    helper=helper.replace('tools/model24_test.sh','tools/model24_exit_test.sh')
    helper=helper.replace('tools/model24_preflight.py --speed-cap "$TASK_CAP" --variant "$TASK_VARIANT"',
        'tools/model24_exit_preflight.py --speed-cap "$TASK_CAP"')
    helper=helper.replace('max_acceleration:=3.0','max_acceleration:=6.0')
    helper=helper.replace('ackermann_to_vesc_node|ackermann_mux)$','ackermann_to_vesc_node|ackermann_mux|key_teleop)$')
    helper=helper.replace('"$TASK_SNAPSHOT/agent_model24.yaml"','"$TASK_SNAPSHOT/agent_model24_exit.yaml"')
    helper=helper.replace('# Jetson helper for the exact frozen Model24 test.',
        '# Separate Model24 corridor-exit experiment; frozen CNN, new causal controller.')
    # Compare using the same measured calibration, without changing its values.
    check="for k,expected in [('speed_to_erpm_gain',3350.),('speed_to_erpm_offset',0.),('steering_angle_to_servo_gain',1.),('steering_angle_to_servo_offset',.512)]:\n    if abs(cfg[k]-expected)>1e-8: raise SystemExit('Calibration differs from this experiment: %s=%s' % (k,cfg[k]))\n"
    helper=helper.replace('if not os.path.exists(port):',check+'if not os.path.exists(port):')
    script=ROOT/'tools/model24_exit_test.sh';script.write_text(helper);script.chmod(0o755)
    print(json.dumps(dict(policy=str(output),sha256=sha(output),neural_weights_unchanged=True,simulation_trials=32),indent=2))


if __name__=='__main__':main()
