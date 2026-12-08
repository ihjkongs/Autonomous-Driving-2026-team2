"""Freeze field reference26 and binary-acceleration experiment27 without retraining.

Only embedded JSON identity changes. Every tensor/code archive member is copied
byte-for-byte and both policies are checked against their original controllers.
Previously registered artifacts are immutable: a mismatch aborts registration.
"""
from collections import deque
from copy import copy
import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
FAMILY = ROOT/'src/f1tenth/results/imitation'
LEGACY = FAMILY/'24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real'
RUN = 'drive_model24_exit_limit8_20261208_145201'
NAMES = {26:'26_qualifying_reference_8mps_1080_270_4frames_realtest_20261208',
         27:'27_qualifying_segment_accel3to6_8mps_1080_270_4frames'}
SOURCE_SHA = {26:'4e389ebf9ce19b8d012f124bb5641d3e07c1a1cf7b15b885ec35486c69ddbde4',
              27:'9595e718e0863ae1eb8ab113978fd120eb43a58c4b24b539d0cee35a1e9464a9'}


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def relative(path): return str(Path(path).relative_to(ROOT))


def write_frozen(path, contents):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != contents:
            raise ValueError('Refusing to overwrite frozen reference: '+str(path))
    else:
        path.write_bytes(contents)


def rename_identity(source, destination, number):
    """Preserve all computational payloads; don't re-export the neural network."""
    with zipfile.ZipFile(source) as archive:
        metadata_entries=[n for n in archive.namelist() if n.endswith('/extra/metadata.json')]
        assert len(metadata_entries)==1
        entry=metadata_entries[0]; old=json.loads(archive.read(entry))
        meta=dict(old, model_number=number, model_name=NAMES[number],
                  registered_from_model_number=old['model_number'],
                  identity_source_sha256=sha(source), identity_only_registration=True,
                  retrained=False, deployment_role='field_reference' if number==26 else 'field_experiment')
        if not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            temporary=destination.with_suffix('.tmp')
            try:
                with zipfile.ZipFile(temporary, 'w') as target:
                    for info in archive.infolist():
                        target.writestr(copy(info),json.dumps(meta,sort_keys=True).encode() if info.filename==entry else archive.read(info.filename))
                temporary.replace(destination)
            finally:
                if temporary.exists(): temporary.unlink()
        with zipfile.ZipFile(destination) as registered:
            assert registered.namelist()==archive.namelist()
            assert json.loads(registered.read(entry))==meta, 'Frozen embedded identity changed'
            for n in archive.namelist():
                if n!=entry: assert registered.read(n)==archive.read(n), 'Computational payload changed: '+n
    return meta


def equivalence(source, destination, fixture):
    old=torch.jit.load(str(source),map_location='cpu').eval()
    new=torch.jit.load(str(destination),map_location='cpu').eval()
    extra={'metadata.json':''}; torch.jit.load(str(destination),_extra_files=extra)
    size=json.loads(extra['metadata.json'])['hidden_size']
    first=torch.zeros(1,1,size); second=first.clone(); previous=torch.tensor([[0.,-1.]])
    history=deque(maxlen=4); scans=np.load(fixture)['scans'].astype(np.float32)
    with torch.inference_mode(),torch.jit.optimized_execution(False):
        for i,scan in enumerate(scans):
            if not history: history.extend([scan.copy() for _ in range(4)])
            else: history.append(scan.copy())
            x=torch.from_numpy(np.concatenate(history))[None]
            seconds=torch.tensor([[ (.025,.02,.03)[i%3] ]])
            a,first=old(x,first,previous,seconds)
            b,second=new(x,second,previous,seconds)
            assert torch.equal(a,b) and torch.equal(first,second)
            # Include selected-command feedback after an external speed cap.
            cap=3. if i%17<8 else 8.
            previous=torch.stack([a[:,0]/.48,a[:,1].clamp_max(cap)/4.-1.],1)
    return dict(frames=len(scans),bit_exact_outputs=True,bit_exact_controller_states=True,
                every_non_metadata_archive_member_identical=True)


