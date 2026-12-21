"""Recurrent LiDAR-only actuator policy with explicit per-vehicle state.

No fitted compensation equation is packaged in this model. The previous command
and GRU state are internal controller memory, not additional vehicle sensors.
"""
import math
from typing import Tuple

import torch
from torch import nn
from torch.nn import functional as F

from algorithm.imitation.lidar_policy import TemporalLidarPolicy


class ResponsePolicy(nn.Module):
    def __init__(self, hidden_size=96, max_speed=6., steering_saturation=1., command_limits=False):
        super().__init__()
        if not math.isfinite(max_speed) or max_speed <= 0:
            raise ValueError('Policy maximum speed must be finite and positive')
        self.max_speed = float(max_speed)
        if not math.isfinite(steering_saturation) or steering_saturation < 1.:
            raise ValueError('Steering saturation scale must be finite and at least1')
        self.steering_saturation = float(steering_saturation)
        self.command_limits = bool(command_limits)
        base = TemporalLidarPolicy(4)
        self.encoder = nn.Sequential(*list(base.encoder.children())[:-1])
        self.base_head = base.encoder[-1]
        self.memory = nn.GRU(128+3, hidden_size, batch_first=True)
        # Fixed-40Hz training makes the elapsed-time feature identically zero.
        # Its otherwise random weights must not inject untrained clock jitter.
        with torch.no_grad():
            self.memory.weight_ih_l0[:, -1].zero_()
        self.head = nn.Linear(hidden_size, 2)
        nn.init.zeros_(self.head.weight); nn.init.zeros_(self.head.bias)
        self.hidden_size = hidden_size

    @torch.jit.ignore
    def initialize_from_model8(self, module):
        state = module.actor.state_dict()
        self.encoder.load_state_dict({k[len('encoder.'):]: v for k, v in state.items()
                                      if k.startswith('encoder.') and
                                      k[len('encoder.'):] in self.encoder.state_dict()})
        self.base_head.load_state_dict({'weight': state['encoder.11.weight'],
                                        'bias': state['encoder.11.bias']})

    def features(self, raw):
        scans = raw.reshape(-1, 4, 1080).clamp(0., 30.)
        distance = torch.log1p(F.avg_pool1d(scans, 4))/math.log(31.)
        motion = ((distance[:, 1:]-distance[:, :-1])*10.).clamp(-1., 1.)
        return self.encoder(torch.cat([distance, motion], 1))

    def candidate_sequence(self, scans, previous, dt, hidden):
        batch, steps = scans.shape[:2]
        feature = self.features(scans.reshape(-1, 4320)).reshape(batch, steps, 128)
        state, hidden = self.memory(torch.cat([feature, previous, dt/.025-1.], -1), hidden)
        old = torch.tanh(self.base_head(feature))
        # Preserve Model8's physical [1,6] warm start in the new output range.
        half = self.max_speed*.5
        base = torch.stack([old[..., 0]/self.steering_saturation,
                            old[..., 1]*(2.5/half)+(3.5/half-1.)], -1)
        logits = torch.atanh(base.clamp(-.96, .96))+self.head(state)
        candidate = torch.tanh(logits)
        return torch.stack([(candidate[...,0]*self.steering_saturation).clamp(-1.,1.),
                            candidate[...,1]],-1),hidden

    def limit_commands(self, candidate, previous):
        if not self.command_limits:
            return candidate
        # Structural bounds match the frozen teacher at its nominal40Hz.
        # They are not a learned wall-clearance controller or motor limits.
        steer_step=3.5*.025/.48
        half=self.max_speed*.5
        steering=torch.maximum(previous[...,0]-steer_step,
                               torch.minimum(previous[...,0]+steer_step,candidate[...,0]))
        speed=torch.maximum(previous[...,1]-4.*.025/half,
                             torch.minimum(previous[...,1]+3.*.025/half,candidate[...,1]))
        return torch.stack([steering.clamp(-1.,1.),speed.clamp(-1.,1.)],-1)

    def sequence(self, scans, previous, dt, hidden):
        candidate,hidden=self.candidate_sequence(scans,previous,dt,hidden)
        return self.limit_commands(candidate,previous),hidden

    def forward(self, scans: torch.Tensor, hidden: torch.Tensor,
                previous: torch.Tensor, dt: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        action, hidden = self.sequence(scans.unsqueeze(1), previous.unsqueeze(1),
                                       dt.unsqueeze(1), hidden)
        action = action[:, 0]
        physical = torch.stack([action[:, 0]*.48, (action[:, 1]+1.)*(self.max_speed*.5)], -1)
        return physical, hidden
