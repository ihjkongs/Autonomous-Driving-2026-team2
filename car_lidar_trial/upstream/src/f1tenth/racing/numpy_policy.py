"""BC (+ residual) policy forward pass in numpy only: no torch needed (car node, evaluation workers)."""
import numpy as np


class NumpyPolicy:
    """BC (+ optional residual) forward pass in numpy. Activations: BC uses ELU, residual uses tanh."""

    def __init__(self, path):
        d = np.load(path)
        self.mean, self.std = d['obs_mean'], d['obs_std']
        self.bc = [(d[f'bc_W{i}'], d[f'bc_b{i}']) for i in range(int(d['bc_n']))]
        self.res = [(d[f'res_W{i}'], d[f'res_b{i}']) for i in range(int(d['res_n']))] if 'res_n' in d else None
        self.scale = d['res_scale'] if 'res_scale' in d else None
        # res_gain: fixed factor on the trained residual (12/10: v8 it1300 at 0.5 crashed less than both the BC and the
        # full residual on two 96-seed sets, docs/xcheck/2026-12-10_ppo-fix-design); absent = 1
        self.gain = float(d['res_gain']) if 'res_gain' in d else 1.0
        # 12/13 (head-to-head): a second residual trained on top of the BC + residual policy; its scale is
        # res2_scale for u > 0 and res2_scale_neg for u < 0 (e.g. more room to slow down than to speed up)
        self.res2 = [(d[f'res2_W{i}'], d[f'res2_b{i}']) for i in range(int(d['res2_n']))] if 'res2_n' in d else None
        if self.res2 is not None:
            self.scale2, self.scale2_neg = d['res2_scale'], d['res2_scale_neg']

    @staticmethod
    def _run(layers, x, act):
        for k, (W, b) in enumerate(layers):
            x = x @ W.T + b
            if k < len(layers) - 1:
                x = act(x)
        return x

    def parts(self, obs):
        """(BC action, final action); equal when there is no residual."""
        obs = np.asarray(obs, np.float32)[..., :len(self.mean)]  # older 87-dim policies: no quality input
        x = (obs - self.mean) / self.std
        a_bc = np.tanh(self._run(self.bc, x, lambda z: np.where(z > 0, z, np.expm1(np.minimum(z, 0)))))
        a = a_bc
        if self.res is not None:
            u = self._run(self.res, np.concatenate([x, a_bc], -1), np.tanh)
            a = np.clip(a_bc + self.gain * self.scale * np.clip(u, -1, 1), -1, 1)
        if self.res2 is not None:
            u = np.clip(self._run(self.res2, np.concatenate([x, a], -1), np.tanh), -1, 1)
            a = np.clip(a + np.where(u > 0, self.scale2, self.scale2_neg) * u, -1, 1)
        return a_bc, a

    def __call__(self, obs):
        return self.parts(obs)[1]
