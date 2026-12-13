import json
import platform
import numpy as np
import pytest
from trial_profile import ROOT, checked_cap, digest, make_driver, runtime_digest, verify_bundle
from preflight import validate_receipt


def test_frozen_bundle_and_actual_119_input_weights():
    p = verify_bundle()
    with np.load(ROOT/p['model']['sim_path']/p['model']['policy'], allow_pickle=False) as d:
        assert d['obs_mean'].shape == (119,)
        assert d['res_W0'].shape == (256, 121)
        assert np.allclose(d['res_scale'], [.15, .15])


@pytest.mark.parametrize('cap', [0., -1., 8.1, float('nan'), float('inf')])
def test_bad_cap_is_rejected(cap):
    with pytest.raises(ValueError):
        checked_cap(cap)


def test_receipt_requires_this_host_current_code_and_paced_test(tmp_path):
    from native_wallmap import validate_build
    f = tmp_path/'receipt.json'
    good = dict(passed=True, machine=platform.machine(), node=platform.node(), speed_cap_mps=3.,
                runtime_digest=runtime_digest(), timing=dict(paced_at_hz=40, budget_ms=25.),
                localization_backend='native_wallmap',
                native_validation=dict(frames=900, all_checked_values_bit_exact=True,
                    validation_interleaved_with_timing=False,
                    library_sha256=validate_build()['library_sha256'],
                    checked_calls=dict(score=1, lookup=1, grids=1, refine=1)))
    f.write_text(json.dumps(good)); validate_receipt(f, 3.)
    for change in [dict(machine='other'), dict(node='other'), dict(speed_cap_mps=8.),
                   dict(passed=False), dict(runtime_digest='old'), dict(timing=dict(paced_at_hz=None, budget_ms=25.)),
                   dict(native_validation=None), dict(localization_backend='numpy'),
                   dict(native_validation=dict(good['native_validation'], library_sha256='stale')),
                   dict(native_validation=dict(good['native_validation'],
                        checked_calls=dict(score=1, lookup=1, grids=1)))]:
        f.write_text(json.dumps(dict(good, **change)))
        with pytest.raises(ValueError):
            validate_receipt(f, 3.)


def test_external_pipeline_stop_reset_and_speed_cap_on_real_inputs():
    p = verify_bundle()
    meta = json.loads((ROOT/'fixtures/qualifying_real_900.json').read_text())
    f = ROOT/'fixtures/qualifying_real_900.npz'
    assert digest(f) == meta['fixture_sha256']
    driver = make_driver(3., start_pose=meta['initial_rough_pose'])
    with np.load(f, allow_pickle=False) as d:
        for i in range(30):
            t = 10.+float(d['t'][i])
            driver.on_core(t, float(d['erpm'][i])); driver.on_steer(t, float(d['steering'][i]))
            out = driver.on_scan(t, d['scans'][i], float(d['amin']), float(d['ainc']))
            assert out == (0., 0.)
        driver.set_enabled(True)
        assert np.array_equal(driver.prev_action, [0., 0.])
        for i in range(30, 100):
            t = 10.+float(d['t'][i]); driver.on_core(t, float(d['erpm'][i]))
            steer, command = driver.on_scan(t, d['scans'][i], float(d['amin']), float(d['ainc']))
            assert abs(steer) <= .48 and 0 <= command <= 3.*2950/3350+1e-6
        driver.set_enabled(False)
        assert driver.on_scan(t+.025, d['scans'][99], float(d['amin']), float(d['ainc'])) == (0., 0.)
