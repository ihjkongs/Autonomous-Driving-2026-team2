"""Admission and stop behavior must work independently of a stalled model process."""
import copy
import numpy as np
import pytest
from control_gate import CommandGate
from trial_profile import load_profile, start_pose


def packet(i, t, **changes):
    x, y, yaw = start_pose()
    p = dict(valid=True, seq=i, input_stamp=t, quality=.9, x=x, y=y, yaw=yaw,
             compute_ms=10., steering_rad=.2, command_speed_mps=3.*2950/3350,
             target_speed_mps=3., speed_cap_mps=3., model_enabled=True)
    p.update(changes)
    return p


def feed(gate, i, t, **changes):
    gate.on_core(t, 0., 0, 2950.)
    assert gate.on_candidate(packet(i, t, **changes), t, t)
    return gate.tick(t)


def prepared():
    g = CommandGate(load_profile(), 3., start_pose())
    g.vehicle_verified = True
    for i in range(1, 101):
        t = i*.025
        feed(g, i, t)
        g.on_key('idle', False, t)
    assert g.ready(2.5) == (True, 'ready_press_l')
    return g


def test_no_autostart_and_selected_speed_interpretation():
    g = prepared()
    assert g.tick(2.5) == (0., 0.)
    assert g.on_key('start1', True, 2.5)
    assert g.tick(2.5) == pytest.approx((.2, 3.*2950/3350))
    assert g.tick(2.5)[1]*3350 == pytest.approx(8850.)


def test_s_is_immediate_without_a_new_scan():
    g = prepared(); g.on_key('start1', True, 2.5)
    g.on_key('stop1', False, 2.501)
    assert not g.armed
    assert g.tick(2.501) == (0., 0.)


def test_stalled_inference_stops_and_old_l_does_not_restart():
    g = prepared(); g.on_key('start1', True, 2.5)
    assert g.tick(2.66) == (0., 0.)
    assert g.reason == 'prediction_stale'
    for i in range(101, 151):
        t = 2.66+(i-100)*.025
        feed(g, i, t); g.on_key('start1', True, t)
    assert not g.armed
    assert g.on_key('start2', True, t)


def test_heartbeat_loss_requires_a_new_l():
    g = prepared(); g.on_key('start1', True, 2.5)
    for i in range(101, 124):
        feed(g, i, i*.025)
    assert not g.armed
    assert g.reason == 'keyboard_heartbeat_lost'
    g.on_key('start1', True, 3.075)
    assert not g.armed


def test_premature_l_is_not_queued_until_ready():
    g = CommandGate(load_profile(), 3., start_pose())
    g.on_key('too_early', True, 0.)
    g.vehicle_verified = True
    for i in range(1, 101):
        feed(g, i, i*.025); g.on_key('too_early', True, i*.025)
    assert not g.armed
    assert g.on_key('intentional_new_l', True, 2.5)


@pytest.mark.parametrize('changes', [dict(steering_rad=.49), dict(target_speed_mps=3.1),
    dict(command_speed_mps=3.), dict(quality=float('nan')), dict(quality=1.1),
    dict(compute_ms=101.), dict(input_stamp=1.), dict(valid=False), dict(speed_cap_mps=8.)])
def test_invalid_or_expired_output_stops(changes):
    g = prepared(); g.on_key('start1', True, 2.5)
    assert not g.on_candidate(packet(101, 2.525, **changes), 2.525, 2.525)
    assert g.tick(2.525) == (0., 0.)


def test_duplicate_and_out_of_order_messages_stop():
    g = prepared(); g.on_key('start1', True, 2.5)
    assert not g.on_candidate(packet(100, 2.5), 2.525, 2.525)
    assert not g.armed


@pytest.mark.parametrize('packet_value', [[], None, 'not a packet', 3])
def test_malformed_payload_cannot_crash_the_gate(packet_value):
    g = prepared(); g.on_key('start1', True, 2.5)
    assert not g.on_candidate(packet_value, 2.525, 2.525)
    assert g.tick(2.525) == (0., 0.)


def test_persistent_poor_localization_stops():
    g = prepared(); g.on_key('start1', True, 2.5)
    for i in range(101, 116):
        t = i*.025
        feed(g, i, t, quality=.05); g.on_key('start1', True, t)
    assert not g.armed
    assert g.reason == 'localization_lost'


def test_missing_core_fault_and_parameter_mismatch_stop():
    for kind in ['core', 'fault', 'parameters']:
        g = prepared(); g.on_key('start1', True, 2.5)
        if kind == 'core':
            g.core_time = 0.
        elif kind == 'fault':
            g.on_core(2.51, 0., 4, 2950.)
        else:
            g.vehicle_verified = False
        assert g.tick(2.51) == (0., 0.)
        assert not g.armed


def test_timing_budget_does_not_relax_for_the_new_model():
    g = prepared()
    for i in range(101, 141):
        feed(g, i, i*.025, compute_ms=32.)
    assert not g.on_key('start1', True, 3.5)
    assert 'compute_budget' in g.reason


def test_timing_cache_recomputes_once_per_accepted_sample_and_keeps_rolling_percentile(monkeypatch):
    g = CommandGate(load_profile(), 3., start_pose())
    g.vehicle_verified = True
    original = np.percentile
    calls = []

    def counted(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr('control_gate.np.percentile', counted)
    assert g.timing_p95() is None
    values = []
    for i in range(1, 161):
        t = i*.025
        value = 10.+i % 23
        values.append(value)
        feed(g, i, t, compute_ms=value)
        for _ in range(4):
            assert g.timing_p95() == original(values[-120:], 95)
            g.ready(t)
            g.tick(t)
        assert len(calls) == i
    assert not g.on_candidate(packet(160, 4.), 4.01, 4.01)
    assert len(calls) == 160


def test_core_receive_diagnostics_keep_the_existing_timeout():
    g = prepared()
    g.on_core(2.52, 0., 0, 2950., source_age_ms=3.)
    assert g.core_receive_gaps_ms[-1] == pytest.approx(20.)
    assert g.core_source_age_at_receive_ms == 3.
    assert g.fault(2.525) is None
    assert g.fault(2.771) == 'vesc_telemetry_stale'


def test_first_start_requires_marked_pose_and_stationary_vehicle():
    for update in [dict(x=20.), dict(yaw=3.14)]:
        g = prepared(); feed(g, 101, 2.525, **update)
        assert not g.on_key('start1', True, 2.525)
        assert 'marked_start' in g.reason
    g = prepared(); g.wheel_speed = 1.
    assert not g.on_key('start1', True, 2.5)
    assert 'stationary' in g.reason


def test_zero_until_model_received_armed_state():
    g = prepared(); feed(g, 101, 2.525, model_enabled=False)
    assert g.on_key('start1', True, 2.525)
    assert g.tick(2.525) == (0., 0.)
