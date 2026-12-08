"""Locality, uncertainty handling and original-command passthrough."""
from pathlib import Path
import sys

import numpy as np
import pytest
import torch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from model26_jturn_profile import resolve


@pytest.fixture(scope='module')
def module():
    torch.set_num_threads(1)
    return torch.jit.load(str(ROOT/resolve()['policy_relative'])).eval()


def scan_for_bin(module,bin_id):
    profile=torch.expm1(module.locator.templates[bin_id,0]).numpy()
    return torch.tensor(np.interp(np.linspace(0,135,1080),np.arange(136),profile),dtype=torch.float32)[None]


def test_place_enters_only_the_selected_corner(module):
    for bin_id,expected in [(80,False),(161,True),(210,False)]:
        memory=torch.zeros(1,250);memory[0,bin_id]=1.
        scan=scan_for_bin(module,bin_id)
        for _ in range(8):
            memory=module.locator(scan,memory,torch.tensor([0.]),torch.tensor([.025]))
        assert bool(memory[0,244])==expected


def test_uncertain_or_missing_observations_immediately_disable_correction(module):
    for missing in [0.,30.]:
        memory=torch.zeros(1,250);memory[0,161]=1.;memory[0,244]=1.;memory[0,245]=.2
        out=module.locator(torch.full((1,1080),missing),memory,torch.tensor([0.]),torch.tensor([.025]))
        assert out[0,244]==0.


@pytest.mark.parametrize('bin_id',[80,161,210])
def test_same_input_baseline_state_and_speed_are_exact(module,bin_id):
    hidden=torch.zeros(1,1,315);hidden[0,0,65+bin_id]=1.;hidden[0,0,310]=.2
    scan=scan_for_bin(module,bin_id).repeat(1,4)
    previous=torch.tensor([[.10,0.]]);dt=torch.tensor([[.025]])
    with torch.inference_mode(),torch.jit.optimized_execution(False):
        actual,h=module(scan,hidden,previous,dt)
        original,oh=module.guard.original(scan,hidden[:,:,:59],previous,dt)
    assert torch.equal(h[:,:,:59],oh)
    assert torch.equal(actual[:,1],original[:,1])
    if h[0,0,309]==0.:assert torch.equal(actual,original)
    if bin_id in [80,210]:assert h[0,0,309]==0.
    assert torch.isfinite(h).all()


def test_startup_requires_confirmation_without_manual_pose(module):
    scan=scan_for_bin(module,161)
    memory=torch.zeros(1,250);memory[0,161]=1.
    first=module.locator(scan,memory,torch.tensor([0.]),torch.tensor([.025]))
    assert first[0,244]==0.
    for _ in range(4):first=module.locator(scan,first,torch.tensor([0.]),torch.tensor([.025]))
    assert first[0,244]==1.