def main():
    torch.set_num_threads(1)
    saved=ROOT.parent/(RUN+'_settings')
    recorded_sha=(saved/'policy_sha256.txt').read_text().split()[0]
    assert recorded_sha==SOURCE_SHA[26]
    actual=yaml.safe_load((saved/'agent_node.actual.yaml').read_text())['/agent_node']['ros__parameters']
    assert actual['speed_limit']==8. and not actual['enable_speed_limiter'] and actual['max_deceleration']==6.
    registry=dict(schema_version=1,reference_model=26,experiment_model=27,
                  legacy_model25_reserved_for='map_segment_hybrid',models={})
    for number,name in NAMES.items():
        source=LEGACY/('driving_policy_exit_release.ts' if number==26 else 'driving_policy_segment_acceleration.ts')
        assert sha(source)==SOURCE_SHA[number], 'Source policy changed'
        directory=FAMILY/name; policy=directory/'sim2real/driving_policy.ts'
        meta=rename_identity(source,policy,number)
        fixture=directory/'sim2real/preflight_scans.npz'
        write_frozen(fixture,(LEGACY/'preflight_exit_scans.npz').read_bytes())
        write_frozen(directory/'vehicle_reference.yaml',(saved/'vesc.yaml').read_bytes())
        if number==26:
            for file in saved.iterdir():
                if file.is_file():write_frozen(directory/'reference_run_20261208_145201'/file.name,file.read_bytes())
            timing=ROOT.parent/(RUN+'_analysis')/'lap_timing.json'
            write_frozen(directory/'reference_run_20261208_145201/lap_timing.json',timing.read_bytes())
        config=ROOT/('src/f1tenth_ros/f1tenth_stack/config/agent_model%d.yaml'%number)
        params=yaml.safe_load((saved/'agent_model24_exit.yaml').read_text())
        params['agent_node']['ros__parameters'].update(policy_file=relative(policy),speed_limit=8.,dry_run=True)
        write_frozen(config,('# Canonical Model%d: %s. No additional ROS rate limiter.\n'%(number,meta['deployment_role'])+yaml.safe_dump(params,sort_keys=False)).encode())
        manifest=dict(model_number=number,model_name=name,role=meta['deployment_role'],frozen=True,
                      policy_relative=relative(policy),policy_sha256=sha(policy),
                      agent_config_relative=relative(config),agent_config_sha256=sha(config),
                      vehicle_config_relative=relative(directory/'vehicle_reference.yaml'),
                      vehicle_config_sha256=sha(directory/'vehicle_reference.yaml'),
                      preflight_fixture_relative=relative(fixture),preflight_fixture_sha256=sha(fixture),
                      source_policy_relative=relative(source),source_policy_sha256=sha(source),
                      experiment=meta['experiment'],retrained=False,identity_only_registration=True,
                      neural_weights_unchanged=True,default_speed_cap_mps=8.,
                      rates=dict(acceleration='3+3*alignment_gate' if number==26 else 'binary3or6_by_segment',deceleration_mps2=6.),
                      equivalence=equivalence(source,policy,fixture),
                      known_limitations=['Finite qualifying-map evidence; no all-track guarantee',
                                         'Vehicle firmware/current/PID settings were not exported in this ROS snapshot'])
        if number==26:
            manifest.update(reference_run=RUN,reference_settings_relative=relative(directory/'reference_run_20261208_145201'),
                            real_trial=dict(date='2026-12-08',speed_cap_mps=8.,user_estimated_laps=8,
                                            contact_once_at_long_straight_entry=True,
                                            offline_estimated_gate_laps=10,offline_mean_lap_s=18.133006054,
                                            offline_best_lap_s=17.49920697,official_timing=False),
                            status='Selected comparison reference; observed physical run with one contact, not contact-free qualification')
        else:
            manifest.update(parent_reference_model=26,physical_vehicle_validated=False,
                            simulation=dict(episodes=8,completed_10_laps=6,collisions=2),
                            validation_report='reports/model24_segment_acceleration_20261208.json',
                            status='Experimental only; retain Model26 as the reference')
        file=directory/'deployment.json';write_frozen(file,(json.dumps(manifest,indent=2)+'\n').encode())
        registry['models'][str(number)]=dict(model_number=number,name=name,role=meta['deployment_role'],
                                           manifest_relative=relative(file),default_speed_cap_mps=8.)
    file=ROOT/'configs/driving_models.json'
    write_frozen(file,(json.dumps(registry,indent=2)+'\n').encode())
    print(json.dumps(registry,indent=2))


if __name__=='__main__':main()
