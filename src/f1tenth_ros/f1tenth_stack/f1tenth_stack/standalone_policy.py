"""One-file TorchScript runner; optional map-derived features are embedded."""
from collections import deque
import json
import time
from pathlib import Path
import numpy as np
import torch


class StandalonePolicy:
    def __init__(self, path, device='cpu', scan_timeout=.2, backend='torchscript'):
        if backend not in ('torchscript', 'split'):
            raise ValueError('Policy backend must be torchscript or split')
        self.backend = backend
        self.device = torch.device(device)
        self.state_device = torch.device('cpu') if backend == 'split' else self.device
        extra = {'metadata.json': ''}
        self.module = torch.jit.load(str(Path(path).expanduser()), map_location=self.state_device, _extra_files=extra).eval()
        if not extra['metadata.json']:
            raise ValueError('Standalone policy has no embedded metadata')
        self.metadata = json.loads(extra['metadata.json'])
        self.frames = int(self.metadata['lidar_frames'])
        self.recurrent = self.metadata.get('format') == 'f1tenth-recurrent-lidar-v2'
        if (self.metadata.get('format') not in ('f1tenth-physical-lidar-v1', 'f1tenth-recurrent-lidar-v2') or
                self.metadata['rays_per_frame'] != 1080 or self.frames < 1 or
                self.metadata['obs_dim'] != self.frames*1080 or
                self.metadata['fov_rad'] != 4.7 or self.metadata['max_range_m'] != 30.):
            raise ValueError('Incompatible standalone policy input contract')
        limits = [self.metadata[k] for k in ('max_steer', 'min_speed', 'max_speed')]
        if not np.isfinite(limits).all() or limits[0] <= 0 or limits[1] < 0 or limits[2] < limits[1]:
            raise ValueError('Invalid standalone policy output limits')
        self.scan_timeout = float(scan_timeout)
        if not np.isfinite(self.scan_timeout) or self.scan_timeout <= 0:
            raise ValueError('Invalid scan timeout')
        self.history = deque(maxlen=self.frames)
        self.last_time = None
        self.hidden_size = int(self.metadata.get('hidden_size', 0))
        if self.recurrent and not 1 <= self.hidden_size <= 512:
            raise ValueError('Invalid recurrent policy memory size')
        if self.recurrent and not limits[2] > limits[1]:
            raise ValueError('Recurrent policy needs a nonzero speed range')
        timestep = float(self.metadata.get('timestep_s', .025))
        if not np.isfinite(timestep) or not 0 < timestep <= self.scan_timeout:
            raise ValueError('Invalid policy timestep')
        self.split_runtime = None
        if backend == 'split':
            from f1tenth_stack.split_policy import SplitExecution
            self.split_runtime = SplitExecution(self.module, self.metadata, self.device)
        self.reset()
        self.startup_stats = self.warmup()

    def warmup(self):
        """Complete device startup before ROS can subscribe to an arming key.

        Never return a selected command or retain temporal/controller state.
        A persistently slow runtime fails initialization instead of starting
        a vehicle which repeatedly times out after the operator presses l.
        """
        axis = np.linspace(-2.35, 2.35, 1080, dtype=np.float32)
        profiles = [np.zeros(1080, np.float32), np.full(1080, 30., np.float32),
                    (3.+.4*np.cos(axis)).astype(np.float32)]
        limit = min(.05, self.scan_timeout*.25)
        elapsed = []
        try:
            for i in range(48):
                self.reset()
                observation = np.tile(profiles[i % len(profiles)], self.frames)
                started = time.perf_counter()
                self._infer(observation)
                elapsed.append(time.perf_counter()-started)
                if len(elapsed) >= 12 and max(elapsed[-6:]) <= limit:
                    return dict(calls=len(elapsed), last_window_calls=6,
                                first_call_ms=1000*elapsed[0],
                                all_calls_max_ms=1000*max(elapsed),
                                last_window_max_ms=1000*max(elapsed[-6:]),
                                accepted_max_ms=1000*limit,
                                backend=self.backend, neural_device=str(self.device),
                                controller_device=str(self.state_device),
                                jit_runtime_optimization=False)
            raise RuntimeError('Policy warmup did not stabilize: last max %.1fms > %.1fms; '
                               'drive remains unavailable' % (1000*max(elapsed[-6:]), 1000*limit))
        finally:
            self.reset()

    def reset(self):
        self.history.clear()
        self.last_time = None
        self.inference_dt = float(self.metadata.get('timestep_s', .025))
        self.hidden = torch.zeros(1, 1, self.hidden_size, device=self.state_device)
        self.previous_command = torch.tensor([[0., -1.]], device=self.state_device)

    def record_command(self, steering, speed):
        """Remember the selected command after a cap/stop; no sensor input added."""
        if not self.recurrent:
            return
        if not np.isfinite([steering, speed]).all() or speed < 0:
            self.reset()
            raise ValueError('Invalid executed command')
        maximum = float(self.metadata['max_speed'])
        minimum = float(self.metadata['min_speed'])
        self.previous_command = torch.tensor([[
            np.clip(steering/self.metadata['max_steer'], -1., 1.),
            np.clip(2*(speed-minimum)/(maximum-minimum)-1., -1., 1.)]],
            device=self.state_device, dtype=torch.float32)

    def acceleration_status(self):
        """Optional controller telemetry; absent for existing policy artifacts."""
        indices = self.metadata.get('acceleration_telemetry_indices')
        if not indices:
            return None
        if (not self.recurrent or any(type(i) is not int or not 0 <= i < self.hidden_size
                                      for i in indices.values())):
            raise ValueError('Invalid acceleration telemetry indices')
        keys = list(indices)
        values = self.hidden[0, 0, [indices[k] for k in keys]].detach().cpu().tolist()
        result = dict(zip(keys, values))
        # A reset hidden state has no inference yet; the normal bound is3.
        if result['acceleration_limit'] == 0.:
            result['acceleration_limit'] = 3.
        return result

    def corner_status(self):
        """Read the frozen J-turn trial's diagnostic state without changing it.

        The artifact ABI fixes slots59..64 as predictor diagnostics and309..314
        as place-recognition diagnostics. No extra forward pass is performed.
        Other artifacts have no J-turn telemetry.
        """
        if self.metadata.get('experiment') != 'model26_single_jturn_predictive_clearance':
            return None
        if not self.recurrent or self.hidden_size != 315:
            raise ValueError('Invalid J-turn telemetry state contract')
        keys = ('predicted_original_gap_m', 'predicted_selected_gap_m',
                'original_risk', 'selected_risk', 'steering_correction_rad',
                'clearance_urgency',
                'correction_active', 'confirmation_s', 'region_probability',
                'route_phase_m', 'route_spread_m', 'descriptor_error', 'speed_gate')
        indices = list(range(59, 65))+list(range(309, 315))+[54]
        values = self.hidden[0, 0, indices].detach().cpu().tolist()
        result = dict(zip(keys, values))
        result['predictor_changed'] = abs(result['steering_correction_rad']) > 1e-6
        result['acceleration_limit_mps2'] = 3.+3.*result['speed_gate']
        result['deceleration_limit_mps2'] = 6.
        return result

    def _infer(self, observation):
        # Jetson logs showed late first-use stalls after three zero-only
        # warmup calls. Use the same non-optimizing execution path for warmup
        # and every live call, so JIT optimization is not deferred until l.
        with torch.inference_mode(), torch.jit.optimized_execution(False):
            tensor = torch.as_tensor(observation, device=self.state_device).unsqueeze(0)
            if self.recurrent:
                step = torch.tensor([[self.inference_dt]], device=self.state_device)
                if self.split_runtime is None:
                    action, hidden = self.module(tensor, self.hidden, self.previous_command, step)
                else:
                    action, hidden = self.split_runtime(tensor, self.hidden, self.previous_command, step)
                if hidden.shape != self.hidden.shape or not torch.isfinite(hidden).all():
                    self.reset()
                    raise ValueError('Invalid recurrent policy state')
                self.hidden = hidden
                action = action.cpu().numpy().reshape(-1)
            else:
                action = self.module(tensor).cpu().numpy().reshape(-1)
        if action.shape != (2,) or not np.isfinite(action).all():
            raise ValueError('Standalone policy returned invalid actions')
        if (abs(action[0]) > self.metadata['max_steer']+1e-5 or
                action[1] < self.metadata['min_speed']-1e-5 or action[1] > self.metadata['max_speed']+1e-5):
            raise ValueError('Standalone policy action violates embedded limits')
        self.record_command(float(action[0]), float(action[1]))
        return float(action[0]), float(action[1])

    def predict(self, scan, now):
        scan = np.asarray(scan, dtype=np.float32)
        if scan.shape != (1080,) or not np.isfinite(scan).all() or not np.isfinite(now):
            self.reset()
            raise ValueError('Invalid policy scan or time')
        if self.last_time is not None and (now <= self.last_time or now-self.last_time > self.scan_timeout):
            self.reset()
        self.inference_dt = (float(np.clip(now-self.last_time, .001, .1))
                             if self.last_time is not None else
                             float(self.metadata.get('timestep_s', .025)))
        if not self.history:
            for _ in range(self.frames):
                self.history.append(scan.copy())
        else:
            self.history.append(scan.copy())
        self.last_time = now
        return self._infer(np.concatenate(list(self.history)))
