"""Binary 3/6 command acceleration on the known qualifying track.

Frozen Model24 steering/targets; causal scan-template route belief from the
independent Dec1 mapping run. No current-run pose, future scan or map steering.
"""
import argparse
import hashlib
import json
from pathlib import Path
from typing import Tuple

import numpy as np
import torch
from torch import nn

ROOT = Path(__file__).resolve().parents[1]
FAMILY = ROOT/'src/f1tenth/results/imitation'
SOURCE = FAMILY/'24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real/driving_policy_exit_release.ts'
REFERENCE = FAMILY/'25_map_segment_hybrid_model24_1080_270_8mps_4frames/map_landmarks.npz'
DESTINATION = SOURCE.with_name('driving_policy_segment_acceleration.ts')
PARENT_SHA = '4e389ebf9ce19b8d012f124bb5641d3e07c1a1cf7b15b885ec35486c69ddbde4'
# Arclength in the PAST mapping reference. S bend and J turn are excluded.
SECTIONS = [('lower_left', 14.5, 20.5), ('lower_right', 25., 29.5),
            ('upper', 41.5, 55.5)]
N = 244
STATE = dict(segment_mode=303, segment_confirmation_s=304, acceleration_limit=305,
             section_id=306, section_probability=307, descriptor_error=308,
             route_phase_m=309, route_spread_m=310)


