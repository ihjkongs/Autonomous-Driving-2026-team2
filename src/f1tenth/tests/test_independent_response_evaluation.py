"""Ensure the independent replay uses the closed-loop plant and raw-run data."""
import json
from types import SimpleNamespace

import numpy as np
import pytest

from evaluate_independent_real_response import REPO, freeze_profile, replay_effective
from utils.response_learning import install_response
from utils.response_rollouts import make_job, rollout


def test_recorded_command_replay_matches_actual_rollout_plant():
    p = [.86, -.018, .06, .08, 4., 1.12, -.2, .28, .08, 3., 3., .29, .003]
    t = np.arange(0, 2., .025)
    commands = np.tile([.25, 3.], (len(t), 1))
    commands[30:] = [-.1, 1.]
    replay = replay_effective(p, t, commands)
    car = SimpleNamespace(time_step=.025, state=np.zeros(7), lidar_pos_offset=.13,
                          scan_rng=None, scan_simulator=SimpleNamespace(scan=lambda *a: None))
    install_response(car, p)
    for index, command in enumerate(commands[:-1], start=1):
        car.update_pose(*command)
        state = replay[index]
        assert car.state[:2] == pytest.approx(state[2:4], abs=1e-12)
        assert car.state[3] == pytest.approx(state[0], abs=1e-12)
        assert car.state[5] == pytest.approx(state[1], abs=1e-12)
        error = (car.state[4]-state[4]+np.pi) % (2*np.pi)-np.pi
        assert abs(error) < 1e-12


def test_frozen_plant_excludes_model9_training_identification(tmp_path):
    frozen = freeze_profile(tmp_path)
    original = json.loads((REPO/'reports/model8_response_compensation_20261203.json').read_text())
    model9 = json.loads((REPO/'reports/model9_response_identification_20261204.json').read_text())
    assert frozen['parameters'] == original['train_plant']
    assert frozen['parameters'] != original['validation_diagnostic_plant']
    assert frozen['parameters'] != model9['parameters']
    assert 'response_active' not in frozen['identification_bag']
    assert frozen['database_sha256']['train'] not in (
        model9['training_database_sha256'], model9['heldout_database_sha256'])
    assert freeze_profile(tmp_path) == frozen  # Resume never replaces the frozen plant.


@pytest.mark.parametrize('cap', [0., -1., 8.01, np.nan, np.inf])
def test_invalid_experiment_cap_is_rejected_before_environment_creation(cap):
    with pytest.raises(ValueError, match='speed cap'):
        rollout(make_job(21000, np.ones(13), speed_cap=cap))
