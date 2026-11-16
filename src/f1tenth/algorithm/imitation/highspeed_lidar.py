"""Spatial CNN with chronological scans and an optional measured speed feature."""
import math
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from .lidar_policy import TemporalLidarPolicy


class HighSpeedLidarPolicy(nn.Module):
    def __init__(self, frames=4, speed_input=False, max_speed=8., fusion='linear'):
        super().__init__()
        self.frames = frames
        self.speed_input = speed_input
        self.max_speed = max_speed
        self.obs_dim = frames * 1080 + int(speed_input)
        # Preserve model 5's spatial encoder and fixed physical preprocessing.
        self.encoder = TemporalLidarPolicy(frames).encoder[:-1]
        if fusion not in ('linear', 'nonlinear'):
            raise ValueError('fusion must be linear or nonlinear')
        self.fusion = fusion
        width = 128 + int(speed_input)
        self.head = (nn.Linear(width, 2) if fusion == 'linear' else
                     nn.Sequential(nn.Linear(width, 128), nn.SiLU(),
                                   nn.Linear(128, 64), nn.SiLU(), nn.Linear(64, 2)))

    def action_mean(self, raw):
        scans = raw[..., :self.frames*1080].reshape(-1, self.frames, 1080).clamp(0., 30.)
        distance = torch.log1p(F.avg_pool1d(scans, 4)) / math.log(31.)
        motion = ((distance[:, 1:] - distance[:, :-1]) * 10.).clamp(-1., 1.)
        features = self.encoder(torch.cat([distance, motion], dim=1))
        if self.speed_input:
            speed = raw[..., -1:].reshape(-1, 1) / self.max_speed
            features = torch.cat([features, speed], dim=-1)
        result = torch.tanh(self.head(features))
        return result[0] if raw.dim() == 1 else result

    def forward(self, raw):
        mean = self.action_mean(raw)
        return torch.distributions.Normal(mean, torch.full_like(mean, .1))


def history_indices(episodes, frames=4):
    """Replicate the initial frame; never cross a contiguous episode boundary."""
    episodes = np.asarray(episodes)
    if episodes.ndim != 1 or not len(episodes) or frames < 1:
        raise ValueError('Nonempty episode vector and positive frames required')
    starts = np.r_[0, np.flatnonzero(episodes[1:] != episodes[:-1]) + 1]
    if len(np.unique(episodes[starts])) != len(starts):
        raise ValueError('Episode rows must be contiguous; sparse DAgger rows need new collection')
    floor = np.maximum.accumulate(np.isin(np.arange(len(episodes)), starts) * np.arange(len(episodes)))
    return np.maximum(np.arange(len(episodes))[:, None] - np.arange(frames-1, -1, -1), floor[:, None])
