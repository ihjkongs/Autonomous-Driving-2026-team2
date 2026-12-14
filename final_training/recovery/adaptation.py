"""Simulation candidates combining a frozen forward policy and a learned recovery policy."""
import json

import torch
from torch import nn

from common import atomic_json, sha
from recovery.policy import ForwardPacePolicy
from recovery.reverse_steering import ReverseSteeringPolicy


class RecoveryAdaptation(nn.Module):
    def __init__(self, anchor, correction, mode: str, reverse_floor: float, clearance_stop: float):
        super().__init__()
        self.anchor = anchor
        self.correction = correction
        self.corridor = anchor.corridor
        self.mode = mode
        self.reverse_floor = reverse_floor
        self.clearance_stop = clearance_stop
        angles = torch.linspace(-2.35, 2.35, 1080)
        self.register_buffer('cosine', angles.cos())
        self.register_buffer('sine', angles.sin())
        self.reverse_frames = 0
        self.requested_stop = False
        self.in_recovery = False

    @torch.jit.export
    def reset(self):
        self.anchor.reset()
        self.correction.reset()
        self.reverse_frames = 0
        self.requested_stop = False
        self.in_recovery = False

    @torch.jit.export
    def observe_command(self, selected: torch.Tensor):
        self.anchor.observe_command(selected)
        self.correction.observe_command(selected)
        if bool(selected.flatten()[1] < -.10):
            self.reverse_frames += 1

    def forward(self, scan: torch.Tensor) -> torch.Tensor:
        action = self.anchor(scan)
        learned = self.correction(scan)
        requested = action[:, 1]
        if bool(requested[0] < 0.):
            self.in_recovery = True
            _, valid = self.corridor(scan)
            steer = torch.where(valid, action[:, 0], learned[:, 0])
            if self.mode != 'steering':
                ranges = scan.flatten()
                x = .155+ranges*self.cosine
                y = (ranges*self.sine).abs()
                adjacent = (x > -.65) & (x < .13) & (y > .02) & (y < .90)
                visible_gap = torch.where(adjacent, y-.145, torch.ones_like(y)).min()
                scale = ((visible_gap-self.clearance_stop)/.18).clamp(0., 1.)
                scale = torch.where(valid[0], scale, torch.minimum(scale, torch.full_like(scale, .78)))
                allowed = self.reverse_floor+(.55-self.reverse_floor)*scale
                requested = torch.maximum(requested, -allowed.reshape_as(requested))
            if self.mode == 'transition' and self.reverse_frames >= 50:
                if bool(learned[0, 1] == 0.) or self.requested_stop and bool(learned[0, 1] < 0.):
                    requested = torch.zeros_like(requested)
                    self.requested_stop = True
                elif self.requested_stop and bool(learned[0, 1] > 0.):
                    steer = learned[:, 0]
                    requested = learned[:, 1].clamp(max=1.2)
            return torch.stack((steer, requested), dim=1)
        if self.in_recovery and bool(requested[0] > 0.):
            self.in_recovery = False
            self.requested_stop = False
            self.reverse_frames = 0
        return action


def export_adaptation(source, correction, output, scale, mode, reverse_floor, clearance_stop):
    if not .0 < scale <= 1. or mode not in ('steering', 'clearance', 'transition'):
        raise ValueError('Invalid forward scale or recovery adaptation mode')
    if not .0 <= reverse_floor <= .55 or not 0. <= clearance_stop <= .15:
        raise ValueError('Invalid visible side clearance slowdown settings')
    output.mkdir(parents=True, exist_ok=True)
    path = output/'policy.ts'
    if path.exists() or (output/'result.json').exists():
        raise ValueError('Use a new recovery adaptation output')
    extra = {'metadata.json': ''}
    original = torch.jit.load(str(source), map_location='cpu', _extra_files=extra).eval()
    metadata = json.loads(extra['metadata.json'])
    if not hasattr(original, 'corridor') or not hasattr(original.policy, 'scale'):
        raise ValueError('Expected the frozen reverse-steering and forward-pace artifact')
    anchor = ReverseSteeringPolicy(ForwardPacePolicy(original.policy.policy, scale),
                                   original.weights, original.corridor)
    correction_extra = {'metadata.json': ''}
    network = torch.jit.load(str(correction), map_location='cpu', _extra_files=correction_extra).eval()
    correction_metadata = json.loads(correction_extra['metadata.json'])
    variant = RecoveryAdaptation(anchor, network, mode, reverse_floor, clearance_stop).eval()
    anchor_updates = metadata.pop('updates_completed', None)
    metadata.update(forward_speed_scale=scale, max_speed=scale*8., source_policy=str(source),
                    source_policy_sha256=sha(source), adaptation_policy=str(correction),
                    adaptation_policy_sha256=sha(correction),
                    anchor_updates_completed=anchor_updates,
                    adaptation_updates_completed=correction_metadata['updates_completed'],
                    adaptation_train_datasets=correction_metadata['source_datasets'],
                    adaptation_mode=mode, reverse_crawl_mps=reverse_floor,
                    visible_side_clearance_stop_m=clearance_stop,
                    adaptation_contract='current LiDAR, selected prior command, and recurrent policy state')
    torch.jit.save(torch.jit.script(variant), str(path),
                   _extra_files={'metadata.json': json.dumps(metadata)})
    result = dict(metadata, policy=str(path), policy_sha256=sha(path), closed_loop_validated=False)
    atomic_json(output/'result.json', result)
    return result
