#!/usr/bin/env python3
"""Author separate small-steering experiments around frozen Model24-decel6."""
import argparse
import hashlib
import json
from pathlib import Path
from typing import Tuple

import torch
from torch import nn

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / ('src/f1tenth/results/imitation/'
    '24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real')
SOURCE_SHA = '197a5bb0f080ea4675d0137d3b8d4e7a936cfaf56be92df29a6ebaf69f146b56'


class Model24StraightExperiment(nn.Module):
    def __init__(self, original, attenuation: float, time_constant: float):
        super().__init__()
        self.original = original
        self.attenuation = attenuation
        self.time_constant = time_constant

    def forward(self, scans: torch.Tensor, hidden: torch.Tensor,
                previous: torch.Tensor, dt: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        action, new_hidden = self.original(scans, hidden, previous, dt)
        # The frozen wrapper returns its raw CNN targets in its controller state.
        # No second CNN inference, additional sensor or privileged pose is used.
        raw_steer = new_hidden[0, :, 0]
        desired = (raw_steer+(.12*raw_steer).clamp(-.15, .15)).clamp(-.48, .48)
        old = previous[:, 0]*.48
        speed = (previous[:, 1]+1.)*4.
        seconds = dt.reshape(-1).clamp(.001, .1)
        scan = scans.reshape(-1, 4, 1080)[:, -1].clamp(0., 30.)
        # This is a straight-like heuristic, not a proof of free space.
        front = scan[:, 500:580].amin(-1)
        side = torch.minimum(scan[:, 160:300].amin(-1), scan[:, 780:920].amin(-1))
        angle_gate = ((.22-torch.maximum(abs(desired), abs(old)))/.10).clamp(0., 1.)
        gate = angle_gate*((front-2.)/1.5).clamp(0., 1.)
        gate = gate*((side-.25)/.25).clamp(0., 1.)*((speed-1.5)/1.).clamp(0., 1.)
        damped = desired*(1.-self.attenuation*gate)
        alpha = seconds/(seconds+self.time_constant*gate)
        filtered = old+alpha*(damped-old)
        limited = torch.maximum(old-3.5*seconds, torch.minimum(old+3.5*seconds, filtered))
        # Keep exact original arithmetic when the gate is off, including corners.
        steering = torch.where(gate > 0., limited, action[:, 0])
        return torch.stack([steering, action[:, 1]], 1), new_hidden


def export(attenuation, time_constant, output):
    source = DIRECTORY / 'driving_policy_decel6.ts'
    assert hashlib.sha256(source.read_bytes()).hexdigest() == SOURCE_SHA
    extra = {'metadata.json': ''}
    original = torch.jit.load(str(source), map_location='cpu', _extra_files=extra).eval()
    assert torch.allclose(original.coefficients.detach(), torch.tensor([.12, 0., 0., -.03, 0., 0., 0., 0., 0., 0.]))
    metadata = json.loads(extra['metadata.json'])
    metadata.update(experiment='model24_decel6_straight', parent_policy_sha256=SOURCE_SHA,
        experiment_change='Gate small-steering attenuation/smoothing in open-front straight-like observations',
        straight_steering=dict(attenuation=attenuation, time_constant_s=time_constant,
            input='existing LiDAR, previous selected command and dt only',
            front_gate_m=[2., 3.5], angle_gate_rad=[.12, .22], side_gate_m=[.25, .5],
            previous_command_speed_gate_mps=[1.5, 2.5],
            corner_behavior='Gate zero when requested or previous steering >=0.22rad; original output then preserved'),
        physical_vehicle_validated=False, retrained=False)
    candidate = torch.jit.script(Model24StraightExperiment(original, attenuation, time_constant).eval())
    output.parent.mkdir(parents=True, exist_ok=True)
    torch.jit.save(candidate, str(output), _extra_files={'metadata.json': json.dumps(metadata)})
    return metadata


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attenuation', type=float, default=.2)
    parser.add_argument('--time-constant', type=float, default=0.)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not 0 <= args.attenuation <= .5 or not 0 <= args.time_constant <= .1:
        parser.error('attenuation must be [0,.5], time constant [0,.1]')
    export(args.attenuation, args.time_constant, args.output)
    print(args.output)
