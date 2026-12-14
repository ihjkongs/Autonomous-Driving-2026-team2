"""Contracts for the new signed-speed, recurrent recovery experiment."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recovery.control import SignedLimiter, SignedResponse, arc_increment, mirror_steering
from recovery.policy import ForwardPacePolicy, RecoveryNetwork, RecoveryPolicy, Sequences, export_forward_pace
from recovery.reverse_steering import CorridorFeatures, ReverseSteeringPolicy, RobustCorridorFeatures
from recovery.experiment import Budget
from recovery.maps import freeze_assets


def test_reverse_waits_for_actual_rest_even_when_command_has_reached_zero():
    limit = SignedLimiter()
    for _ in range(20):
        limit.step(2., 1.)
    for _ in range(100):
        assert limit.step(-.5, .2) >= 0.
    for _ in range(9):
        assert limit.step(-.5, 0.) == 0.
    assert limit.step(-.5, 0.) < 0.
    # Reverse acceleration is separately limited, not the forward4m/s² rate.
    assert abs(limit.v) <= .6*.025+1e-8


def test_rolling_cold_start_must_not_select_reverse():
    limit = SignedLimiter()
    assert limit.step(-.5, .4) == 0.
    assert limit.step(-.5, 0.) < 0.


def test_forward_selection_brakes_reverse_before_changing_direction():
    limit = SignedLimiter()
    for _ in range(100):
        limit.step(-.5, -.4 if limit.gear else 0.)
    for _ in range(100):
        assert limit.step(6., -.2) <= 0.
    for _ in range(9):
        assert limit.step(6., 0.) == 0.
    assert limit.step(6., 0.) > 0.


def test_signed_response_can_accelerate_backward_and_brake_it():
    response = SignedResponse(dict(ld=0., tc=.18, acc=2., dec=3.))
    assert -.8 <= response.update(-.5, 0.) < 0.
    assert response.update(0., -.5) > 0.
    assert 0. < response.update(6., 0.) <= 2.


def test_backward_and_wrap_progress_are_signed():
    assert arc_increment(9.9, .1, 10.) == pytest.approx(-.2)
    assert arc_increment(.1, 9.9, 10.) == pytest.approx(.2)
    assert arc_increment(3., 4., 10.) == -1.


def test_mirroring_preserves_actuator_bias_in_both_forward_and_reverse():
    gain, bias = 1.30, -.025
    neutral = -bias/gain
    raw = np.array([-.2, neutral, .3])
    reflected = mirror_steering(raw, neutral)
    assert reflected[1] == pytest.approx(neutral)
    assert np.allclose(gain*reflected+bias, -(gain*raw+bias))


def test_export_reset_and_selected_feedback_are_causal():
    torch.manual_seed(3)
    eager = RecoveryPolicy(RecoveryNetwork().eval()).eval()
    script = torch.jit.script(RecoveryPolicy(RecoveryNetwork().eval()).eval())
    script.load_state_dict(eager.state_dict())
    with torch.inference_mode():
        x = torch.rand(1, 1080)*10
        initial = eager(x).clone()
        assert torch.allclose(initial, script(x), atol=1e-6)
        eager.observe_command(torch.tensor([[.2, -.5]]))
        after = eager(x).clone()
        assert not torch.equal(after, initial)
        eager.reset()
        assert torch.allclose(eager(x), initial, atol=1e-6)
        assert eager.previous_command.eq(0.).all()
        with pytest.raises(RuntimeError):
            eager(torch.zeros(1, 4320))


@pytest.mark.parametrize('mode,expected', [(0, 8.), (1, 0.), (2, -.55)])
def test_export_has_an_explicit_stop_and_limited_reverse(mode, expected):
    network = RecoveryNetwork().eval()
    with torch.no_grad():
        network.mode.weight.zero_(); network.mode.bias.fill_(-20.); network.mode.bias[mode] = 20.
        network.speed.weight.zero_(); network.speed.bias.fill_(20.)
    model = torch.jit.script(RecoveryPolicy(network).eval())
    with torch.inference_mode():
        result = model(torch.zeros(1, 1080))
    assert result[0, 1] == pytest.approx(expected, abs=1e-6)
    assert -.48 <= result[0, 0] <= .48
    slower = torch.jit.script(ForwardPacePolicy(model, .65))
    slower.reset()
    with torch.inference_mode():
        paced = slower(torch.zeros(1, 1080))
    assert paced[0, 1] == pytest.approx(expected*.65 if expected > 0. else expected, abs=1e-6)


def test_sequence_sampling_cannot_cross_episode_or_split(tmp_path):
    rows = []
    for i, speed in enumerate((-.5, 2.)):
        path = tmp_path/('%s.npz' % i)
        np.savez_compressed(path, scans=np.full((100, 1080), i, np.float16),
            commands=np.full((100, 2), i, np.float32),
            actions=np.c_[np.zeros(100), np.full(100, speed)].astype(np.float32), valid=np.ones(100, bool))
        rows.append(dict(map='recovery_train_01', outcome='recovered', dataset=str(path)))
    data = Sequences(rows)
    x, commands, targets = data.sample(12)
    for a, b in zip(x, targets):
        assert len(np.unique(a)) == 1
        assert len(np.unique(b[:, 1])) == 1
    rows[0]['map'] = 'recovery_dev_01'
    with pytest.raises(ValueError, match='Development'):
        Sequences(rows)
    with pytest.raises(RuntimeError, match='No successfully'):
        Sequences([dict(rows[1], outcome='collision')])


def test_recurrent_training_keeps_state_until_real_episode_end(tmp_path):
    path = tmp_path/'episode.npz'
    np.savez_compressed(path, scans=np.ones((100, 1080), np.float16),
        commands=np.tile([.2, -.5], (100, 1)).astype(np.float32),
        actions=np.tile([.1, -.5], (100, 1)).astype(np.float32), valid=np.ones(100, bool))
    d = Sequences([dict(map='recovery_train_01', outcome='recovered', dataset=str(path))])
    first = d.stream(batch=2)
    second = d.stream(batch=2)
    third = d.stream(batch=2)
    assert first[4].all() and not second[4].any() and third[4].all()
    assert not first[3][:, :16].any() and first[3][:, 16:].all()
    assert second[3][:, :20].all() and not second[3][:, 20:].any()
    # Mirroring cannot change halfway through a remembered episode.
    assert np.array_equal(first[1][:, 0], second[1][:, 0])


def test_reset_supervision_preserves_zero_selected_command_after_mirroring(tmp_path):
    path = tmp_path/'episode.npz'
    commands = np.tile([.2, -.5], (100, 1)).astype(np.float32)
    commands[0] = 0.
    np.savez_compressed(path, scans=np.ones((100, 1080), np.float16), commands=commands,
        actions=np.tile([.1, -.5], (100, 1)).astype(np.float32), valid=np.ones(100, bool))
    data = Sequences([dict(map='recovery_train_01', outcome='recovered', dataset=str(path))],
                     seed=0, burn_in_frames=0)
    _, feedback, _, valid, reset = data.stream(batch=1)
    assert reset[0] and valid[0, :16].all()
    np.testing.assert_array_equal(feedback[0, 0], [0., 0.])
    assert feedback[0, 1, 0] == pytest.approx(mirror_steering(.2, .025/1.30))


def test_reverse_steering_uses_visible_side_walls_only_in_reverse():
    angles = torch.linspace(-2.35, 2.35, 1080)
    wall = torch.where(angles > 0., .62, -.42)
    scan = (wall/angles.sin()).clamp(max=30.)
    features, valid = CorridorFeatures()(scan)
    assert valid[0] and features[0, 0] == pytest.approx(.10, abs=1.e-5)
    net = RecoveryNetwork().eval()
    with torch.no_grad():
        net.mode.weight.zero_()
        net.mode.bias.copy_(torch.tensor([-20., -20., 20.]))
    model = torch.jit.script(ReverseSteeringPolicy(RecoveryPolicy(net), torch.tensor([1., 0., .02])))
    with torch.inference_mode():
        assert model(scan)[0, 0] == pytest.approx(.12, abs=1.e-5)
        open_scan = torch.full((1080,), 30.)
        assert not CorridorFeatures()(open_scan)[1][0]


def test_robust_side_wall_fit_rejects_sparse_outliers_and_open_space():
    fit = torch.jit.script(RobustCorridorFeatures())
    angles = torch.linspace(-2.35, 2.35, 1080)
    wall = torch.where(angles > 0., .62, -.42)
    scan = (wall/angles.sin()).clamp(max=30.)
    scan[fit.rays[::9]] = 2.5
    features, valid = fit(scan)
    assert valid[0] and features[0, 0] == pytest.approx(.10, abs=1.e-4)
    assert not fit(torch.full((1080,), 30.))[1][0]


def test_recovery_adaptation_only_changes_commands_during_recovery():
    from recovery.adaptation import RecoveryAdaptation

    def constant_policy(mode, steer):
        net = RecoveryNetwork().eval()
        with torch.no_grad():
            net.mode.weight.zero_()
            net.mode.bias.fill_(-20.)
            net.mode.bias[mode] = 20.
            net.steering.weight.zero_()
            net.steering.bias.fill_(steer)
        return RecoveryPolicy(net)

    correction = constant_policy(2, .4)
    scan = torch.full((1, 1080), 30.)
    for mode in (0, 2):
        anchor = ReverseSteeringPolicy(constant_policy(mode, -.4), torch.zeros(3), RobustCorridorFeatures())
        adapted = torch.jit.script(RecoveryAdaptation(anchor, correction, 'steering', .19, .025).eval())
        with torch.inference_mode():
            adapted.reset()
            result = adapted(scan)
        expected_steer = .48*torch.tanh(torch.tensor(.4 if mode==2 else -.4)).item()
        assert float(result[0, 0]) == pytest.approx(expected_steer, abs=1.e-6)
        assert bool(result[0, 1]<0.) == (mode==2)


@pytest.mark.parametrize('mode', [0, 1, 2])
def test_replace_forward_pace_preserves_reverse_layer_and_unscaled_commands(tmp_path, mode):
    net = RecoveryNetwork().eval()
    with torch.no_grad():
        net.mode.weight.zero_()
        net.mode.bias.fill_(-20.)
        net.mode.bias[mode] = 20.
    pace = ForwardPacePolicy(RecoveryPolicy(net), .80)
    weights = torch.tensor([.5, -.2, .02])
    original = torch.jit.script(ReverseSteeringPolicy(pace, weights, RobustCorridorFeatures()))
    source = tmp_path/'original.ts'
    torch.jit.save(original, str(source), _extra_files={'metadata.json': json.dumps(
        {'forward_speed_scale': .80, 'max_speed': 6.4})})
    variant = export_forward_pace(source, tmp_path/'candidate', .85, replace=True)
    new = torch.jit.load(variant['policy'])
    assert new.policy.scale == .85 and variant['max_speed'] == pytest.approx(6.8)
    assert torch.equal(new.weights, weights)
    angles = torch.linspace(-2.35, 2.35, 1080)
    scan = (torch.where(angles > 0., .62, -.42)/angles.sin()).clamp(max=30.)
    with torch.inference_mode():
        for model in (original, new):
            model.reset()
            model.observe_command(torch.tensor([[.03, -.45]]))
        a, b = original(scan), new(scan)
    assert a[0, 0] == b[0, 0]
    assert b[0, 1] == pytest.approx(float(a[0, 1])*(.85/.80 if mode == 0 else 1.), abs=1.e-6)


def test_budget_does_not_delete_to_make_space(tmp_path):
    precious = tmp_path/'checkpoint.pt'; precious.write_bytes(b'keep')
    with pytest.raises(RuntimeError, match='storage limit'):
        Budget(tmp_path, .01)()
    assert precious.read_bytes() == b'keep'


def test_frozen_assets_include_branches_and_route_not_only_image(tmp_path):
    (tmp_path/'manifest.json').write_text('{}')
    d = tmp_path/'recovery_train_01'; d.mkdir()
    for name in ('design.json', d.name+'_map.yaml', d.name+'_map.png', d.name+'_centerline.csv'):
        (d/name).write_text('original')
    first = freeze_assets(tmp_path)
    assert freeze_assets(tmp_path) == first
    (d/'design.json').write_text('changed branch target')
    with pytest.raises(ValueError, match='assets changed'):
        freeze_assets(tmp_path)
