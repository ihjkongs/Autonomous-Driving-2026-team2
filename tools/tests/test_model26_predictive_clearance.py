"""Geometry/sign, causal passthrough and physical-command contract tests."""
from pathlib import Path
import sys

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools'))
from model26_predictive_clearance import PredictiveClearance, REFERENCE


def policy(**options):
    torch.set_num_threads(1)
    return torch.jit.script(PredictiveClearance(torch.jit.load(str(REFERENCE)).eval(), **options).eval())


def hallway(left, right):
    angle = np.linspace(-2.35, 2.35, 1080)
    sine = np.sin(angle)
    return torch.tensor(np.where(sine > 0, left/np.maximum(sine, 1e-8),
        -right/np.minimum(sine, -1e-8)).clip(0, 30), dtype=torch.float32)[None]


def state(speed=3., steering=0.):
    h = torch.zeros(1, 59)
    h[:, :16] = steering
    h[:, 16:32] = speed
    h[:, 32:48] = torch.arange(1, 17)*.025
    h[:, 48] = steering
    h[:, 49] = speed
    return h


def test_predictor_detects_body_width_and_mirrored_steering_direction():
    m = policy(margin=.2, horizon=.4, steering_cost=.005)
    for sign in [-1., 1.]:
        scan = hallway(.34 if sign > 0 else 2., 2. if sign > 0 else .34)
        cmd = torch.tensor([[sign*.15, 3.]])
        previous = torch.tensor([[sign*.15/.48, 3./4-1.]])
        with torch.inference_mode():
            action, diagnostic = m.correct(scan, state(3.,sign*.15), cmd, previous, torch.tensor([[.025]]))
        assert sign*float(action[0,0]-cmd[0,0]) < -.001
        assert float(diagnostic[0,3]) < float(diagnostic[0,2])
        assert action[0,1] == cmd[0,1]


def test_empty_scan_is_exact_passthrough_without_fake_obstacles():
    m = policy()
    cmd = torch.tensor([[.08, 2.1]])
    for scan in [torch.full((1,1080),30.), torch.zeros(1,1080)]:
        with torch.inference_mode():
            action, diagnostic = m.correct(scan, state(), cmd, torch.tensor([[0.,-.5]]),torch.tensor([[.025]]))
        assert torch.equal(action,cmd)
        assert torch.isfinite(diagnostic).all()


def test_disabled_wrapper_preserves_full_reference_rollout_and_state():
    m = policy(strength=0.)
    reference = torch.jit.load(str(REFERENCE)).eval()
    scans = np.load(REFERENCE.parent/'preflight_scans.npz')['scans'].astype(np.float32)
    h = torch.zeros(1,1,65); original = h[:,:,:59].clone()
    previous = torch.tensor([[0.,-1.]])
    with torch.inference_mode(),torch.jit.optimized_execution(False):
        for i in range(20):
            x = torch.from_numpy(np.tile(scans[i],4))[None]
            dt = torch.tensor([[.015 + .005*(i%5)]])
            a,h = m(x,h,previous,dt)
            b,original = reference(x,original,previous,dt)
            assert torch.equal(a,b)
            assert torch.equal(h[:,:,:59],original)
            previous = torch.stack([a[:,0]/.48,a[:,1]/4-1.],1)


def test_enabled_commands_respect_slew_speed_and_finite_state():
    m = policy(margin=.25, steering_cost=.005, speed_reduction=3.)
    h = torch.zeros(1,1,65); previous = torch.tensor([[0.,-1.]])
    scan = hallway(.4,1.5).repeat(1,4)
    with torch.inference_mode(),torch.jit.optimized_execution(False):
        for dt in [.001,.01,.025,.05,.1]:
            a,h = m(scan,h,previous,torch.tensor([[dt]]))
            old_s = previous[0,0]*.48; old_v=(previous[0,1]+1)*4
            assert abs(a[0,0]-old_s) <= 3.5*dt + 2e-6
            assert old_v-6*dt-2e-6 <= a[0,1] <= old_v+6*dt+2e-6
            assert abs(a[0,0])<=.480001 and 0<=a[0,1]<=8
            assert torch.isfinite(h).all()
            previous = torch.stack([a[:,0]/.48,a[:,1]/4-1.],1)


def test_vectorized_prediction_matches_stepwise_when_saturation_is_inactive():
    from model26_predictive_clearance_fast import VectorizedClearance
    original=torch.jit.load(str(REFERENCE)).eval()
    fast=torch.jit.script(VectorizedClearance(original,.18,.35,.015,0.).eval())
    slow=policy(margin=.18,horizon=.35,steering_cost=.015)
    scan=hallway(.5,1.)
    h=state(speed=3.,steering=.1)
    choices=torch.tensor([[.04,.08,.1,.12,.16]])
    with torch.inference_mode():
        a,b,n=fast.prediction(scan,h,choices,torch.full_like(choices,3.))
        c,d,m=slow.prediction(scan,h,choices,torch.full_like(choices,3.))
    torch.testing.assert_close(a,c,atol=2e-6,rtol=0)
    torch.testing.assert_close(b,d,atol=2e-6,rtol=0)
    assert torch.equal(n,m)


def test_export_rejects_invalid_design_parameters():
    import pytest
    from model26_predictive_clearance import validate_options
    for options in [(0.,.3,1.,.03,0.,0.),(.2,float('nan'),1.,.03,0.,0.),
                    (.2,.3,2.,.03,0.,0.),(.2,.3,1.,.03,-1.,0.)]:
        with pytest.raises(ValueError):validate_options(*options)
