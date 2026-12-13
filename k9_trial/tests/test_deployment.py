"""Deployment failures that could invalidate or mislabel a physical trial."""
import importlib.util
import json
import time
from pathlib import Path
import sys

import numpy as np
import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from k9_profile import (TRIAL, POLICY, POLICY_SHA, checked_cap, digest, check_vehicle, check_agent, add_stack)
from bagio import messages


@pytest.mark.parametrize('value', ['nan', 'inf', 0, -1, 1., 8.01])
def test_bad_cap_rejected(value):
    with pytest.raises(ValueError): checked_cap(value)


@pytest.mark.parametrize('key,value', [('speed_to_erpm_gain', 2950.), ('steering_angle_to_servo_offset', .53),
    ('speed_max', 32000.), ('speed_to_erpm_gain', '3350.0')])
def test_changed_vehicle_rejected(key, value):
    cfg = yaml.safe_load((TRIAL/'configs/vesc.yaml').read_text())['/**']['ros__parameters']
    cfg[key] = value
    with pytest.raises(ValueError): check_vehicle(cfg)


@pytest.mark.parametrize('key,value', [('enable_speed_limiter', False), ('left_turn_assist', True),
    ('response_compensation_file', 'profile.json'), ('max_deceleration', 4.), ('max_acceleration', 3.),
    ('policy_file', '/another/driving_policy.ts'), ('dry_run', True)])
def test_wrong_live_profile_rejected(key, value):
    params = yaml.safe_load((TRIAL/'configs/agent.yaml').read_text())['agent_node']['ros__parameters']
    params.update(policy_file=str(POLICY), dry_run=False)
    params[key] = value
    with pytest.raises(ValueError): check_agent(params, 3.)


def test_artifact_and_raw_recorded_contract():
    import torch
    add_stack()
    from f1tenth_stack.standalone_policy import StandalonePolicy
    from f1tenth_stack.policy_input import scan_to_observation
    assert digest(POLICY) == POLICY_SHA
    torch.set_num_threads(1)
    runtime = StandalonePolicy(POLICY, 'cpu')
    assert not runtime.recurrent and runtime.metadata['runtime_track_configuration'] is False
    f = np.load(TRIAL/'reference/recorded_fixture.npz', allow_pickle=False)
    for i in np.linspace(0, len(f['observations'])-1, 20, dtype=int):
        raw = scan_to_observation(f['raw_scans'][i], *f['scan_metadata'])
        np.testing.assert_allclose(raw, f['observations'][i, -1080:], atol=0., rtol=0.)
        pred = runtime._infer(f['observations'][i])
        np.testing.assert_allclose(pred, f['expected_actions'][i], atol=1e-4, rtol=0.)
        assert abs(pred[0]) <= .48001 and 1.09999 <= pred[1] <= 8.00001
    x = f['observations'][10]
    first = runtime._infer(x)
    runtime._infer(f['observations'][20])
    np.testing.assert_allclose(first, runtime._infer(x), atol=0., rtol=0.)
    np.testing.assert_allclose(runtime._infer(np.minimum(x, 10.)), first, atol=0., rtol=0.)
    runtime.reset()
    assert len(runtime.history) == 0


@pytest.mark.parametrize('changed', ['cap_mps', 'created_unix', 'runtime_digest', 'requested_device', 'passed'])
def test_stale_or_wrong_runtime_receipt_rejected(tmp_path, monkeypatch, changed):
    import preflight
    monkeypatch.setattr(preflight, 'runtime_digest', lambda: 'same-runtime')
    monkeypatch.setattr(preflight, 'host', lambda: {'hostname': 'test'})
    receipt = dict(passed=True, policy_sha256=POLICY_SHA, cap_mps=8., created_unix=time.time(),
        runtime_digest='same-runtime', requested_device='cpu', host={'hostname': 'test'})
    receipt[changed] = {'cap_mps': 6., 'created_unix': 1., 'runtime_digest': 'old',
                        'requested_device': 'cuda:0', 'passed': False}[changed]
    p = tmp_path/'receipt.json'; p.write_text(json.dumps(receipt))
    with pytest.raises(ValueError): preflight.verify_receipt(p, 8., 'cpu')


def test_baseline_compares_to_itself_but_is_not_physical_qualification(tmp_path):
    from compare import compare
    params = yaml.safe_load((TRIAL/'configs/agent.yaml').read_text())
    params['agent_node']['ros__parameters'].update(speed_limit=8., dry_run=False, steering_smoothing_mode='off')
    (tmp_path/'agent_node.actual.yaml').write_text(yaml.safe_dump(params))
    (tmp_path/'runtime.json').write_text(json.dumps({'policy_sha256': POLICY_SHA}))
    (tmp_path/'vesc.yaml').write_bytes((TRIAL/'configs/vesc.yaml').read_bytes())
    baseline = json.loads((TRIAL/'reports/reference_1939.json').read_text())
    result = compare(baseline, tmp_path)
    assert all(result['checks'].values())
    assert result['physical_equivalence'].startswith('UNDETERMINED')
    params['agent_node']['ros__parameters']['steering_smoothing_mode'] = 'active'
    (tmp_path/'agent_node.actual.yaml').write_text(yaml.safe_dump(params))
    assert compare(baseline, tmp_path)['checks']['reference_steering_pipeline_matches'] is False
    params['agent_node']['ros__parameters']['max_deceleration'] = 4.
    (tmp_path/'agent_node.actual.yaml').write_text(yaml.safe_dump(params))
    assert compare(baseline, tmp_path)['checks']['reference_node_combination_matches'] is False
