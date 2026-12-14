"""Train a reverse-only steering head from visible corridor walls."""
import json
import math

import torch
from torch import nn

from common import atomic_json, sha
from recovery.location import require_gpu_training
from recovery.policy import Sequences


class CorridorFeatures(nn.Module):
    def __init__(self):
        super().__init__()
        angles = torch.linspace(-2.35, 2.35, 1080)
        directions = torch.tensor([70., 110., -70., -110.])*math.pi/180.
        centers = (angles[:, None]-directions).abs().argmin(dim=0)
        rays = (centers[:, None]+torch.arange(-6, 7)).flatten()
        self.register_buffer('rays', rays)
        self.register_buffer('cosines', angles[rays].cos().reshape(4, 13))
        self.register_buffer('sines', angles[rays].sin().reshape(4, 13))

    def forward(self, scans: torch.Tensor):
        ranges = scans.reshape(-1, 1080).index_select(1, self.rays).reshape(-1, 4, 13)
        x = (ranges*self.cosines+.155).median(dim=-1).values
        y = (ranges*self.sines).median(dim=-1).values
        left_span = x[:, 0]-x[:, 1]
        right_span = x[:, 2]-x[:, 3]
        left_slope = (y[:, 0]-y[:, 1])/left_span.clamp_min(.05)
        right_slope = (y[:, 2]-y[:, 3])/right_span.clamp_min(.05)
        left = y[:, 0]-x[:, 0]*left_slope
        right = y[:, 2]-x[:, 2]*right_slope
        width = left-right
        valid = ((left_span > .10) & (right_span > .10) & (left > .08) & (right < -.08)
                 & (width > .72) & (width < 1.5) & (left_slope.abs() < .65)
                 & (right_slope.abs() < .65) & ((left_slope-right_slope).abs() < .22))
        features = torch.stack(((left+right)*.5, (left_slope+right_slope)*.5, torch.ones_like(left)), dim=1)
        return features, valid


class RobustCorridorFeatures(nn.Module):
    """Fit each near side wall over an angular sector, then reject outliers."""
    def __init__(self):
        super().__init__()
        angles = torch.linspace(-2.35, 2.35, 1080)
        left = torch.nonzero((angles > .96) & (angles < 2.25)).flatten()[::3]
        rays = torch.stack((left, 1079-left))
        self.register_buffer('rays', rays.flatten())
        self.register_buffer('cosines', angles[rays].cos())
        self.register_buffer('sines', angles[rays].sin())

    def line(self, x: torch.Tensor, y: torch.Tensor, mask: torch.Tensor):
        count = mask.sum(dim=-1).clamp_min(1.)
        mean_x = (x*mask).sum(dim=-1)/count
        mean_y = (y*mask).sum(dim=-1)/count
        dx = x-mean_x.unsqueeze(-1)
        spread = (dx.square()*mask).sum(dim=-1)/count
        slope = (dx*(y-mean_y.unsqueeze(-1))*mask).sum(dim=-1)/count/spread.clamp_min(.001)
        return mean_y-slope*mean_x, slope, spread

    def forward(self, scans: torch.Tensor):
        ranges = scans.reshape(-1, 1080).index_select(1, self.rays).reshape(-1, 2, self.cosines.shape[1])
        x = ranges*self.cosines+.155
        y = ranges*self.sines
        nearby = (x > -.29) & (x < .56) & (y.abs() > .07) & (y.abs() < 1.20)
        intercept, slope, _ = self.line(x, y, nearby)
        residual = y-(intercept.unsqueeze(-1)+slope.unsqueeze(-1)*x)
        inliers = nearby & (residual.abs() < .065)
        intercept, slope, spread = self.line(x, y, inliers)
        width = intercept[:, 0]-intercept[:, 1]
        valid = ((inliers.sum(dim=-1) >= 12).all(dim=1) & (spread > .008).all(dim=1)
                 & (intercept[:, 0] > .08) & (intercept[:, 1] < -.08)
                 & (width > .72) & (width < 1.5) & (slope.abs() < .65).all(dim=1)
                 & ((slope[:, 0]-slope[:, 1]).abs() < .25))
        center = intercept.mean(dim=1)
        return torch.stack((center, slope.mean(dim=1), torch.ones_like(center)), dim=1), valid


class ReverseSteeringPolicy(nn.Module):
    def __init__(self, policy, weights, corridor=None):
        super().__init__()
        self.policy = policy
        self.corridor = CorridorFeatures() if corridor is None else corridor
        self.register_buffer('weights', weights)

    @torch.jit.export
    def reset(self):
        self.policy.reset()

    @torch.jit.export
    def observe_command(self, selected: torch.Tensor):
        self.policy.observe_command(selected)

    def forward(self, scan: torch.Tensor) -> torch.Tensor:
        action = self.policy(scan)
        if bool(action[0, 1] < 0.):
            features, valid = self.corridor(scan)
            steer = (features@self.weights).clamp(-.48, .48)
            return torch.stack((torch.where(valid, steer, action[:, 0]), action[:, 1]), dim=1)
        return action


def fit_reverse_steering(rows, source, output, device, robust_walls=False):
    require_gpu_training(device)
    output.mkdir(parents=True, exist_ok=True)
    path = output/'policy.ts'
    if path.exists() or (output/'result.json').exists():
        raise ValueError('Use a new candidate directory for a reverse steering fit')
    sequences = Sequences(rows)
    corridor = (RobustCorridorFeatures() if robust_walls else CorridorFeatures()).to(device)
    gram = torch.zeros((3, 3), device=device)
    cross = torch.zeros(3, device=device)
    frames = usable_frames = 0
    for episode in sequences.episodes:
        reversing = episode['actions'][:, 1] < -.08
        scans = torch.as_tensor(episode['scans'][reversing], dtype=torch.float32, device=device)
        steering = torch.as_tensor(episode['actions'][reversing, 0], device=device)
        features, valid = corridor(scans)
        x = features[valid]
        gram += x.T@x
        cross += x.T@steering[valid]
        frames += len(scans)
        usable_frames += len(x)
    if usable_frames < 100:
        raise ValueError('Too few train frames have two observable corridor walls')
    weights = torch.linalg.solve(gram/usable_frames+1.e-3*torch.eye(3, device=device), cross/usable_frames)
    extra = {'metadata.json': ''}
    original = torch.jit.load(str(source), map_location='cpu', _extra_files=extra).eval()
    metadata = json.loads(extra['metadata.json'])
    metadata.update(reverse_steering_fit='ridge regression on visible side-wall center and heading',
                    reverse_wall_fit='robust sectors' if robust_walls else 'paired medians',
                    reverse_steering_device=device, reverse_steering_source_datasets=sequences.paths,
                    reverse_steering_train_frames=frames, reverse_steering_used_frames=usable_frames,
                    reverse_steering_weights=weights.tolist(),
                    source_policy=str(source), source_policy_sha256=sha(source))
    artifact = torch.jit.script(ReverseSteeringPolicy(original, weights.cpu(), corridor.cpu()).eval())
    torch.jit.save(artifact, str(path), _extra_files={'metadata.json': json.dumps(metadata)})
    result = dict(metadata, policy=str(path), policy_sha256=sha(path), closed_loop_validated=False)
    atomic_json(output/'result.json', result)
    return result
