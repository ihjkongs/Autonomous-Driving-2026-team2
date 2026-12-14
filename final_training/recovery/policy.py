"""Recurrent BC policy with explicit forward/stop/reverse targets.

Inputs: current 1080-ray LiDAR, previous SELECTED command, recurrent state.
No map, global pose, branch identifier, teacher phase or simulator state enters
the student. Previous command is feedback, not the unclipped network proposal.
"""
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from common import atomic_json, sha
from recovery.control import REVERSE_CAP, mirror_steering
from recovery.location import require_gpu_training

torch.set_num_threads(1)


class RecoveryNetwork(nn.Module):
    def __init__(self):
        super().__init__()
        self.features = nn.Sequential(nn.Conv1d(1, 16, 7, stride=4, padding=3), nn.SiLU(),
            nn.Conv1d(16, 32, 5, stride=2, padding=2), nn.SiLU(),
            nn.AdaptiveAvgPool1d(34), nn.Flatten(), nn.Linear(1088, 96), nn.SiLU())
        self.memory = nn.GRU(98, 96, batch_first=True)
        self.steering = nn.Linear(96, 1)
        self.mode = nn.Linear(96, 3)
        self.speed = nn.Linear(96, 2)

    def forward(self, scans: torch.Tensor, commands: torch.Tensor, hidden: torch.Tensor):
        batch, length = scans.shape[0], scans.shape[1]
        x = torch.log1p(scans.clamp(0., 30.))/math.log(31.)
        z = self.features(x.reshape(-1, 1, 1080)).reshape(batch, length, 96)
        feedback = torch.stack([commands[..., 0]/.48, commands[..., 1]/8.], dim=-1)
        state, next_hidden = self.memory(torch.cat([z, feedback], dim=-1), hidden)
        return torch.tanh(self.steering(state)).squeeze(-1), self.mode(state), torch.sigmoid(self.speed(state)), next_hidden


class RecoveryPolicy(nn.Module):
    """Single-vehicle stateful artifact, reset on every new episode/manual move."""
    def __init__(self, network):
        super().__init__()
        self.network = network
        self.register_buffer('hidden', torch.zeros(1, 1, 96))
        self.register_buffer('previous_command', torch.zeros(1, 1, 2))

    @torch.jit.export
    def reset(self):
        self.hidden.zero_()
        self.previous_command.zero_()

    @torch.jit.export
    def observe_command(self, selected: torch.Tensor):
        if selected.numel() != 2:
            raise RuntimeError('Expected the selected steering and signed speed command')
        self.previous_command.copy_(selected.reshape(1, 1, 2))

    def forward(self, scan: torch.Tensor) -> torch.Tensor:
        if scan.numel() != 1080:
            raise RuntimeError('RecoveryPolicy expects one current 1080-ray LiDAR scan')
        steer, logits, speed, hidden = self.network(scan.reshape(1, 1, 1080), self.previous_command, self.hidden)
        self.hidden.copy_(hidden)
        mode = logits.argmax(dim=-1)
        target = torch.where(mode == 0, speed[..., 0]*8., torch.where(mode == 2,
                             -speed[..., 1]*.55, torch.zeros_like(steer)))
        return torch.stack([steer*.48, target], dim=-1).reshape(1, 2)


class ForwardPacePolicy(nn.Module):
    def __init__(self, policy, scale: float):
        super().__init__()
        self.policy = policy
        self.scale = scale

    @torch.jit.export
    def reset(self):
        self.policy.reset()

    @torch.jit.export
    def observe_command(self, selected: torch.Tensor):
        self.policy.observe_command(selected)

    def forward(self, scan: torch.Tensor) -> torch.Tensor:
        action = self.policy(scan)
        speed = action[:, 1:]
        return torch.cat((action[:, :1], torch.where(speed > 0., self.scale*speed, speed)), dim=1)


