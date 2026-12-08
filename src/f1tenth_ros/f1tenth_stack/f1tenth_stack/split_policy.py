"""Model26 execution partition: neural targets on the chosen device, control on CPU.

The validated TorchScript policy file and its learned weights stay unchanged.
Only the frozen Model26 controller ABI is supported. Its equations below match
the reference's forward after base.targets; geometry and J-turn selection are
called directly from the original artifact, rather than reimplemented.
"""
from typing import Tuple
import time

import torch
from torch import nn


class Model26Controller(nn.Module):
    def __init__(self, core):
        super().__init__()
        # Guard the specialization before omitting disabled experimental branches.
        expected = dict(blend=1., preview=.06, boost=1., auxiliary_blend=0.,
                        motion_feedback=0., persistence=.08, envelope=0.,
                        straight_acceleration=6., braking_preview=0., release_fast=True)
        for key, value in expected.items():
            if getattr(core, key, None) != value:
                raise ValueError('Split backend requires frozen Model26 controller: '+key)
        if getattr(core, 'path_consensus', False) or getattr(core, 'normal_acceleration', 3.) != 3.:
            raise ValueError('Split backend requires the original Model26 path/acceleration settings')
        if core.cosines.device.type != 'cpu' or core.sines.device.type != 'cpu':
            raise ValueError('Split controller geometry must remain on CPU')
        self.core = core

    def forward(self, scans: torch.Tensor, hidden: torch.Tensor,
                previous: torch.Tensor, dt: torch.Tensor,
                raw: torch.Tensor, aux: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        seconds = dt.reshape(-1).clamp(.001, .1)
        old = previous[:, 0]*.48
        old_v = (previous[:, 1]+1.)*4.
        h = hidden[0]
        sh = torch.cat([old[:, None], h[:, :16]], 1)[:, :16]
        vh = torch.cat([old_v[:, None], h[:, 16:32]], 1)[:, :16]
        ages = torch.cat([seconds[:, None], h[:, 32:48]+seconds[:, None]], 1)[:, :16]
        sw = torch.softmax(-abs(ages-.08655)*120., dim=1)
        vw = torch.softmax(-abs(ages-.03740)*120., dim=1)
        effective = h[:, 48]+((.90354*(sw*sh).sum(-1)-.02070-h[:, 48])/.06128).clamp(-5.77, 5.77)*seconds
        velocity = (h[:, 49]+((.97623*(vw*vh).sum(-1)-.09591-h[:, 49])/.26199).clamp(-5., 3.4468)*seconds).clamp(0., 8.)
        scan = scans.reshape(-1, 4, 1080)[:, -1].clamp(0., 30.)
        slope, offset, quality, width = self.core.geometry(scan)
        points = aux[:, :14].reshape(-1, 7, 2)*5.
        pp = torch.atan(.7*points[:, :, 1]/points.square().sum(-1).clamp_min(.04))
        path_gate = ((.24-torch.maximum(abs(pp[:, 3]), abs(pp[:, 4])))/.12).clamp(0., 1.)
        quality = quality*path_gate
        memory = h[:, 50]+(quality-h[:, 50])*seconds/(seconds+torch.where(quality > h[:, 50], .06, .08))
        gate = ((memory-.12)/.50).clamp(0., 1.)
        gate *= ((scan[:, 520:560].amin(-1)-1.)/.7).clamp(0., 1.)
        future_delta = .90354*old-.02070
        mean_delta = (effective+future_delta)*.5
        estimated_omega = velocity*torch.tan(effective)/.35
        motion_quality = torch.zeros_like(old)
        observed_omega = estimated_omega
        feedback = estimated_omega+(observed_omega-estimated_omega)*motion_quality*0.
        yaw_change = feedback*.06
        forward = velocity*.06
        lateral = forward*torch.sin(.2508*mean_delta+yaw_change*.5)
        heading = torch.atan(slope)-yaw_change
        future_offset = (offset+slope*forward-lateral)*torch.cos(torch.atan(slope))
        lookahead = 1.25+.12*velocity
        geometric = torch.atan(.7*(future_offset+lookahead*torch.sin(heading))/(lookahead*lookahead+future_offset*future_offset))
        geometric = ((geometric+.02070)/.90354).clamp(-.48, .48)
        target = (raw[:, 0]*1.12).clamp(-.48, .48)
        target = target+(pp[:, 3]*1.12-target)*0.*path_gate
        target = target+(geometric-target)*(1.*gate)
        steering = torch.maximum(old-3.5*seconds, torch.minimum(old+3.5*seconds, target))
        speed = (raw[:, 1]*.97).clamp(0., 8.)
        front = scan[:, 527:553].amin(-1)
        settled = ((.20-abs(heading))/.10).clamp(0., 1.)*((.20-abs(effective))/.12).clamp(0., 1.)
        speed_gate = gate*settled
        safe_speed = (6.*(front-.9).clamp_min(0.)).sqrt().clamp(0., 8.)
        speed = speed+torch.relu(safe_speed-speed)*(1.*speed_gate)
        acceleration = 3.+1.*gate*(6.-3.)*settled
        speed = torch.maximum(old_v-6.*seconds, torch.minimum(old_v+acceleration*seconds, speed))
        new_h = torch.cat([sh, vh, ages, effective[:, None], velocity[:, None], memory[:, None],
                           gate[:, None], heading[:, None], geometric[:, None], speed_gate[:, None],
                           width[:, None], observed_omega[:, None], motion_quality[:, None], feedback[:, None]], 1)
        return torch.stack([steering, speed], 1), new_h.unsqueeze(0)


class SplitExecution:
    def __init__(self, module, metadata, neural_device):
        experiment = metadata.get('experiment')
        self.jturn = experiment == 'model26_single_jturn_predictive_clearance'
        parent = '32338edbd3aed99fd8fcad27b133ad6cba30a110e94000c0d3e369fa7a99c074'
        if self.jturn:
            if metadata.get('hidden_size') != 315 or metadata.get('parent_policy_sha256') != parent:
                raise ValueError('Split backend requires the known J-turn artifact ABI')
            core = module.guard.original
        elif experiment == 'model24_corridor_exit_release' and metadata.get('model_number') == 26:
            core = module
        else:
            raise ValueError('Split backend only supports reference Model26 and its J-turn trial')
        self.module = module
        self.controller = torch.jit.script(Model26Controller(core).eval())
        self.neural_device = torch.device(neural_device)
        # Only neural weights move. Geometry/place/predictor buffers stay on CPU.
        self.neural = core.base.to(self.neural_device).eval()
        self.last_stage_ms = {}

    def __call__(self, observation, hidden, previous, dt):
        started = time.perf_counter()
        if self.neural_device.type == 'cuda':
            # The laptop's Ampere cuDNN TF32 path exceeded the existing1e-3
            # parity tolerance on the long record. Keep FP32 target arithmetic
            # and restore process settings after dispatch. Xavier has no TF32.
            old_matmul = torch.backends.cuda.matmul.allow_tf32
            try:
                torch.backends.cuda.matmul.allow_tf32 = False
                with torch.backends.cudnn.flags(enabled=torch.backends.cudnn.enabled,
                                                benchmark=torch.backends.cudnn.benchmark,
                                                deterministic=torch.backends.cudnn.deterministic,
                                                allow_tf32=False):
                    raw, auxiliary = self.neural.targets(observation.to(self.neural_device))
            finally:
                torch.backends.cuda.matmul.allow_tf32 = old_matmul
        else:
            raw, auxiliary = self.neural.targets(observation)
        raw, auxiliary = raw.cpu(), auxiliary.cpu()
        neural_done = time.perf_counter()
        action, state = self.controller(observation, hidden[:, :, :59], previous, dt,
                                        raw, auxiliary)
        control_done = time.perf_counter()
        if self.jturn:
            scan = observation.reshape(-1, 4, 1080)[:, -1].clamp(0., 30.)
            action, diagnostic, place = self.module.select(
                scan, state[0], action, previous, dt, hidden[0, :, 65:])
            state = torch.cat([state, diagnostic[None], place[None]], 2)
        done = time.perf_counter()
        self.last_stage_ms = dict(neural_and_transfers=1000*(neural_done-started),
                                  controller_cpu=1000*(control_done-neural_done),
                                  place_and_guard_cpu=1000*(done-control_done))
        return action, state
