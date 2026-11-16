"""RL update correctness and checkpoint regression checks (2026-11-16)."""
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest
import torch
from algorithm.ppo.agent import Agent as PPO
from algorithm.sac.agent import Agent as SAC
from algorithm.ppo.storage import RolloutBuffer
from utils.vectorize import RunningMeanStd

torch.set_num_threads(1)


def arguments(tmp_path, **overrides):
    (tmp_path/'backup').mkdir(parents=True, exist_ok=True)
    values = dict(backup_dir=str(tmp_path/'backup'), save_dir=str(tmp_path), device='cpu',
        name='validation', algo_idx=0, log_list={}, train_frequency=8,
        discount_factor=.99, obs_dim=3, action_dim=2, action_bound_min=[-1.,-1.],
        action_bound_max=[1.,1.], norm_obs=True, norm_reward=False,
        hidden_dim=16, activation='LeakyReLU', log_std_init=-1., log_std_grad=False,
        lr=3e-4, minibatch_size=4, train_epochs=2, critic_coeff=.5, gae_coeff=.95,
        ent_coeff=.01, max_grad_norm=1., n_envs=1, n_steps=8, max_kl=.01,
        kl_tolerance=2., adaptive_lr_ratio=2., clip_ratio=.2, alpha_lr=3e-4,
        init_entropy_alpha=.1, buffer_size=64, batch_size=8, polyak_tau=.995,
        init_update_steps=0)
    values.update(overrides)
    return SimpleNamespace(**values)


def fill(agent, count=8):
    rng=np.random.RandomState(71)
    for t in range(count):
        state=rng.normal(size=(1, agent.obs_dim)).astype(np.float32)
        with torch.no_grad():
            agent.getAction(state, deterministic=False)
        agent.step(np.array([1.],np.float32), np.array([t==3]), np.array([False]), state+.1)


def test_gae_does_not_cross_timeout_and_bootstraps_rollout_cut():
    b=RolloutBuffer('cpu',.9,1.,1,3,3)
    for reward, done, fail in [(1.,True,False),(100.,True,True),(2.,False,False)]:
        b.addTransition(np.zeros((1,1)),np.zeros((1,2)),np.zeros(1),
            np.array([reward]),np.array([done]),np.array([fail]),np.zeros((1,1)))
    class Constant(torch.nn.Module):
        def forward(self,x): return torch.full((len(x),1),10.)
    batches,_=b.getBatches(RunningMeanStd('s',1),RunningMeanStd('r',1),Constant())
    assert sorted(batches[0][3].tolist()) == pytest.approx([10.,11.,100.])


def test_ppo_behavior_ratios_unchanged_before_update(tmp_path):
    agent=PPO(arguments(tmp_path))
    fill(agent)
    assert agent.obs_rms.count == 0  # preprocessing stayed fixed during rollout
    batches,_=agent.replay_buffer.getBatches(agent.obs_rms,agent.reward_rms,agent.critic)
    for states,actions,old_logp,_,_ in batches:
        assert torch.allclose(agent.actor(states).log_prob(actions).sum(-1),old_logp,atol=1e-6)
    before=[p.detach().clone() for p in agent.actor.parameters()]
    metrics=agent.train(8)
    assert all(np.isfinite(v) for v in metrics.values())
    assert any(not torch.equal(a,b) for a,b in zip(before,agent.actor.parameters()))
    assert agent.obs_rms.count == 8
    assert not agent.replay_buffer.storage[0]
    assert not agent.actor.log_std.requires_grad


def test_sac_alpha_optimizer_and_target_survive_resume(tmp_path):
    args=arguments(tmp_path)
    agent=SAC(args)
    fill(agent)
    assert all(np.isfinite(v) for v in agent.train(8).values())
    Path(agent.checkpoint_dir).mkdir()
    agent.save(log=False)
    restored=SAC(args)
    restored.load()
    assert restored.alpha_optim.param_groups[0]['params'][0] is restored.log_entropy_alpha
    for a,b in zip(agent.target_critic.parameters(),restored.target_critic.parameters()):
        assert torch.equal(a,b)
    fill(restored)
    before=restored.log_entropy_alpha.detach().clone()
    assert all(np.isfinite(v) for v in restored.train(16).values())
    assert not torch.equal(before,restored.log_entropy_alpha)


def test_ppo_resume_keeps_learning_rate_and_predictions(tmp_path):
    args=arguments(tmp_path)
    agent=PPO(args)
    fill(agent)
    agent.train(8)
    Path(agent.checkpoint_dir).mkdir()
    agent.save(log=False)
    restored=PPO(args)
    restored.load()
    assert restored.lr == agent.lr == restored.optimizer.param_groups[0]['lr']
    obs=np.array([[1.,2.,3.]],np.float32)
    with torch.no_grad():
        assert torch.equal(agent.getAction(obs),restored.getAction(obs))


def test_squashed_action_extremes_have_finite_sampling_gradients():
    from algorithm.common.models import SquashedNormal
    mean=torch.tensor([[30.,-30.]],requires_grad=True)
    distribution=SquashedNormal(mean,torch.ones_like(mean))
    action=distribution.rsample()
    loss=distribution.log_prob(action).sum()
    loss.backward()
    assert torch.isfinite(loss) and torch.isfinite(mean.grad).all()
    assert action.abs().max() <= 1.
