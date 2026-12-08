"""Experimental, finite-horizon LiDAR clearance correction around frozen Model26.

No map pose, future scan, or simulator state enters the controller. This sampled
prediction is NOT a certified safety filter: unobserved surfaces and response
model errors remain. The original reference artifact is never overwritten.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Tuple

import torch
from torch import nn

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / ('src/f1tenth/results/imitation/'
    '26_qualifying_reference_8mps_1080_270_4frames_realtest_20261208/sim2real/driving_policy.ts')
REFERENCE_SHA = '32338edbd3aed99fd8fcad27b133ad6cba30a110e94000c0d3e369fa7a99c074'


class PredictiveClearance(nn.Module):
    def __init__(self, original, margin: float = .16, horizon: float = .45,
                 strength: float = 1., steering_cost: float = .03,
                 speed_reduction: float = 0., extra_delay: float = .0):
        super().__init__()
        self.original = original
        self.margin = margin
        self.horizon = horizon
        self.strength = strength
        self.steering_cost = steering_cost
        self.speed_reduction = speed_reduction
        self.extra_delay = extra_delay
        self.register_buffer('angles', torch.linspace(-2.35, 2.35, 1080))
        self.register_buffer('offsets', torch.tensor([0., -.04, .04, -.08, .08, -.16, .16]))

    @torch.jit.export
    def candidates(self, command: torch.Tensor, previous: torch.Tensor, dt: torch.Tensor):
        old = previous[:, 0] * .48
        step = dt.reshape(-1).clamp(.001, .1)
        steering = command[:, 0, None] + self.offsets[None]
        steering = torch.maximum(old[:, None] - 3.5 * step[:, None],
            torch.minimum(old[:, None] + 3.5 * step[:, None], steering)).clamp(-.48, .48)
        return steering

    @torch.jit.export
    def prediction(self, scan: torch.Tensor, state: torch.Tensor,
                   steering: torch.Tensor, speed: torch.Tensor):
        """Predict 9 poses with delay, steering slew, speed lag and fitted slip.

        One nearest finite return per six-ray cell is retained at its ORIGINAL
        beam angle. Invalid/missing cells never become obstacle points. Free
        space behind visible points is not claimed to be observed.
        """
        ranges, ray = torch.where((scan > .05) & (scan < 29.9), scan,
            torch.full_like(scan, 1000.)).reshape(-1, 180, 6).min(2)
        angle = self.angles.reshape(180, 6).expand(scan.shape[0], -1, -1).gather(2, ray[:, :, None]).squeeze(2)
        px = ranges * angle.cos() + .13
        py = ranges * angle.sin()
        valid = ranges < 29.9
        count = steering.shape[1]
        effective = state[:, 48, None].expand(-1, count)
        velocity = state[:, 49, None].expand(-1, count)
        x = torch.zeros_like(steering); y = x; yaw = x
        minimum = torch.full_like(steering, 30.)
        penalty = torch.zeros_like(steering)
        step = self.horizon / 9.
        for i in range(9):
            now = float(i + 1) * step
            delay = .08655 + self.extra_delay
            weights = torch.softmax(-abs(state[:, 32:48] - max(0., delay - now)) * 120., 1)
            past = (weights * state[:, :16]).sum(1)
            goal = torch.where(torch.full_like(steering, now) < delay, past[:, None], steering)
            delta_goal = .90354 * goal - .02070
            next_delta = effective + ((delta_goal - effective) / .06128).clamp(-5.77, 5.77) * step
            next_velocity = (velocity + ((.97623 * speed - .09591 - velocity) / .26199).clamp(-5., 3.4468) * step).clamp(0., 8.)
            middle_delta = (effective + next_delta) * .5
            middle_v = (velocity + next_velocity) * .5
            omega = middle_v * torch.tan(middle_delta) / .35
            direction = yaw + omega * step * .5 + .2508 * middle_delta
            x = x + middle_v * direction.cos() * step
            y = y + middle_v * direction.sin() * step
            yaw = yaw + omega * step
            effective = next_delta; velocity = next_velocity
            ox = px[:, None, :] - x[:, :, None]
            oy = py[:, None, :] - y[:, :, None]
            bx = ox * yaw.cos()[:, :, None] + oy * yaw.sin()[:, :, None]
            by = -ox * yaw.sin()[:, :, None] + oy * yaw.cos()[:, :, None]
            dx = abs(bx) - .285; dy = abs(by) - .145
            distance = (dx.clamp_min(0.).square() + dy.clamp_min(0.).square()).sqrt()
            distance = distance + torch.minimum(torch.maximum(dx, dy), torch.zeros_like(dx))
            distance = torch.where(valid[:, None, :], distance, torch.full_like(distance, 30.))
            gap = distance.amin(2)
            minimum = torch.minimum(minimum, gap)
            # Sum over future samples: an already-close current wall must not
            # hide a later improvement when all candidate minima are similar.
            penalty = penalty + ((self.margin - gap).clamp_min(0.) / self.margin).square()
        return minimum, penalty / 9., valid.sum(1)

    @torch.jit.export
    def correct(self, scan: torch.Tensor, state: torch.Tensor,
                command: torch.Tensor, previous: torch.Tensor, dt: torch.Tensor):
        steering = self.candidates(command, previous, dt)
        speed = command[:, 1, None].expand_as(steering)
        gap, risk, count = self.prediction(scan, state, steering, speed)
        cost = risk + self.steering_cost * ((steering - command[:, 0, None]) / .08).square()
        selected = cost.argmin(1)
        chosen = steering.gather(1, selected[:, None]).squeeze(1)
        best_risk = risk.gather(1, selected[:, None]).squeeze(1)
        best_gap = gap.gather(1, selected[:, None]).squeeze(1)
        useful = (risk[:, 0] > .001) & (best_risk < risk[:, 0] - .0001) & (count >= 30)
        steer = torch.where(useful, command[:, 0] + self.strength * (chosen - command[:, 0]), command[:, 0])
        # Optional ablation only. Even a braking request obeys the original
        # 6m/s2 command bound; actual speed response remains lagged above.
        urgency = ((self.margin - best_gap) / self.margin).clamp(0., 1.)
        old_v = (previous[:, 1] + 1.) * 4.
        step = dt.reshape(-1).clamp(.001, .1)
        lower = old_v - 6. * step
        reduced = torch.maximum(lower, command[:, 1] - self.speed_reduction * urgency * step)
        v = torch.where((risk[:, 0] > .001) & (count >= 30), reduced, command[:, 1])
        diagnostics = torch.stack([gap[:, 0], best_gap, risk[:, 0], best_risk,
            steer - command[:, 0], urgency], 1)
        return torch.stack([steer, v], 1), diagnostics

    def forward(self, scans: torch.Tensor, hidden: torch.Tensor,
                previous: torch.Tensor, dt: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        command, state = self.original(scans, hidden[:, :, :59], previous, dt)
        correction, diagnostic = self.correct(scans.reshape(-1, 4, 1080)[:, -1], state[0], command, previous, dt)
        return correction, torch.cat([state, diagnostic[None]], 2)


def export(output, margin=.16, horizon=.45, strength=1., steering_cost=.03,
           speed_reduction=0., extra_delay=0.):
    validate_options(margin,horizon,strength,steering_cost,speed_reduction,extra_delay)
    assert hashlib.sha256(REFERENCE.read_bytes()).hexdigest() == REFERENCE_SHA
    extra = {'metadata.json': ''}
    original = torch.jit.load(str(REFERENCE), map_location='cpu', _extra_files=extra).eval()
    info = json.loads(extra['metadata.json'])
    info.pop('model_number', None)
    info.update(hidden_size=65, experiment='model26_predictive_clearance_candidate',
        parent_policy_sha256=REFERENCE_SHA, physical_vehicle_validated=False,
        simulation_candidate_only=True, retrained=False, neural_weights_unchanged=True,
        prediction=dict(margin_m=margin, horizon_s=horizon, strength=strength,
            steering_cost=steering_cost, speed_reduction=speed_reduction, extra_delay_s=extra_delay),
        prediction_not_a_safety_certificate=True)
    model = torch.jit.script(PredictiveClearance(original, margin, horizon, strength,
        steering_cost, speed_reduction, extra_delay).eval())
    output.parent.mkdir(parents=True, exist_ok=True)
    torch.jit.save(model, str(output), _extra_files={'metadata.json': json.dumps(info)})
    return info


def validate_options(margin,horizon,strength,steering_cost,speed_reduction,extra_delay):
    if not all(math.isfinite(v) for v in [margin,horizon,strength,steering_cost,speed_reduction,extra_delay]):
        raise ValueError('All prediction options must be finite')
    if not (.05<=margin<=.4 and .15<=horizon<=.6 and 0<=strength<=1 and
            0<=steering_cost<=1 and 0<=speed_reduction<=6 and 0<=extra_delay<=.15):
        raise ValueError('Prediction options outside the supported experiment range')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--margin', type=float, default=.16)
    p.add_argument('--horizon', type=float, default=.45)
    p.add_argument('--strength', type=float, default=1.)
    p.add_argument('--steering-cost', type=float, default=.03)
    p.add_argument('--speed-reduction', type=float, default=0.)
    p.add_argument('--extra-delay', type=float, default=0.)
    a = p.parse_args()
    torch.set_num_threads(1)
    export(a.output, a.margin, a.horizon, a.strength, a.steering_cost, a.speed_reduction, a.extra_delay)
    print(a.output)
