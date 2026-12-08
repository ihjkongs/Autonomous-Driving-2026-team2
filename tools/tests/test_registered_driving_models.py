"""Canonical identity, reference provenance and immutable deployment contracts."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

import pytest
import yaml

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
import driving_model_registry as registry


@pytest.mark.parametrize('number',[26,27])
def test_identity_only_registration_preserves_every_computational_payload(number):
    m=registry.resolve(number)
    with zipfile.ZipFile(ROOT/m['policy_relative']) as new, zipfile.ZipFile(ROOT/m['source_policy_relative']) as old:
        assert new.namelist()==old.namelist()
        metadata=[n for n in new.namelist() if n.endswith('/extra/metadata.json')]
        assert len(metadata)==1
        for name in new.namelist():
            if name not in metadata:assert new.read(name)==old.read(name)
        identity=json.loads(new.read(metadata[0]))
        assert identity['model_number']==number
        assert identity['registered_from_model_number']==24
        assert identity['retrained'] is False
    assert m['equivalence']['bit_exact_outputs']
    assert m['equivalence']['bit_exact_controller_states']


def test_reference_corresponds_to_recorded_physical_cap8_run():
    m=registry.resolve(26); folder=ROOT/m['reference_settings_relative']
    assert (folder/'policy_sha256.txt').read_text().split()[0]==m['source_policy_sha256']
    actual=yaml.safe_load((folder/'agent_node.actual.yaml').read_text())['/agent_node']['ros__parameters']
    selected=yaml.safe_load((ROOT/m['agent_config_relative']).read_text())['agent_node']['ros__parameters']
    assert selected['dry_run'] is True
    for key in ['speed_limit','max_acceleration','max_deceleration','enable_speed_limiter',
                'keyboard_control','left_turn_assist','response_compensation_file']:
        assert actual[key]==selected[key]
    assert selected['policy_file']==m['policy_relative']
    assert (folder/'vesc.yaml').read_bytes()==(ROOT/m['vehicle_config_relative']).read_bytes()
    assert m['real_trial']['contact_once_at_long_straight_entry'] is True


def test_experiment_does_not_replace_the_reference():
    identities=json.loads(registry.REGISTRY.read_text())
    assert identities['reference_model']==26 and identities['experiment_model']==27
    assert '25' not in identities['models']
    m=registry.resolve(27)
    assert m['parent_reference_model']==26
    assert m['simulation']['completed_10_laps']==6 and not m['physical_vehicle_validated']


def test_modified_frozen_config_is_rejected(tmp_path,monkeypatch):
    manifest=dict(model_number=26,frozen=True)
    for key in ['policy','agent_config','vehicle_config','preflight_fixture']:
        file=tmp_path/(key+'.bin');file.write_bytes(key.encode())
        manifest[key+'_relative']=file.name
        manifest[key+'_sha256']=hashlib.sha256(file.read_bytes()).hexdigest()
    (tmp_path/'deployment.json').write_text(json.dumps(manifest))
    entry=dict(models={'26':dict(manifest_relative='deployment.json')})
    listing=tmp_path/'registry.json';listing.write_text(json.dumps(entry))
    monkeypatch.setattr(registry,'ROOT',tmp_path);monkeypatch.setattr(registry,'REGISTRY',listing)
    assert registry.resolve(26)['model_number']==26
    (tmp_path/'vehicle_config.bin').write_text('changed')
    with pytest.raises(ValueError,match='vehicle_config changed'):registry.resolve(26)
