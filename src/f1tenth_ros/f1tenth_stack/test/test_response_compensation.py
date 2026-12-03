"""Behavioral limits for the optional real-response correction."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from f1tenth_stack.response_compensation import ResponseCompensator


def profile():
    return dict(schema='f1tenth-response-compensation-v1',
                max_input_speed_mps=3.,
                steering=dict(gain=1.1, offset_rad=.02, lead_s=.07,
                              derivative_filter_s=.03,
                              max_correction_rad=.12, max_output_rad=.48),
                speed=dict(gain=.93, offset_mps=.1))


def test_fast_reversal_is_bounded_and_final_speed_limits_still_apply():
    c = ResponseCompensator(profile(), 3., 2., 3.)
    previous = 0.
    for i, t in enumerate(np.arange(0, 3, .025)):
        steer = .4 if (i//5) % 2 else -.4
        speed = 3. if i < 60 else 1.
        st, sp = c.update(steer, speed, float(t))
        assert abs(st) <= .48
        assert abs(st-steer) <= .12+1e-10
        assert 0 <= sp <= 3.
        assert -3.*.025-1e-10 <= sp-previous <= 2.*.025+1e-10
        previous = sp


def test_zero_speed_and_reset_cannot_leave_a_positive_command():
    c = ResponseCompensator(profile(), 3., 2., 3.)
    for t in np.arange(0, 1., .025):
        c.update(.3, 2., float(t))
    assert c.update(.3, 0., 1.)[1] == 0.
    c.reset()
    assert c.update(.1, 2., 2.)[1] == 0.
    assert c.derivative == 0.


def test_time_errors_invalid_input_and_reconnection_reset_history():
    c = ResponseCompensator(profile(), 3., 2., 3.)
    c.update(.4, 2., 1.)
    with pytest.raises(ValueError):
        c.update(-.4, 2., 1.)
    assert c.last_time is None
    c.update(-.4, 2., 2.)
    c.update(.4, 2., 2.025)
    assert c.derivative > 0
    assert c.update(-.1, 2., 3.)[1] == 0.
    assert c.derivative == 0
    with pytest.raises(ValueError):
        c.update(float('nan'), 2., 3.025)
    assert c.last_time is None


def test_profile_is_required_and_cannot_be_extrapolated_silently(tmp_path):
    p = tmp_path/'profile.json'
    p.write_text(json.dumps(profile()))
    ResponseCompensator.from_file(p, 3., 2., 3.)
    with pytest.raises(ValueError):
        ResponseCompensator.from_file(p, 6., 2., 3.)
    bad = profile()
    bad['steering']['gain'] = float('nan')
    with pytest.raises(ValueError):
        ResponseCompensator(bad, 3., 2., 3.)
    bad = profile()
    bad['steering']['max_output_rad'] = .6
    with pytest.raises(ValueError):
        ResponseCompensator(bad, 3., 2., 3.)
    bad = profile()
    bad['offline_gate_passed'] = False
    with pytest.raises(ValueError):
        ResponseCompensator(bad, 3., 2., 3.)


def test_explicit_six_mps_experiment_keeps_limits_and_data_provenance(tmp_path):
    p = tmp_path/'profile.json'
    p.write_text(json.dumps(profile()))
    c = ResponseCompensator.from_file(p, 6., 2., 3., experimental_max_speed=6.)
    assert c.extrapolating and c.validated_max == 3.
    assert json.loads(p.read_text())['max_input_speed_mps'] == 3.
    previous = 0.
    for i, t in enumerate(np.arange(0, 5., .025)):
        steering = .45 if i % 10 < 5 else -.45
        st, sp = c.update(steering, 6., float(t))
        assert abs(st) <= .48 and abs(st-steering) <= .12+1e-10
        assert 0 <= sp <= 6.
        assert -3.*.025-1e-10 <= sp-previous <= 2.*.025+1e-10
        previous = sp
    assert sp == pytest.approx(.93*6.+.1)
    assert c.update(.45, 0., 5.)[1] == 0.
    c.reset()
    assert c.update(.45, 6., 6.)[1] == 0.
    with pytest.raises(ValueError):
        ResponseCompensator(profile(), 6., 2., 3., experimental_max_speed=5.)
    for invalid in [-1., 6.01, float('nan'), float('inf')]:
        with pytest.raises(ValueError):
            ResponseCompensator(profile(), 6., 2., 3., experimental_max_speed=invalid)
