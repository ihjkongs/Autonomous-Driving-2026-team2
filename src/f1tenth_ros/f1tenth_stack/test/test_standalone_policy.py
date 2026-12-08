"""One-file loading, chronological history and stale-scan recovery without ROS."""
import importlib.util
import json
from pathlib import Path
import numpy as np
import pytest
import torch

spec = importlib.util.spec_from_file_location(
    'standalone_policy', Path(__file__).parents[1]/'f1tenth_stack/standalone_policy.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_jturn_telemetry_matches_exported_state_abi_and_does_not_mutate_state():
    runner = object.__new__(module.StandalonePolicy)
    runner.metadata = dict(experiment='model26_single_jturn_predictive_clearance')
    runner.recurrent = True
    runner.hidden_size = 315
    runner.hidden = torch.zeros(1, 1, 315)
    runner.hidden[0, 0, 59:65] = torch.tensor([.10, .16, .3, .1, -.04, .2])
    runner.hidden[0, 0, 309:315] = torch.tensor([1., .1, .98, 39., .3, .08])
    runner.hidden[0, 0, 54] = .5
    before = runner.hidden.clone()
    status = runner.corner_status()
    assert status['predicted_original_gap_m'] == pytest.approx(.10)
    assert status['predicted_selected_gap_m'] == pytest.approx(.16)
    assert status['steering_correction_rad'] == pytest.approx(-.04)
    assert status['correction_active'] == 1. and status['predictor_changed']
    assert status['route_phase_m'] == 39.
    assert status['acceleration_limit_mps2'] == 4.5
    assert status['deceleration_limit_mps2'] == 6.
    assert torch.equal(runner.hidden, before)
    runner.metadata = dict(model_number=26, experiment='model24_corridor_exit_release')
    assert runner.corner_status() is None


class EchoPhysical(torch.nn.Module):
    def forward(self, x):
        return torch.stack([(x[:, -1]-x[:, 0])*.001, 1.+x.mean(-1)*.01], dim=-1)


class StatefulIntegrator(torch.nn.Module):
    """Observe the runner ABI through outputs, without loading training code."""
    def forward(self, scans, hidden, previous, dt):
        steering = previous[:, 0]*.48 + 2.*dt[:, 0]
        speed = (previous[:, 1]+1.)*4. + 3.*dt[:, 0]
        return torch.stack([steering, speed], dim=-1), hidden+1.


@pytest.mark.parametrize('device', ['cpu']+(['cuda'] if torch.cuda.is_available() else []))
def test_stateful_runner_uses_actual_dt_and_selected_command(tmp_path, device):
    metadata = dict(format='f1tenth-recurrent-lidar-v2', lidar_frames=4, obs_dim=4320,
                    rays_per_frame=1080, fov_rad=4.7, max_range_m=30.,
                    max_steer=.48, min_speed=0., max_speed=8.,
                    hidden_size=2, timestep_s=.025)
    policy = torch.jit.script(StatefulIntegrator())
    path = tmp_path/'stateful.ts'
    torch.jit.save(policy, str(path), _extra_files={'metadata.json': json.dumps(metadata)})
    runner = module.StandalonePolicy(path, device=device)
    assert not runner.hidden.any()  # startup warmup must not arm controller memory
    scan = np.full(1080, 5., dtype=np.float32)
    assert runner.predict(scan, 1.) == pytest.approx((.05, .075), abs=1e-6)
    runner.record_command(.01, .02)  # what the downstream cap/selector actually sent
    assert runner.predict(scan, 1.03) == pytest.approx((.07, .11), abs=1e-6)
    assert runner.hidden.cpu().numpy().tolist() == [[[2., 2.]]]
    # Neither a stale scan nor a rejected scan may retain this command/state.
    assert runner.predict(scan, 1.5) == pytest.approx((.05, .075), abs=1e-6)
    with pytest.raises(ValueError):
        runner.predict(np.full(1080, np.nan), 1.525)
    assert runner.predict(scan, 1.55) == pytest.approx((.05, .075), abs=1e-6)


def artifact(path, **overrides):
    metadata = dict(format='f1tenth-physical-lidar-v1', lidar_frames=4, obs_dim=4320,
                    rays_per_frame=1080, fov_rad=4.7, max_range_m=30.,
                    max_steer=.48, min_speed=1., max_speed=6.)
    metadata.update(overrides)
    model = torch.jit.trace(EchoPhysical(), torch.zeros(1, 4320))
    torch.jit.save(model, str(path), _extra_files={'metadata.json': json.dumps(metadata)})
    return path


@pytest.mark.parametrize('device', ['cpu']+(['cuda'] if torch.cuda.is_available() else []))
def test_raw_scan_history_and_long_gap_reset(tmp_path, device):
    runner = module.StandalonePolicy(artifact(tmp_path/'policy.ts'), device=device)
    assert runner.predict(np.full(1080, 5.), 1.) == pytest.approx((0., 1.05), abs=1e-6)
    assert runner.predict(np.full(1080, 6.), 1.025) == pytest.approx((.001, 1.0525), abs=1e-6)
    assert runner.predict(np.full(1080, 10.), 2.) == pytest.approx((0., 1.1), abs=1e-6)
    runner.reset()
    assert runner.predict(np.full(1080, 15.), 3.) == pytest.approx((0., 1.15), abs=1e-6)


def test_invalid_scan_discards_temporal_state(tmp_path):
    runner = module.StandalonePolicy(artifact(tmp_path/'policy.ts'))
    runner.predict(np.full(1080, 5.), 1.)
    with pytest.raises(ValueError):
        runner.predict(np.full(1080, np.nan), 1.025)
    assert not runner.history
    assert runner.predict(np.full(1080, 7.), 1.05)[0] == 0.


def test_missing_or_incompatible_contract_is_rejected(tmp_path):
    plain = torch.jit.trace(EchoPhysical(), torch.zeros(1, 4320))
    plain.save(str(tmp_path/'missing.ts'))
    with pytest.raises(ValueError, match='metadata'):
        module.StandalonePolicy(tmp_path/'missing.ts')
    with pytest.raises(ValueError, match='contract'):
        module.StandalonePolicy(artifact(tmp_path/'wrong.ts', obs_dim=1080))


def test_startup_requires_stable_timing_and_preserves_empty_controller_state(tmp_path, monkeypatch):
    # Several slow cold calls must occur before construction returns, not after l.
    readings = []
    now = 0.
    for duration in [.3, .2, .1]+[.002]*45:
        readings.extend([now, now+duration]); now += duration+.001
    monkeypatch.setattr(module.time, 'perf_counter', iter(readings).__next__)
    runner = module.StandalonePolicy(artifact(tmp_path/'warmup.ts'))
    assert runner.startup_stats['calls'] >= 12
    assert runner.startup_stats['last_window_max_ms'] < 3.
    assert not runner.history and runner.last_time is None
    assert not runner.hidden.any()
    assert runner.predict(np.full(1080, 5.), 1.) == pytest.approx((0., 1.05), abs=1e-6)


def test_persistently_slow_policy_cannot_finish_startup(tmp_path, monkeypatch):
    readings = [value for i in range(48) for value in (float(i), float(i)+.3)]
    monkeypatch.setattr(module.time, 'perf_counter', iter(readings).__next__)
    with pytest.raises(RuntimeError, match='warmup did not stabilize'):
        module.StandalonePolicy(artifact(tmp_path/'slow.ts'))


def test_warmup_and_live_calls_use_same_jit_execution_mode(tmp_path, monkeypatch):
    from contextlib import contextmanager
    actual = module.torch.jit.optimized_execution
    modes = []
    @contextmanager
    def recorded_mode(enabled):
        modes.append(enabled)
        with actual(enabled):
            yield
    monkeypatch.setattr(module.torch.jit, 'optimized_execution', recorded_mode)
    runner = module.StandalonePolicy(artifact(tmp_path/'execution.ts'))
    warmup_calls = len(modes)
    runner.predict(np.full(1080, 5.), 1.)
    assert warmup_calls >= 12 and len(modes) == warmup_calls+1
    assert all(mode is False for mode in modes)
