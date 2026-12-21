"""Actor deployment equivalence, actual simulator resets and RL terminal credit."""
import numpy as np
import pytest
import torch

from algorithm.imitation.clearance_policy import ClearancePolicy,export_clearance_policy
from train_clearance_rl import gae,load_plants,ROOT,MAP,checkpoint_key
from utils.body_clearance import RasterBodyClearance
from utils.clearance_rl import ClearanceEnvironment,driving_reward


def test_gae_never_bootstraps_across_crash_or_episode_reset():
    rewards=np.array([[1.],[-40.],[2.]],np.float32)
    values=np.array([[3.],[4.],[5.]],np.float32)
    dones=np.array([[0.],[1.],[0.]],np.float32)
    advantages,returns=gae(rewards,dones,values,np.array([7.]),gamma=.9,lam=1.)
    assert returns[:,0]==pytest.approx([1.-.9*40.,-40.,2.+.9*7.])


def test_reward_requires_progress_and_penalizes_wall_approach_and_contact():
    args=dict(progress=0.,clearance=.3,dt=.025,collision=False,complete=False,steer_change=0.)
    stopped=driving_reward(**args)
    assert stopped<0
    assert driving_reward(**dict(args,progress=.1))>stopped
    assert driving_reward(**dict(args,clearance=.01))<stopped
    assert driving_reward(**dict(args,collision=True))<stopped-39.
    assert checkpoint_key(dict(completed=12,mean_lap_s=25.,mean_progress_laps=3.))>checkpoint_key(
        dict(completed=11,mean_lap_s=10.,mean_progress_laps=2.9))


def test_ppo_cached_features_and_exported_actor_execute_identical_learned_correction(tmp_path):
    torch.set_num_threads(1);torch.manual_seed(12)
    actor=ClearancePolicy().eval()
    source=next((ROOT/'results/imitation').glob('8_*/sim2real/driving_policy.ts'))
    old=torch.jit.load(str(source),map_location='cpu');actor.initialize(old)
    raw=torch.rand(2,4320)*10.;previous=torch.tensor([[.1,.2],[-.1,.3]])
    dt=torch.full((2,1),.025);hidden=torch.zeros(1,2,1)
    with torch.no_grad():
        feature,base=actor.encode(raw,previous)
        assert torch.allclose(base,old(raw),atol=1e-6)
        actor.correction[-1].bias.copy_(torch.tensor([.2,-.3]))
        direct,_=actor(raw,hidden,previous,dt)
        cached=actor.apply_action(base,actor.correction(feature),previous,dt)
        assert torch.equal(direct,cached)
    path=tmp_path/'policy.ts';export_clearance_policy(actor,path)
    module=torch.jit.load(str(path))
    with torch.no_grad():assert torch.equal(module(raw,hidden,previous,dt)[0],direct)
    assert abs(direct[:,0]).max()<=.48
    assert direct[:,1].min()>=0 and direct[:,1].max()<=8
    assert all(not p.requires_grad for p in actor.encoder.parameters())


def test_reused_environment_reset_clears_fitted_response_history_and_restores_seeded_start():
    torch.set_num_threads(1)
    env=ClearanceEnvironment(RasterBodyClearance(MAP));families,_=load_plants()
    try:
        first,previous=env.reset(63111,families[0])
        pose=env.car.state.copy()
        for _ in range(15):env.step([.2,3.])
        again,pv=env.reset(63111,families[0])
        assert np.array_equal(env.car.state,pose)
        assert np.array_equal(first,again)
        assert np.array_equal(pv,[0.,-1.])
        assert env.response.time==0.
        assert np.all(np.diff(np.array(env.response.history_t))>=0)
    finally:env.close()


def test_structured_policy_learns_observation_dependent_wall_balance_and_exports_same_action(tmp_path):
    from algorithm.imitation.adaptive_clearance_policy import AdaptiveClearancePolicy
    from search_clearance_policy import export
    import json
    torch.set_num_threads(1)
    actor=AdaptiveClearancePolicy().eval()
    with torch.no_grad():
        for p in actor.encoder.parameters():p.zero_()
        actor.base_head.weight.zero_();actor.base_head.bias.zero_()
        actor.coefficients[3]=.06
    frames=torch.ones(2,4,1080)
    frames[0,:,850:950]=2.;frames[1,:,130:230]=2.
    raw=frames.reshape(2,4320);hidden=torch.zeros(1,2,2)
    previous=torch.tensor([[0.,0.],[0.,0.]]);dt=torch.full((2,1),.025)
    with torch.no_grad():action,_=actor(raw,hidden,previous,dt)
    assert action[0,0].item()==pytest.approx(.06/3.05,abs=1e-6)
    assert action[1,0].item()==pytest.approx(-.06/3.05,abs=1e-6)
    path=tmp_path/'adaptive.ts';export(actor,path)
    extra={'metadata.json':''};module=torch.jit.load(str(path),_extra_files=extra)
    assert json.loads(extra['metadata.json'])['structured_correction_coefficients'][3]==pytest.approx(.06)
    with torch.no_grad():assert torch.equal(action,module(raw,hidden,previous,dt)[0])


def test_steering_lead_remembers_base_output_without_canceling_steady_gain():
    from algorithm.imitation.adaptive_clearance_policy import AdaptiveClearancePolicy
    torch.set_num_threads(1);actor=AdaptiveClearancePolicy().eval()
    with torch.no_grad():
        for p in actor.encoder.parameters():p.zero_()
        actor.base_head.weight.zero_();actor.base_head.bias.zero_()
        actor.base_head.bias[0]=torch.atanh(torch.tensor(.2/.48))
        actor.coefficients[:3]=torch.tensor([.2,.02,2.])
    scan=torch.ones(1,4320);previous=torch.tensor([[.24/.48,0.]])
    hidden=torch.tensor([[[.2,3.5]]]);dt=torch.full((1,1),.1)
    with torch.no_grad():
        steady,memory=actor(scan,hidden,previous,dt)
        hidden[0,0,0]=.15
        advancing,_=actor(scan,hidden,previous,dt)
    assert steady[0,0].item()==pytest.approx(.26,abs=1e-6)
    assert advancing[0,0].item()==pytest.approx(.36,abs=1e-6)
    assert memory[0,0].tolist()==pytest.approx([.2,3.5],abs=1e-6)


def test_search_checkpoint_restores_exact_future_population_and_atomic_json(tmp_path):
    from search_clearance_policy import rng_state,restore_rng,write
    import json
    original=np.random.RandomState(13);original.normal(size=19)
    state=rng_state(original);path=tmp_path/'checkpoint.json'
    write(path,dict(rng=state,generation=2))
    expected=original.normal(size=(24,9))
    restored=np.random.RandomState(0);restore_rng(restored,json.loads(path.read_text())['rng'])
    assert np.array_equal(expected,restored.normal(size=(24,9)))
    assert not path.with_name('checkpoint.json.partial').exists()
    write(path,dict(generation=3))
    assert json.loads(path.read_text())==dict(generation=3)
