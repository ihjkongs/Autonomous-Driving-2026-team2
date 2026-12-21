import numpy as np
import torch

from algorithm.imitation.trajectory_policy import TrajectoryPolicy,export_trajectory_policy
from algorithm.imitation.adaptive_trajectory_policy import AdaptiveTrajectoryPolicy,export_adaptive_trajectory
from train_clearance_rl import StandalonePolicy


def test_frozen_perception_adaptation_warm_start_and_cached_sequence_match(tmp_path):
    torch.set_num_threads(1);torch.manual_seed(15)
    source=TrajectoryPolicy().eval();file=tmp_path/'source.ts';export_trajectory_policy(source,file)
    module=torch.jit.load(str(file));actor=AdaptiveTrajectoryPolicy().eval();actor.initialize(module)
    raw=torch.rand(2,4320)*10.;previous=torch.tensor([[0.,-1.],[.2,.4]])
    hidden=torch.zeros(1,2,128);dt=torch.full((2,1),.025)
    with torch.no_grad():
        desired,aux=source.targets(raw)
        features=actor.encode(raw)
        targets,estimates,factors,_=actor.sequence(features[:,None],previous[:,None],hidden)
        assert torch.allclose(desired,targets[:,0],atol=1e-6)
        assert torch.allclose(aux,estimates[:,0],atol=1e-6)
        expected,_=actor(raw,hidden,previous,dt)
    output=tmp_path/'adaptive.ts';export_adaptive_trajectory(actor,output)
    runner=StandalonePolicy(output)
    with torch.no_grad():actual=runner.module(raw,hidden,previous,dt)[0]
    assert torch.equal(expected,actual)
    assert runner.metadata['hidden_size']==128
    assert all(not p.requires_grad for p in actor.encoder.parameters())
    scan=np.ones(1080,np.float32)
    first=runner.predict(scan,0.);runner.predict(scan,.025);runner.reset()
    assert first==runner.predict(scan,1.)
