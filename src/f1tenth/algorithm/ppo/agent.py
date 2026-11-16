from algorithm.common import *
from utils.color import cprint

from .storage import RolloutBuffer

import os
import numpy as np
import torch
from torch.nn.utils.clip_grad import clip_grad_norm_
from torch.distributions.kl import kl_divergence

EPS = 1e-8
        

class Agent(AgentBase):
    def __init__(self, args):
        super().__init__(args)

        # for training
        self.lr = args.lr
        self.minibatch_size = args.minibatch_size
        self.train_epochs = args.train_epochs
        self.critic_coeff = args.critic_coeff
        self.gae_coeff = args.gae_coeff
        self.ent_coeff = args.ent_coeff
        self.max_grad_norm = args.max_grad_norm
        self.n_envs = args.n_envs
        self.n_steps = args.n_steps

        # for trust region
        self.max_kl = args.max_kl
        self.kl_tolerance = args.kl_tolerance
        self.adaptive_lr_ratio = args.adaptive_lr_ratio
        self.clip_ratio = args.clip_ratio
        
        # for model
        self.actor = Actor(args).to(self.device)
        self.critic = Critic(args).to(self.device)
        self.optimizer = torch.optim.Adam(list(self.actor.parameters()) + list(self.critic.parameters()), lr=self.lr)

        # for buffer
        self.replay_buffer = RolloutBuffer(
            self.device, self.discount_factor,
            self.gae_coeff, self.n_envs, self.n_steps, self.minibatch_size)

    
    def step(self, rewards, dones, fails, next_states):
        self.replay_buffer.addTransition(self.state, self.action, self.log_prob, rewards, dones, fails, next_states)

        # Keep preprocessing fixed throughout collection and all PPO epochs.

    def train(self, steps):
        minibatches, total_states = self.replay_buffer.getBatches(
            self.obs_rms, self.reward_rms, self.critic)
        # Freeze targets and behavior-policy inputs across optimization epochs.
        tensors = [torch.cat([batch[i] for batch in minibatches]) for i in range(5)]
        with torch.no_grad():
            old = self.actor(total_states)
        raw_states = np.concatenate([[row[0] for row in env] for env in self.replay_buffer.storage])
        raw_rewards = np.asarray([row[3] for env in self.replay_buffer.storage for row in env])
        epochs = 0
        for _ in range(self.train_epochs):
            epochs += 1
            for batch in self.replay_buffer.getMiniBatches(*tensors):
                states, actions, old_log_probs, targets, advantages = batch
                distribution = self.actor(states)
                critic_loss = (self.critic(states).squeeze(-1) - targets).square().mean()
                ratios = (distribution.log_prob(actions).sum(-1) - old_log_probs).exp()
                clipped = ratios.clamp(1. - self.clip_ratio, 1. + self.clip_ratio)
                actor_loss = -torch.minimum(ratios * advantages, clipped * advantages).mean()
                entropy = distribution.entropy().sum(-1).mean()
                loss = actor_loss + self.critic_coeff * critic_loss - self.ent_coeff * entropy
                self.optimizer.zero_grad(set_to_none=True)
                loss.backward()
                clip_grad_norm_(list(self.actor.parameters()) + list(self.critic.parameters()), self.max_grad_norm)
                self.optimizer.step()
            with torch.no_grad():
                current = self.actor(total_states)
                kl = kl_divergence(old, current).sum(-1).mean()
                entropy = current.entropy().sum(-1).mean()
            if kl > self.max_kl * self.kl_tolerance:
                break
        self.replay_buffer.initialize()
        if self.norm_obs:
            self.obs_rms.update(raw_states)
        if self.norm_reward:
            self.reward_rms.update(raw_rewards)
        if kl > self.max_kl * self.kl_tolerance:
            self.lr = max(1e-6, self.lr / self.adaptive_lr_ratio)
        elif kl < self.max_kl / self.kl_tolerance:
            self.lr = min(1e-3, self.lr * self.adaptive_lr_ratio)
        for group in self.optimizer.param_groups:
            group['lr'] = self.lr

        train_results = {
            'critic_loss':critic_loss.item(),
            'actor_loss':actor_loss.item(),
            'kl':kl.item(),
            'entropy':entropy.item(),
            'epochs':epochs,
            'lr': self.lr
            }
        return train_results

    def save(self, model_num=None, log=True):
        if model_num is None:
            checkpoint_file = f"{self.checkpoint_dir}/model.pt"
            # for sim2real
            self.obs_rms.save(self.sim2real_dir)
            self.reward_rms.save(self.sim2real_dir)
            torch.save(self.actor, f"{self.sim2real_dir}/actor.pt")
        else:
            checkpoint_file = f"{self.checkpoint_dir}/model_{model_num}.pt"

        # save rms
        self.obs_rms.save(self.save_dir)
        self.reward_rms.save(self.save_dir)

        # save models
        torch.save({
            'actor': self.actor.state_dict(),
            'critic': self.critic.state_dict(),
            'optim': self.optimizer.state_dict(),
            'lr': self.lr,
            }, checkpoint_file)
        if log: cprint(f'[{self.name}] save success.', bold=True, color="blue")

    def load(self, model_num=None):
        # load rms
        self.obs_rms.load(self.save_dir)
        self.reward_rms.load(self.save_dir)

        # load models
        if not os.path.isdir(self.checkpoint_dir):
            os.makedirs(self.checkpoint_dir)
            os.makedirs(self.sim2real_dir)
        if model_num is None:
            checkpoint_file = f"{self.checkpoint_dir}/model.pt"
        else:
            checkpoint_file = f"{self.checkpoint_dir}/model_{model_num}.pt"
        if os.path.isfile(checkpoint_file):
            checkpoint = torch.load(checkpoint_file)
            self.actor.load_state_dict(checkpoint['actor'])
            self.critic.load_state_dict(checkpoint['critic'])
            self.optimizer.load_state_dict(checkpoint['optim'])
            self.lr = checkpoint.get('lr', self.optimizer.param_groups[0]['lr'])
            cprint(f'[{self.name}_{self.algo_idx}] load success.', bold=True, color="blue")
        else:
            self.actor.initialize()
            self.critic.initialize()
            cprint(f'[{self.name}] load fail.', bold=True, color="red")