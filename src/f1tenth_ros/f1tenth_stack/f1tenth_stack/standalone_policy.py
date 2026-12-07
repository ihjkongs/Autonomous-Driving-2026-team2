"""One-file TorchScript policy runner; no map, waypoints or expert required."""
from collections import deque
import json
from pathlib import Path
import numpy as np
import torch


class StandalonePolicy:
    def __init__(self, path, device='cpu', scan_timeout=.2):
        self.device = torch.device(device)
        extra = {'metadata.json': ''}
        self.module = torch.jit.load(str(Path(path).expanduser()), map_location=self.device, _extra_files=extra).eval()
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
        self.reset()
        # TorchScript may optimize its execution plan on the second invocation.
        # Finish that startup work before accepting a time-limited scan callback.
        for _ in range(3):
            self._infer(np.zeros(self.frames*1080, dtype=np.float32))
        self.reset()

    def reset(self):
        self.history.clear()
        self.last_time = None
        self.inference_dt = float(self.metadata.get('timestep_s', .025))
        self.hidden = torch.zeros(1, 1, self.hidden_size, device=self.device)
        self.previous_command = torch.tensor([[0., -1.]], device=self.device)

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
            device=self.device, dtype=torch.float32)

    def _infer(self, observation):
        with torch.inference_mode():
            tensor = torch.as_tensor(observation, device=self.device).unsqueeze(0)
            if self.recurrent:
                action, hidden = self.module(tensor, self.hidden, self.previous_command,
                    torch.tensor([[self.inference_dt]], device=self.device))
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
