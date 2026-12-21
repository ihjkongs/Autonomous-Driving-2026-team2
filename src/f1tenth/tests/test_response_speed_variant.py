"""Physical speed units must agree across labels, model, export and runner."""
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from algorithm.imitation.response_policy import ResponsePolicy
from train_response_policy import SequenceData, export
from utils.response_learning import ResponseTeacher
from f1tenth_stack.standalone_policy import StandalonePolicy


def test_eight_speed_export_reaches_eight_and_uses_matching_command_memory(tmp_path):
    torch.set_num_threads(1)
    actor = ResponsePolicy(max_speed=8.)
    with torch.no_grad():
        actor.head.bias[1] = 20.
    path = tmp_path/'eight.ts'
    export(actor, path)
    runner = StandalonePolicy(path)
    assert runner.metadata['max_speed'] == 8.
    action = runner.predict(np.full(1080, 3., np.float32), 0.)
    assert 7.99 < action[1] <= 8.
    runner.record_command(.24, 4.)
    assert runner.previous_command.cpu().numpy()[0] == pytest.approx([.5, 0.])


def test_eight_range_labels_and_previous_commands_have_consistent_units(tmp_path):
    ep = tmp_path/'base/episode0000'; ep.mkdir(parents=True)
    np.savez(ep/'episode.npz', scans=np.ones((100, 1080), np.float32),
             actions=np.tile([.24, 8.], (100, 1)).astype(np.float32),
             previous=np.tile([-.24, 4.], (100, 1)).astype(np.float32))
    data = SequenceData([tmp_path/'base'], max_speed=8.)
    _, previous, actions, _ = data.batch(batch=2)
    assert np.allclose(actions, [.5, 1.])
    assert np.allclose(previous, [-.5, 0.])


def test_changing_range_does_not_stretch_model8_physical_warm_start():
    a = ResponsePolicy(max_speed=6.).eval()
    b = ResponsePolicy(max_speed=8.).eval()
    b.load_state_dict(a.state_dict())
    with torch.no_grad():
        for actor in (a, b):
            actor.base_head.weight.zero_(); actor.base_head.bias.zero_()
        x = torch.ones(1, 4320); hidden = torch.zeros(1, 1, 96)
        previous = torch.tensor([[0., -1.]]); dt = torch.full((1, 1), .025)
        six, _ = a(x, hidden, previous, dt)
        eight, _ = b(x, hidden, previous, dt)
    assert six[0, 1].item() == pytest.approx(3.5, abs=1e-6)
    assert eight[0, 1].item() == pytest.approx(3.5, abs=1e-6)


def test_teacher_has_no_hidden_six_speed_ceiling(monkeypatch):
    import utils.rule_based as rules
    monkeypatch.setattr(rules, 'PurePursuitPlanner',
                        lambda *a: SimpleNamespace(plan=lambda *a: (8., 0.)))
    p = [1., 0., .1, .1, 3., 1., 0., .2, .1, 3., 3., 0., 0.]
    config = SimpleNamespace(max_speed=8., timestep=.025, expert_parameters={'speed_cap': 8.})
    teacher = ResponseTeacher(None, p, config, {'tlad': .8, 'mpc': False})
    raw = {key: np.zeros(1) for key in ('poses_x', 'poses_y', 'poses_theta')}
    for _ in range(180):
        command = teacher.command(raw, np.zeros(7))
    assert command[1] == pytest.approx(8., abs=1e-6)
