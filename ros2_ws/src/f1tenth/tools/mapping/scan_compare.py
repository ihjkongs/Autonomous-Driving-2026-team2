"""Compare real LiDAR scans with simulated scans of the exported map at the SLAM poses.
usage: scan_compare.py <MAP> <bag.npz> <slam_prefix> [n_samples]"""
import sys, os
import numpy as np
from easydict import EasyDict
from ruamel.yaml import YAML
sys.path.insert(0, os.getcwd())
from utils.env import F1Wrapper

name, npz, pref = sys.argv[1:4]; n = int(sys.argv[4]) if len(sys.argv) > 4 else 60
args = EasyDict()
for f in ('configs/task/f1tenth.yaml', 'configs/task/dynamic.yaml'):
    args.update(EasyDict(YAML().load(open(f))))
args.seed = 1
env = F1Wrapper(args=args, maps=[name]); env.reset()
d = np.load(npz); st, scans = d['scan_t'], d['scans']
P = np.load(pref + '_poses.npy')
rng = np.random.default_rng(0)
errs, good = [], []
for k in rng.choice(len(P), n, replace=False):
    t, x, y, th = P[k]
    real = scans[np.argmin(np.abs(st - t))][:1080]
    _, info = env.reset(options={'map': name, 'poses': np.array([[x, y, th]])})
    sim = np.asarray(info['obs_dict']['scans'][0])
    m = min(len(sim), len(real))
    ok = np.isfinite(real[:m]) & (real[:m] > 0.1) & (real[:m] < 8)
    e = np.abs(sim[:m][ok] - real[:m][ok])
    errs.append(np.median(e)); good.append((e < 0.15).mean())
errs, good = np.array(errs), np.array(good)
print(f'{n} poses: median |sim-real| per scan: median {np.median(errs):.3f} m, p90 {np.percentile(errs, 90):.3f} m; '
      f'beams within 0.15 m: median {100 * np.median(good):.0f}%, p10 {100 * np.percentile(good, 10):.0f}%')
