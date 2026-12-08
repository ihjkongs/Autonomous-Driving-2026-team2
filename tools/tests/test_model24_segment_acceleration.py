"""Contracts that matter to the binary rate controller, independent of lap time."""
from pathlib import Path
import sys

import numpy as np
import pytest
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools'))
from model24_segment_acceleration import SegmentAcceleration, SOURCE, REFERENCE


@pytest.fixture(scope='module')
def policy():
    torch.set_num_threads(1)
    ref = dict(np.load(REFERENCE)); templates = np.empty((244,10,136), np.float32)
    labels = np.zeros(244, np.float32)
    for i in range(244):
        examples = ref['descriptors'][ref['bins']//2 == i].astype(np.float32)
        templates[i] = examples[np.arange(10) % len(examples)]
    labels[60:100] = 1.; labels[170:220] = 3.
    parent = torch.jit.load(str(SOURCE)).eval()
    return torch.jit.script(SegmentAcceleration(parent, templates, labels, float(ref['length'])).eval())


def observed_scan(policy, bin_id):
    distances = torch.expm1(policy.templates[bin_id,0]).numpy()
    return torch.tensor(np.interp(np.linspace(0,135,1080), np.arange(136), distances), dtype=torch.float32)[None]


def test_binary_state_and_obstruction_revocation(policy):
    memory = torch.zeros(1,252); memory[0,80] = 1.; scan = observed_scan(policy,80)
    for _ in range(8):
        memory = policy.classify(scan,memory,torch.tensor([0.]),torch.tensor([.025]))
    assert memory[0,244] == 1 and memory[0,246] == 6 and memory[0,247] == 1
    scan[:,527:553] = .4
    blocked = policy.classify(scan,memory,torch.tensor([0.]),torch.tensor([.025]))
    assert blocked[0,244] == 0 and blocked[0,246] == 3


@pytest.mark.parametrize('bin_id',[80,150,190])
def test_original_steering_and_final_rate_bound(policy,bin_id):
    hidden = torch.zeros(1,1,311); hidden[0,0,59+bin_id] = 1.
    hidden[0,0,304] = .2
    scan = observed_scan(policy,bin_id).repeat(1,4)
    previous = torch.tensor([[.10,0.]])  #4 m/s selected command
    dt = torch.tensor([[.025]])
    with torch.inference_mode(),torch.jit.optimized_execution(False):
        action,state = policy(scan,hidden,previous,dt)
        original, original_state = policy.original(scan,hidden[:,:,:59],previous,dt)
    assert torch.equal(action[:,0],original[:,0])
    assert torch.equal(state[:,:,:59],original_state)
    amax = float(state[0,0,305]); assert amax in (3.,6.)
    assert 4.-6*.025-2e-6 <= action[0,1] <= 4.+amax*.025+2e-6
    assert torch.isfinite(state).all()


def test_ambiguous_scan_does_not_enable_boost(policy):
    state = policy.classify(torch.full((1,1080),30.),torch.zeros(1,252),
                            torch.tensor([0.]),torch.tensor([.025]))
    assert state[0,244] == 0 and state[0,246] == 3
