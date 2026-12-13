"""Command limits and bypasses relevant to the first physical Smooth1 trial."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT/'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/straight_steering_smoother.py'
spec = importlib.util.spec_from_file_location('smoothing_for_test', PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Smoother = module.StraightSteeringSmoother


def straight_scan():
    angle = np.linspace(-2.35, 2.35, 1080)
    return np.minimum(.8/np.maximum(np.abs(np.sin(angle)), 1e-6), 30.).astype(np.float32)


def armed():
    smoother = Smoother()
    for i in range(12):
        output, status = smoother.update(straight_scan(), (-1)**i*.04, 6., i*.025)
    assert status['active']
    return smoother, .3


def test_small_reversals_damped_with_a_strict_physical_unit_bound():
    smoother, now = armed()
    raw, output = [], []
    for i in range(100):
        steer = (-1)**i*.04
        result, status = smoother.update(straight_scan(), steer, 6., now+i*.025)
        assert status['active']
        assert abs(result-steer) <= .010000001
        raw.append(steer);output.append(result)
    assert np.std(output[8:]) < np.std(raw[8:])


@pytest.mark.parametrize('steer,speed,reason',[(.48,6.,'large_steering'),
                                             (.04,2.,'low_command_speed'),
                                             (-.25,6.,'rapid_turn_request')])
def test_immediate_bypass_preserves_the_original_turn_or_low_speed(steer,speed,reason):
    smoother, now = armed()
    output, status = smoother.update(straight_scan(),steer,speed,now)
    assert output == steer
    assert not status['active'] and status['reason'] == reason


def test_front_obstacle_bypasses_and_resets_the_filter():
    smoother,now=armed();obs=straight_scan();obs[smoother.front]=.8
    output,status=smoother.update(obs,.04,6.,now)
    assert output == .04 and status['reason']=='front_approach'
    assert not smoother.active


def test_reset_and_scan_gap_cannot_reuse_pre_stop_steering():
    smoother,now=armed();smoother.reset()
    output,status=smoother.update(straight_scan(),-.12,6.,now+.01)
    assert output == -.12 and status['reason']=='startup_or_gap'
    smoother,now=armed()
    output,status=smoother.update(straight_scan(),-.12,6.,now+.5)
    assert output == -.12 and not status['active']


def test_invalid_scan_revokes_filter_state_and_raises_for_agent_stop():
    smoother,now=armed();bad=straight_scan();bad[2]=np.nan
    with pytest.raises(ValueError): smoother.update(bad,.04,6.,now)
    assert smoother.previous_time is None and not smoother.active


def test_sustained_corner_entry_passes_through_without_filter_lag():
    smoother,now=armed()
    for i,steer in enumerate([.14,.19,.23,.27]):
        output,status=smoother.update(straight_scan(),steer,6.,now+i*.025)
    assert output == .27 and status['reason']=='building_turn'


def test_bank_recognizes_known_shapes_and_rejects_an_unknown_open_space():
    gate=ROOT/'k9_trial/reference/straight_end_gate.npz'
    smoother=Smoother(gate_file=str(gate))
    with np.load(gate,allow_pickle=False) as bank:
        positive=bank['features'][bank['labels']!=0]
    matched=0
    for feature in positive:
        obs=np.repeat(np.expm1(feature),12)
        status=smoother.corridor(obs)
        matched += int(status['valid'])
    assert matched >= 10
    assert not smoother.corridor(np.full(1080,30.,np.float32))['valid']


@pytest.mark.parametrize('kwargs',[{'tau':0.},{'tau':.2},{'max_correction':.1},{'max_correction':float('nan')}])
def test_unreviewed_strength_rejected(kwargs):
    with pytest.raises(ValueError): Smoother(**kwargs)