class SegmentAcceleration(nn.Module):
    def __init__(self, original, templates, labels, length: float,
                 temperature: float = .2, diffusion: float = .01, recovery: float = 1e-12):
        super().__init__()
        self.original = original
        self.register_buffer('templates', torch.tensor(templates, dtype=torch.float32))
        self.register_buffer('labels', torch.tensor(labels, dtype=torch.float32))
        index = torch.linspace(0., 1079., 136)
        self.register_buffer('left', index.floor().long())
        self.register_buffer('right', index.ceil().long())
        self.register_buffer('fraction', index-index.floor())
        self.register_buffer('bins', torch.arange(244, dtype=torch.float32))
        self.length = length
        self.ds = length / 244.
        self.temperature = temperature
        self.diffusion = diffusion
        self.recovery = recovery

    @torch.jit.export
    def classify(self, scan: torch.Tensor, memory: torch.Tensor,
                 travel: torch.Tensor, seconds: torch.Tensor):
        clipped = scan.clamp(.05, 12.)
        descriptor = torch.log1p(clipped[:, self.left]*(1.-self.fraction)+clipped[:, self.right]*self.fraction)
        costs = abs(descriptor[:, None, None, :]-self.templates[None]).mean(-1).amin(-1)
        prior = memory[:, :244]
        initialized = prior.sum(-1, keepdim=True) > .5
        prior = torch.where(initialized, prior, torch.ones_like(prior)/244.)
        source = (self.bins[None]-travel[:, None]/self.ds) % 244.
        lo = source.floor().long(); hi = (lo+1) % 244
        part = source-source.floor()
        predicted = prior.gather(1, lo)*(1.-part)+prior.gather(1, hi)*part
        # One-bin process diffusion accommodates response/model/map errors.
        predicted = ((1.-2.*self.diffusion)*predicted+
                     self.diffusion*(torch.roll(predicted, 1, 1)+torch.roll(predicted, -1, 1)))
        predicted = (1.-self.recovery)*predicted+self.recovery/244.
        likelihood = torch.exp(-(costs-costs.amin(-1, keepdim=True))/self.temperature)
        belief = (predicted*likelihood).clamp_min(1e-30)
        belief = belief/belief.sum(-1, keepdim=True)
        masses = torch.stack([(belief*(self.labels==1.)).sum(-1),
                              (belief*(self.labels==2.)).sum(-1),
                              (belief*(self.labels==3.)).sum(-1)], -1)
        probability, section = masses.max(-1)
        best = belief.argmax(-1)
        offsets = (self.bins[None]-best[:, None]+122.) % 244.-122.
        mean = (belief*offsets).sum(-1)
        spread = torch.sqrt((belief*(offsets-mean[:, None]).square()).sum(-1))*self.ds
        phase = ((best.to(mean.dtype)+mean) % 244.)*self.ds
        error = costs.gather(1, best[:, None]).reshape(-1)
        # Unknown/ambiguous patterns and an immediate front obstruction revoke
        # permission. There is no fixed hold timer through an unrecognized bend.
        valid = (error < .25)&(spread < 1.5)&(scan[:, 527:553].amin(-1) > 1.)
        enter = valid&(probability > .85)
        ready = torch.where(enter, memory[:, 245]+seconds, torch.zeros_like(seconds))
        same_section = memory[:, 247] == section.to(seconds.dtype)+1.
        active = valid&torch.where((memory[:, 244] > .5)&same_section,
                                   probability > .60, enter&(ready >= .10))
        amax = torch.where(active, torch.full_like(seconds, 6.), torch.full_like(seconds, 3.))
        diagnostics = torch.stack([active.to(seconds.dtype), ready.clamp_max(1.), amax,
                                  torch.where(active, section.to(seconds.dtype)+1., torch.zeros_like(seconds)),
                                  probability, error, phase, spread], -1)
        return torch.cat([belief, diagnostics], -1)

    def forward(self, scans: torch.Tensor, hidden: torch.Tensor,
                previous: torch.Tensor, dt: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        action, state = self.original(scans, hidden[:, :, :59], previous, dt)
        scan = scans.reshape(-1, 4, 1080)[:, -1].clamp(0., 30.)
        seconds = dt.reshape(-1).clamp(.001, .1)
        memory = self.classify(scan, hidden[0, :, 59:], state[0, :, 49]*seconds, seconds)
        # Reconstruct the original PRE-rate target, so the actual final bound
        # is exactly 3 or 6, never the old continuous 3+3*speed_gate schedule.
        raw, _ = self.original.base.targets(scans)
        target = (raw[:, 1]*.97).clamp(0., 8.)
        safe = (6.*(scan[:, 527:553].amin(-1)-.9).clamp_min(0.)).sqrt().clamp(0., 8.)
        target = target+torch.relu(safe-target)*state[0, :, 54]
        old_speed = (previous[:, 1]+1.)*4.
        amax = memory[:, 246]
        speed = torch.maximum(old_speed-6.*seconds, torch.minimum(old_speed+amax*seconds, target))
        return torch.stack([action[:, 0], speed], -1), torch.cat([state, memory.unsqueeze(0)], -1)


def export(output=DESTINATION, sections=None):
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != PARENT_SHA:
        raise ValueError('Frozen Model24 hash mismatch')
    data = dict(np.load(REFERENCE))
    templates = np.empty((N, 10, 136), np.float32)
    labels = np.zeros(N, np.float32)
    length = float(data['length'])
    sections = SECTIONS if sections is None else sections
    for i in range(N):
        examples = data['descriptors'][data['bins']//2 == i].astype(np.float32)
        if not len(examples):
            raise ValueError('Missing route-bin reference')
        templates[i] = examples[np.arange(10) % len(examples)]
        phase = (i+.5)*length/N
        for identity, (_, start, end) in enumerate(sections, 1):
            if start <= phase < end:
                labels[i] = identity
    extra = {'metadata.json': ''}
    original = torch.jit.load(str(SOURCE), map_location='cpu', _extra_files=extra).eval()
    metadata = json.loads(extra['metadata.json'])
    metadata.update(hidden_size=311, experiment='qualifying_track_binary_segment_acceleration',
                    parent_policy_sha256=PARENT_SHA, physical_vehicle_validated=False,
                    neural_weights_unchanged=True, track_specific=True, runtime_map=True,
                    reference_sha256=hashlib.sha256(REFERENCE.read_bytes()).hexdigest(),
                    reference_source='Dec1 past qualifying mapping run; no Dec8 trial templates',
                    acceleration=dict(normal_mps2=3., straight_mps2=6., deceleration_mps2=6.,
                                      sections=[dict(name=n, start_m=a, end_m=b) for n,a,b in sections],
                                      temperature=.2, diffusion=.01, recovery_probability=1e-12,
                                      confirmation_s=.1, classification='causal scan-template route belief'),
                    acceleration_telemetry_indices=STATE,
                    controller_state_indices=dict(metadata['controller_state_indices'], **STATE))
    output = Path(output); output.parent.mkdir(parents=True, exist_ok=True)
    module = torch.jit.script(SegmentAcceleration(original, templates, labels, length).eval())
    torch.jit.save(module, str(output), _extra_files={'metadata.json': json.dumps(metadata)})
    manifest = dict(policy=str(output),
                    sha256=hashlib.sha256(output.read_bytes()).hexdigest(), metadata=metadata)
    output.with_suffix('.json').write_text(json.dumps(manifest, indent=2)+'\n')
    return manifest


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, default=DESTINATION)
    args = p.parse_args()
    print(json.dumps(export(args.output), indent=2))
