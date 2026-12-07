#!/usr/bin/env python3
"""Export a frozen Model24 experiment changing only its embedded deceleration."""
import hashlib
import json
from pathlib import Path
from typing import Tuple

import torch
from torch import nn

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / ('src/f1tenth/results/imitation/'
    '24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real')
SOURCE_SHA = 'c4bca85e80249821a9f484ec0df7693b17c1887d576d3b2f9c947ed9faaa1063'


class Model24DecelerationExperiment(nn.Module):
    """Original FastClearancePolicy equations with one configurable rate."""
    def __init__(self, original, deceleration: float):
        super().__init__()
        self.base = original.base
        self.coefficients = nn.Parameter(original.coefficients.detach().clone(), requires_grad=False)
        self.deceleration = deceleration

    def forward(self, scans: torch.Tensor, hidden: torch.Tensor,
                previous: torch.Tensor, dt: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        target, aux = self.base.targets(scans)
        s = target[:, 0]; v = target[:, 1]; old = hidden[0]; w = self.coefficients
        d = scans.reshape(-1, 4, 1080)[:, -1].clamp(0., 30.)
        left = d[:, 850:950].amin(-1); right = d[:, 130:230].amin(-1)
        balance = (left-right)/(left+right+.05)
        lf = d[:, 640:800].amin(-1); rf = d[:, 280:440].amin(-1)
        preview = (lf-rf)/(lf+rf+.05)
        approach = (1.-d[:, 420:660].amin(-1)/4.).clamp(0., 1.)
        points = aux[:, :14].reshape(-1, 7, 2)*5.
        tangent = points[:, 1]-points[:, 0]
        heading = torch.atan2(tangent[:, 1], tangent[:, 0])
        intercept = (points[:, 0, 1]-torch.tan(heading.clamp(-1., 1.))*points[:, 0, 0]).clamp(-.6, .6)
        ds = w[0]*s+w[1]+w[2]*(s-old[:, 0])+w[6]*balance+w[7]*preview+w[8]*intercept+w[9]*heading
        desired_s = (s+ds.clamp(-.15, .15)).clamp(-.48, .48)
        desired_v = (v*(1.+w[3]+w[4]*(abs(s)/.48).clamp(0., 1.)+w[5]*approach)).clamp(0., 8.)
        seconds = dt.reshape(-1).clamp(.001, .1)
        old_s = previous[:, 0]*.48; old_v = (previous[:, 1]+1.)*4.
        steering = torch.maximum(old_s-3.5*seconds, torch.minimum(old_s+3.5*seconds, desired_s))
        speed = torch.maximum(old_v-self.deceleration*seconds, torch.minimum(old_v+3.*seconds, desired_v))
        return torch.stack([steering, speed], 1), torch.stack([s, v], 1).unsqueeze(0)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    torch.set_num_threads(1)
    source = DIRECTORY / 'driving_policy.ts'
    assert sha(source) == SOURCE_SHA, 'Original Model24 changed'
    extra = {'metadata.json': ''}
    original = torch.jit.load(str(source), map_location='cpu', _extra_files=extra).eval()
    metadata = json.loads(extra['metadata.json'])
    assert metadata['internal_command_rates']['deceleration_mps2'] == 4.0
    variant = torch.jit.script(Model24DecelerationExperiment(original, 6.0).eval())
    metadata['internal_command_rates']['deceleration_mps2'] = 6.0
    metadata.update(experiment='model24_decel6', original_policy_sha256=SOURCE_SHA,
                    experiment_change='Only embedded deceleration bound: 4 -> 6 m/s^2',
                    physical_vehicle_validated=False)
    target = DIRECTORY / 'driving_policy_decel6.ts'
    torch.jit.save(variant, str(target), _extra_files={'metadata.json': json.dumps(metadata)})
    # Verify the saved artifact, not just its Python authoring object.
    checks = []
    devices = ['cpu'] + (['cuda:0'] if torch.cuda.is_available() else [])
    for device in devices:
        baseline = torch.jit.load(str(source), map_location=device).eval()
        candidate = torch.jit.load(str(target), map_location=device).eval()
        reference4 = torch.jit.script(Model24DecelerationExperiment(baseline, 4.0).eval()).to(device)
        assert baseline.state_dict().keys() == candidate.state_dict().keys()
        for key, value in baseline.state_dict().items():
            assert torch.equal(value, candidate.state_dict()[key]), key
        torch.manual_seed(241207)
        max_reference_error = 0.; changed = 0; samples = 0
        with torch.inference_mode():
            for _ in range(12):
                batch = 32
                scans = torch.rand(batch, 4320, device=device)*30.
                hidden = torch.rand(1, batch, 2, device=device)
                previous = torch.rand(batch, 2, device=device)*2.-1.
                dt = torch.linspace(.0001, .15, batch, device=device).unsqueeze(1)
                a4, h4 = baseline(scans, hidden, previous, dt)
                a6, h6 = candidate(scans, hidden, previous, dt)
                ref4, _ = reference4(scans, hidden, previous, dt)
                max_reference_error = max(max_reference_error, float((a4-ref4).abs().max()))
                assert torch.allclose(a4, ref4, atol=1e-6, rtol=0)
                assert torch.equal(a4[:, 0], a6[:, 0]) and torch.equal(h4, h6)
                raw, _ = baseline.base.targets(scans)
                desired = (raw[:, 1]*(1.+baseline.coefficients[3])).clamp(0., 8.)
                seconds = dt.reshape(-1).clamp(.001, .1)
                old_v = (previous[:, 1]+1.)*4.
                expected = torch.maximum(old_v-6.*seconds, torch.minimum(old_v+3.*seconds, desired))
                assert torch.allclose(a6[:, 1], expected, atol=1e-6, rtol=0)
                assert torch.all(a6[:, 1] <= a4[:, 1]+1e-6)
                assert torch.isfinite(a6).all() and torch.all(a6[:, 1] >= 0.)
                changed += int(((a4[:, 1]-a6[:, 1]) > 1e-5).sum())
                samples += batch
        assert changed > 0, 'Deceleration branch was not exercised'
        checks.append(dict(device=device, samples=samples, changed_speed_cases=changed,
                           original_formula_reproduction_max_error=max_reference_error,
                           all_weights_identical=True, steering_and_hidden_exactly_equal=True,
                           speed_matches_deceleration6_formula=True))
    assert sha(source) == SOURCE_SHA
    manifest = dict(experiment='model24_decel6', model_number=24,
        policy_file=str(target.relative_to(ROOT)), policy_sha256=sha(target),
        original_policy_sha256=SOURCE_SHA, change={'deceleration_mps2': [4.0, 6.0]},
        internal_command_rates=metadata['internal_command_rates'],
        neural_weights_changed=False, retrained=False, original_artifact_unchanged=True,
        software_checks=checks, physical_vehicle_validated=False,
        collision_avoidance_validated=False,
        note='Allows faster target-speed reduction; does not establish achievable physical braking.')
    (DIRECTORY / 'deployment_decel6.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
