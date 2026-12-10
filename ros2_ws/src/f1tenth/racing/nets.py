"""Networks for the racing policy. BCPolicy is a plain MLP with fixed observation normalization;
`to_numpy` / `NumpyPolicy` run the same thing without torch (for the car node)."""
import numpy as np
import torch
import torch.nn as nn


def mlp(i, o, hidden=(256, 256), act=nn.ELU):
    layers, d = [], i
    for h in hidden:
        layers += [nn.Linear(d, h), act()]
        d = h
    layers.append(nn.Linear(d, o))
    return nn.Sequential(*layers)


class BCPolicy(nn.Module):
    def __init__(self, obs_dim, act_dim=2, hidden=(256, 256)):
        super().__init__()
        self.net = mlp(obs_dim, act_dim, hidden)
        self.register_buffer('obs_mean', torch.zeros(obs_dim))
        self.register_buffer('obs_std', torch.ones(obs_dim))
        self.hidden = hidden

    def norm(self, obs):
        return (obs - self.obs_mean) / self.obs_std

    def forward(self, obs):
        return torch.tanh(self.net(self.norm(obs)))


class ResidualActorCritic(nn.Module):
    """residual u ~ N(mu(obs, a_bc), std); applied action = clip(a_bc + scale * clip(u, -1, 1), -1, 1).
    The last actor layer starts at zero, so training starts exactly at the BC policy."""

    def __init__(self, obs_dim, act_dim=2, hidden=(256, 256), init_std=0.3, priv_dim=0):
        super().__init__()
        self.actor = mlp(obs_dim + act_dim, act_dim, hidden, nn.Tanh)
        self.critic = mlp(obs_dim + act_dim + priv_dim, 1, hidden, nn.Tanh)  # priv_dim > 0: asymmetric critic
        self.priv_dim = priv_dim
        nn.init.zeros_(self.actor[-1].weight); nn.init.zeros_(self.actor[-1].bias)
        self.log_std = nn.Parameter(torch.full((act_dim,), float(np.log(init_std))))

    def dist(self, x):
        return torch.distributions.Normal(self.actor(x), self.log_std.exp())

    def value(self, x):
        return self.critic(x).squeeze(-1)


def to_numpy(seq):
    """list of (W, b) from an nn.Sequential of Linear / activation."""
    return [(m.weight.detach().cpu().numpy(), m.bias.detach().cpu().numpy()) for m in seq if isinstance(m, nn.Linear)]


from racing.numpy_policy import NumpyPolicy  # noqa: E402,F401  (torch-free, for the car node)