def export_forward_pace(source, output, scale, replace=False):
    if not 0. < scale < 1.:
        raise ValueError('Forward pace scale must be strictly between zero and one')
    output.mkdir(parents=True, exist_ok=True)
    path = output/'policy.ts'
    if path.exists() or (output/'result.json').exists():
        raise ValueError('Use a new candidate directory for a forward pace variant')
    extra = {'metadata.json': ''}
    original = torch.jit.load(str(source), map_location='cpu', _extra_files=extra).eval()
    metadata = json.loads(extra['metadata.json'])
    if replace:
        from recovery.reverse_steering import ReverseSteeringPolicy
        old_scale = metadata.get('forward_speed_scale')
        if (not isinstance(old_scale, (float, int)) or not 0. < old_scale < 1.
                or not hasattr(original, 'corridor') or not hasattr(original, 'weights')
                or not hasattr(original.policy, 'scale') or original.policy.scale != old_scale):
            raise ValueError('Replacing pace requires a reverse steering policy with a direct forward pace wrapper')
        pace = ForwardPacePolicy(original.policy.policy, scale)
        variant = ReverseSteeringPolicy(pace, original.weights, original.corridor)
        base_max_speed = metadata['max_speed']/old_scale
    else:
        variant = ForwardPacePolicy(original, scale)
        base_max_speed = metadata['max_speed']
    metadata.update(source_policy=str(source), source_policy_sha256=sha(source), forward_speed_scale=scale,
                    max_speed=base_max_speed*scale)
    artifact = torch.jit.script(variant.eval())
    torch.jit.save(artifact, str(path), _extra_files={'metadata.json': json.dumps(metadata)})
    result = dict(metadata, policy=str(path), policy_sha256=sha(path), closed_loop_validated=False)
    atomic_json(output/'result.json', result)
    return result


class Sequences:
    def __init__(self, rows, seed=1, burn_in_frames=16):
        self.episodes = []
        self.rng = np.random.default_rng(seed)
        self.paths = []
        self.streams = None
        self.neutrals = []
        self.burn_in_frames = burn_in_frames
        # Keep successful demonstrations and guided student drives with their
        # original episode boundaries and actual selected command history.
        for row in rows:
            if row.get('outcome') not in ('recovered', 'complete') or not row.get('dataset'):
                continue
            if not row.get('map', '').startswith('recovery_train_'):
                raise ValueError('Development/final-test demonstrations cannot train the policy')
            with np.load(row['dataset'], allow_pickle=False) as f:
                episode = {k: np.asarray(f[k]) for k in ('scans', 'commands', 'actions', 'valid')}
            n = len(episode['scans'])
            if (episode['scans'].shape != (n, 1080) or episode['commands'].shape != (n, 2)
                    or episode['actions'].shape != (n, 2) or episode['valid'].shape != (n,)):
                raise ValueError('Invalid causal recovery dataset shapes')
            if any(not np.isfinite(episode[k]).all() for k in ('scans', 'commands', 'actions')):
                raise ValueError('Nonfinite recovery demonstration')
            if n >= 64 and episode['valid'].all():
                self.episodes.append(episode)
                self.paths.append(row['dataset'])
                plant = row.get('plant_parameters')
                if plant is not None:
                    neutral = -plant['b']/plant['k']
                elif row.get('plant', 'PF') == 'PF':
                    # Pilotv1/v2 records predate explicit plant metadata; both
                    # used exactly this frozen PF profile (not a real-car fit).
                    neutral = .025/1.30
                else:
                    raise ValueError('Explicit actuator neutral required for non-PF demonstrations')
                self.neutrals.append(neutral)
        if not self.episodes:
            raise RuntimeError('No successfully qualified recovery demonstrations')

    def sample(self, batch=6, length=80):
        scans, commands, targets = [], [], []
        for _ in range(batch):
            e = self.episodes[int(self.rng.integers(len(self.episodes)))]
            # One window never crosses an episode boundary or manual reset.
            start = int(self.rng.integers(max(1, len(e['scans'])-length+1)))
            idx = np.minimum(np.arange(start, start+length), len(e['scans'])-1)
            scans.append(e['scans'][idx]); commands.append(e['commands'][idx]); targets.append(e['actions'][idx])
        return tuple(np.asarray(x, np.float32) for x in (scans, commands, targets))

    def stream(self, batch=6, length=80):
        """Contiguous TBPTT streams; reset/mirror only at a real episode boundary."""
        if self.streams is None:
            self.streams = [None]*batch
        if len(self.streams) != batch:
            raise ValueError('Streaming batch size cannot change mid-episode')
        scans, commands, targets, masks, resets = [], [], [], [], []
        for i, state in enumerate(self.streams):
            reset = state is None
            if reset:
                state = [int(self.rng.integers(len(self.episodes))), 0, bool(self.rng.integers(2))]
            e = self.episodes[state[0]]
            n = min(length, len(e['scans'])-state[1])
            idx = np.minimum(np.arange(state[1], state[1]+length), len(e['scans'])-1)
            x, c, y = (np.array(e[k][idx], dtype=np.float32, copy=True) for k in ('scans', 'commands', 'actions'))
            if state[2]:
                x = x[:, ::-1].copy()
                neutral = self.neutrals[state[0]]
                c[:, 0] = mirror_steering(c[:, 0], neutral)
                y[:, 0] = mirror_steering(y[:, 0], neutral)
            mask = np.arange(length) < n
            if reset:
                mask[:self.burn_in_frames] = False
                if not self.burn_in_frames:
                    # Reset feedback denotes no previously selected command.
                    c[0] = 0.
            scans.append(x); commands.append(c); targets.append(y); masks.append(mask); resets.append(reset)
            state[1] += n
            self.streams[i] = state if state[1] < len(e['scans']) else None
        return (np.asarray(scans), np.asarray(commands), np.asarray(targets),
                np.asarray(masks), np.asarray(resets))


