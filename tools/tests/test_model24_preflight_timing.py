"""Keep correctness work outside timing and retain the25ms rejection boundary."""
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
import model24_exit_preflight as preflight


@pytest.mark.parametrize('p95',[25.01,32.2,36.4])
def test_over_budget_remains_an_error_with_diagnostics(p95):
    report=dict(passed=True,device='cuda:0',actual_inference_p95_ms=p95)
    with pytest.raises(preflight.InferenceBudgetError) as raised:
        preflight.enforce_budget(report)
    assert raised.value.report is report
    assert report['passed'] is False
    assert report['failure']=='inference_budget_exceeded'
    assert report['device']=='cuda:0'


def test_budget_boundary_not_relaxed():
    report=dict(passed=True,actual_inference_p95_ms=25.)
    preflight.enforce_budget(report)
    assert report['passed']


def test_timing_covers_selected_feedback_and_keeps_pacing_outside_measurement(monkeypatch):
    class Clock:
        now=0.
        sleeps=[]
        def counter(self):return self.now
        def sleep(self,seconds):self.sleeps.append(seconds);self.now+=seconds
    clock=Clock()
    monkeypatch.setattr(preflight.time,'perf_counter',clock.counter)
    monkeypatch.setattr(preflight.time,'sleep',clock.sleep)
    class Runner:
        resets=0
        def reset(self):self.resets+=1
        def predict(self,scan,now):clock.now+=.010;return .0,.01
        def record_command(self,*command):clock.now+=.003
    runner=Runner()
    commands,times=preflight.timed_sequence(runner,np.zeros((3,1080),np.float32),8.)
    assert runner.resets==1 and commands.shape==(3,2)
    assert times==pytest.approx([13.,13.,13.])
    assert clock.sleeps==pytest.approx([.012,.012,.012])
