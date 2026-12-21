"""Response dynamics, recurrent export and sequence isolation without ROS."""
import json
from pathlib import Path
import sys

import numpy as np
import pytest
import torch

from algorithm.imitation.response_policy import ResponsePolicy
from utils.response_learning import EffectiveResponse, randomized_parameters


def test_actual_training_selection_and_final_seed_overlap_is_rejected():
    from finalize_response_policy import assert_independent
    assert_independent([9400,9600,9700],[12000,12001],[13000,13001])
    with pytest.raises(ValueError,match='disjoint'):
        assert_independent([9400,9700],[9700,9701],[9800])

sys.path.insert(0, str(Path(__file__).resolve().parents[3]/'f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.standalone_policy import StandalonePolicy


def test_response_has_dead_time_and_inertia():
    p = [1., 0., .1, .1, 3., 1., 0., .2, .1, 2., 3.]
    plant = EffectiveResponse(p, .025)
    state = np.zeros(7)
    # ZOH interpolation can begin moving close to the end of the delay.
    delta, speed = plant.update(.3, 4., state)
    assert delta == 0 and speed == 0
    for _ in range(20):
        state[2], state[3] = plant.update(.3, 4., state)
    assert 0 < state[2] < .301 and 0 < state[3] <= 1.05
    previous = state[3]
    state[2], state[3] = plant.update(0., 0., state)
    assert state[3] > previous-.1


def test_parameter_sampling_does_not_mutate_base():
    p = np.array([1., 0., .1, .1, 3., 1., 0., .2, .1, 2., 3.])
    original = p.copy()
    a = randomized_parameters(p, 1)
    b = randomized_parameters(p, 1)
    assert np.array_equal(p, original) and np.array_equal(a, b)
    assert not np.array_equal(a, p)


def test_recurrent_export_step_matches_sequence_and_reset(tmp_path):
    from train_response_policy import export
    torch.set_num_threads(1); torch.manual_seed(11)
    actor = ResponsePolicy().eval()
    # Nonzero recurrent head ensures this exercises stored memory.
    torch.nn.init.normal_(actor.head.weight, std=.1)
    path = tmp_path/'policy.ts'; export(actor, path)
    runner = StandalonePolicy(path)
    assert runner.recurrent and runner.metadata['min_speed']==0.
    scan = np.full(1080, 3., np.float32)
    first = runner.predict(scan, 1.)
    second = runner.predict(scan, 1.025)
    assert first != second
    runner.reset()
    assert runner.predict(scan, 2.) == pytest.approx(first, abs=1e-6)
    assert runner.predict(scan, 3.) == pytest.approx(first, abs=1e-6)
    runner.record_command(.1, 2.)
    assert runner.previous_command.cpu().numpy()[0] == pytest.approx([.1/.48, -1./3.])
    with pytest.raises(ValueError):
        runner.predict(np.full(1080, np.nan), 3.025)
    assert not runner.history and torch.count_nonzero(runner.hidden)==0


def test_sequences_pad_history_and_mask_only_noninitial_burnin(tmp_path):
    from train_response_policy import SequenceData
    ep = tmp_path/'data/episode0000'; ep.mkdir(parents=True)
    n=100
    np.savez(ep/'episode.npz', scans=np.repeat(np.arange(n, dtype=np.float32)[:, None],1080,1),
             actions=np.tile([.1, 2.],(n,1)).astype(np.float32),
             previous=np.tile([0.,1.],(n,1)).astype(np.float32))
    sampler = SequenceData([tmp_path/'data'])
    x, prev, y, weights = sampler.batch(batch=32)
    assert all(a.dtype==np.float32 for a in [x,prev,y,weights])
    assert x.shape==(32,48,4320)
    for frames, weight in zip(x.reshape(32,48,4,1080), weights):
        start=frames[0,-1,0]
        assert frames[0,:,0].tolist()==np.maximum(0,start-np.arange(3,-1,-1)).tolist()
        assert bool(np.any(weight[:16])) == (start==0)


def test_recurrent_sequence_and_streaming_inference_are_equal():
    torch.set_num_threads(1); torch.manual_seed(12)
    actor=ResponsePolicy().eval()
    scans=torch.rand(2,5,4320)*5
    prev=torch.rand(2,5,2)*2-1
    dt=torch.full((2,5,1),.025)
    h=torch.zeros(1,2,96)
    with torch.no_grad():
        sequence,h1=actor.sequence(scans,prev,dt,h)
        steps=[]
        for i in range(5):
            physical,h=actor(scans[:,i],h,prev[:,i],dt[:,i])
            steps.append(torch.stack([physical[:,0]/.48,physical[:,1]/3.-1.],-1))
    assert torch.allclose(torch.stack(steps,1),sequence,atol=1e-6)
    assert torch.allclose(h,h1,atol=1e-6)
    with torch.no_grad():
        a,_=actor(scans[:,0],torch.zeros(1,2,96),prev[:,0],torch.full((2,1),.02))
        b,_=actor(scans[:,0],torch.zeros(1,2,96),prev[:,0],torch.full((2,1),.03))
    assert torch.equal(a,b)  # Untrained time feature cannot inject random jitter.