def train(rows, output, updates=1200, device='cuda:0', seed=1, stop_path=None, check_storage=None,
          initialization=None, focus_transitions=False, stabilize_feedback=False, reverse_focus=False):
    require_gpu_training(device)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    if (output/'policy.ts').exists():
        raise ValueError('Use a new candidate directory; never overwrite an evaluated policy')
    torch.manual_seed(seed)
    if device.startswith('cuda') and not torch.cuda.is_available():
        raise RuntimeError('Requested CUDA is unavailable; no silent CPU fallback')
    burn_in_frames = 0 if stabilize_feedback else 16
    data = Sequences(rows, seed, burn_in_frames=burn_in_frames)
    model = RecoveryNetwork().to(device)
    if initialization is not None:
        loaded = torch.load(str(initialization), map_location=device)
        model.load_state_dict(loaded['network'])
    opt = torch.optim.AdamW(model.parameters(), lr=5e-4, weight_decay=1e-5)
    protocol = dict(profile='dead_end_recovery_rnn_pilot', seed=seed, device=device,
        updates_planned=updates, source_datasets=data.paths, batch=6, sequence_frames=80,
        burn_in_frames=burn_in_frames, memory_training='contiguous episode streams; hidden state carried and detached between80-frame chunks',
        architecture_version=2, rate_hz=40, observation='current LiDAR and own selected previous command',
        labels='privileged brake/backtrack/stop/rejoin teacher',
        initialization=str(initialization) if initialization else None,
        focus_transitions=focus_transitions, reverse_focus=reverse_focus,
        stabilize_feedback=stabilize_feedback,
        steering_feedback_noise_std_rad=.06 if stabilize_feedback else 0.,
        augmentation='mirror LiDAR and steering about actuator neutral for the complete episode;5mm range noise',
        augmentation_version=3,
        source_episode_boundaries_preserved=True, physical_vehicle_validated=False)
    atomic_json(output/'protocol.json', protocol)
    started = time.monotonic()
    last_loss = None
    step = 0
    completed = 0
    memory = torch.zeros(1, 6, 96, device=device)
    mode_weights = torch.tensor([1., 2., 2.], device=device)
    corridor = None
    if reverse_focus:
        from recovery.reverse_steering import RobustCorridorFeatures
        corridor = RobustCorridorFeatures().to(device)
    with (output/'loss.jsonl').open('w') as log:
        for step in range(1, updates+1):
            if step % 50 == 0:
                if check_storage is not None:
                    check_storage()
                if stop_path is not None and Path(stop_path).exists():
                    break
            x, c, y, valid, reset = data.stream()
            x, c, y = (torch.from_numpy(a).to(device) for a in (x, c, y))
            mask = torch.from_numpy(valid).to(device).float()
            episode_reset = torch.from_numpy(reset).to(device)
            memory = memory*(~episode_reset).reshape(1, -1, 1)
            x = (x+.005*torch.randn_like(x)).clamp(0., 30.)
            feedback = c
            if stabilize_feedback:
                steer_noise = .06*torch.randn_like(c[..., 0])
                steer_noise[:, 0].masked_fill_(episode_reset, 0.)
                feedback = torch.stack(((c[..., 0]+steer_noise).clamp(-.48, .48), c[..., 1]), dim=-1)
            steering, mode, speed, next_memory = model(x, feedback, memory)
            memory = next_memory.detach()
            target_mode = torch.where(y[..., 1] > .08, 0, torch.where(y[..., 1] < -.08, 2, 1))
            frame_ce = F.cross_entropy(mode.reshape(-1, 3), target_mode.reshape(-1), reduction='none',
                                 weight=mode_weights).reshape_as(mask)
            steering_squared_error = (steering-y[..., 0]/.48).square()
            if focus_transitions:
                braking_reverse = (target_mode == 1) & (c[..., 1] < -.02)
                sharp_forward_turn = (target_mode == 0) & (y[..., 0].abs() > .25)
                frame_ce = frame_ce*(1.+3.*braking_reverse)
                steering_squared_error = steering_squared_error*(1.+sharp_forward_turn)
            if stabilize_feedback:
                steering_squared_error = steering_squared_error*(1.+(target_mode == 2))
            if corridor is not None:
                with torch.no_grad():
                    _, wall_valid = corridor(x)
                fallback = (target_mode == 2) & ~wall_valid.reshape_as(mask)
                steering_squared_error = steering_squared_error*(1.+4.*fallback)
                frame_ce = frame_ce*(1.+2.*((target_mode == 1) & (c[..., 1] < -.02)))
            ce = (frame_ce*mask).sum()/mask.sum().clamp(min=1.)
            active_speed = torch.where(target_mode == 2, speed[..., 1], speed[..., 0])
            target_speed = torch.where(target_mode == 2, -y[..., 1]/REVERSE_CAP, y[..., 1]/8.)
            moving = (target_mode != 1).float()*mask
            speed_loss = ((active_speed-target_speed).square()*moving).sum()/moving.sum().clamp(min=1.)
            steering_loss = (steering_squared_error*mask).sum()/mask.sum().clamp(min=1.)
            loss = ce+6.*steering_loss+3.*speed_loss
            opt.zero_grad(set_to_none=True)
            loss.backward(); nn.utils.clip_grad_norm_(model.parameters(), 1.); opt.step()
            completed = step
            last_loss = float(loss.detach())
            if step % 100 == 0 or step == updates:
                r = dict(update=step, loss=last_loss, mode_loss=float(ce.detach()),
                         steering_loss=float(steering_loss.detach()), wall_s=time.monotonic()-started)
                log.write(json.dumps(r)+'\n'); log.flush(); print(r, flush=True)
                tmp = output/'checkpoint.tmp.pt'
                torch.save(dict(network=model.state_dict(), optimizer=opt.state_dict(), update=step, protocol=protocol), str(tmp))
                os.replace(str(tmp), str(output/'checkpoint.pt'))
    if completed != updates:
        raise RuntimeError(f'Stopped after {completed} updates; periodic checkpoint retained')
    artifact = torch.jit.script(RecoveryPolicy(model.cpu().eval()).eval())
    metadata = dict(protocol, updates_completed=completed, hidden_size=96, scan_rays=1080,
        output='steering radians, signed target m/s', min_speed=-REVERSE_CAP, max_speed=8.,
        forward_command_acceleration_mps2=4., reverse_command_acceleration_mps2=.6,
        command_deceleration_mps2=7., reversal_rest_dwell_s=.25,
        requires_selected_command_feedback=True, requires_episode_reset=True,
        legacy_agent_compatible=False, real_reverse_dynamics_calibrated=False,
        rear_blind_sector_degrees=90, rear_collision_freedom_guaranteed=False)
    torch.jit.save(artifact, str(output/'policy.ts'), _extra_files={'metadata.json': json.dumps(metadata)})
    result = dict(metadata, policy_sha256=sha(output/'policy.ts'), policy=str(output/'policy.ts'),
        loss=last_loss, wall_s=time.monotonic()-started, closed_loop_validated=False)
    atomic_json(output/'result.json', result)
    return result
