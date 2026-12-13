"""Verify the diagnostic does not admit live driving or alter the pipeline."""
import importlib.util
import numpy as np

from trial_profile import ROOT, runtime_digest


def load_diagnostic():
    spec = importlib.util.spec_from_file_location('v10b_diagnostic', ROOT/'diagnostics/profile_v10b_runtime.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_component_timing_keeps_commands_pose_and_localization_quality_bit_exact(monkeypatch):
    diagnostic = load_diagnostic()
    original_load = np.load
    fixture_fields = []

    class TrackedFixture:
        def __init__(self, archive):
            self.archive = archive

        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.archive.close()

        def __getitem__(self, key):
            fixture_fields.append(key)
            return self.archive[key]

    def tracked_load(path, *args, **kwargs):
        archive = original_load(path, *args, **kwargs)
        if str(path).endswith('fixtures/qualifying_real_900.npz'):
            return TrackedFixture(archive)
        return archive

    monkeypatch.setattr(np, 'load', tracked_load)
    before = runtime_digest()
    report, selected = diagnostic.record(3., paced=False, frames=100)
    # Per-frame npz indexing would time repeated full-scan-array decompression.
    assert fixture_fields.count('scans') == 1
    assert fixture_fields.count('amin') == fixture_fields.count('ainc') == 1
    parity = diagnostic.check_parity(3., selected)
    assert parity['commands_pose_quality_phase_bit_exact']
    assert parity['maximum_absolute_error'] == 0.
    assert report['diagnostic_only'] and not report['creates_preflight_receipt']
    assert not report['motor_commands_sent']
    assert report['preflight_thresholds_unchanged'] == dict(p95_ms=25., single_call_ms=100.)
    assert report['measured_frames'] == 92
    assert np.isclose(sum(report['component_mean_fractions'].values()), 1.)
    assert before == runtime_digest()


def test_percentile_summary_does_not_mistake_mean_for_median():
    values = load_diagnostic().statistics([1., 2., 100.])
    assert values['median_ms'] == 2.
    assert values['mean_ms'] > 30.
