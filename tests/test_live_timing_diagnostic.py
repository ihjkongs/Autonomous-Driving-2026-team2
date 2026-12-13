import importlib.util
import json

import pytest
from trial_profile import ROOT, runtime_files


@pytest.fixture
def diagnostic():
    path = ROOT/'diagnostics/watch_v10b_live.py'
    spec = importlib.util.spec_from_file_location('v10b_live_timing', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_statistics_and_empty_observation_are_explicit(diagnostic):
    assert diagnostic.statistics([]) is None
    assert diagnostic.statistics([1., 2., 3., 4.]) == dict(samples=4, median=2.5,
        p95=pytest.approx(3.85), maximum=4., mean=2.5)
    report = diagnostic.report([], [], 15.)
    assert report['policy_compute_ms'] is None
    assert report['latest_guard_status'] is None
    assert report['inference_performed'] is report['motor_commands_sent'] is False
    json.dumps(report, allow_nan=False)


def test_live_summary_separates_modes_input_age_and_reported_compute(diagnostic):
    rows = []
    for i in range(130):
        rows.append(dict(received_s=i*.025, input_age_ms=40., packet=dict(
            valid=True, compute_ms=float(i), quality=.94, mode='wide' if i > 125 else 'track',
            localization_ms=float(i)*.9, localization_twin_active=i < 10,
            localization_challenger_active=False)))
    rows.append(dict(received_s=3.3, input_age_ms=200., packet=dict(valid=False, error='bad scan')))
    status = dict(readiness_reason='compute_budget_exceeded', quality=.94, compute_p95_ms=28.8)
    report = diagnostic.report(rows, [status], 4.)
    assert report['candidate_messages'] == 131 and report['valid_candidates'] == 130
    assert report['last_120_valid_compute_ms']['median'] == 69.5
    assert report['frames_over_25ms'] == 104
    assert report['localization_ms']['maximum'] == pytest.approx(116.1)
    assert report['background_localizer_compute_ms']['twin']['samples'] == 10
    assert report['background_localizer_compute_ms']['challenger'] is None
    assert report['by_localization_mode']['wide']['compute_ms']['samples'] == 4
    assert report['latest_guard_status'] == status
    assert report['invalid_candidate_errors'] == {'bad scan': 1}
    assert report['slowest_candidates'][0]['packet']['compute_ms'] == 129.
    assert report['input_stamp_to_listener_ms']['maximum'] == 200.
    assert report['candidate_listener_interarrival_ms']['median'] == pytest.approx(25.)
    json.dumps(report, allow_nan=False)


def test_readonly_diagnostic_is_outside_the_checked_runtime(diagnostic):
    assert ROOT/'diagnostics/watch_v10b_live.py' not in runtime_files()
