"""Drive a map in the simulator with pure pursuit on its centerline to check the map loads,
the corridor is closed and a lap completes. usage: sim_check.py <MAP> [speed]"""
import sys, os
import numpy as np
from easydict import EasyDict
from ruamel.yaml import YAML
sys.path.insert(0, os.getcwd())
from utils.env import F1Wrapper

name = sys.argv[1]; v = float(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] != 'raceline' else 2.0
# second arg 'raceline': follow <NAME>_raceline.csv with its speed profile
use_rl = len(sys.argv) > 2 and sys.argv[2] == 'raceline'
if use_rl: v = 0.0
args = EasyDict()
for f in ('configs/task/f1tenth.yaml', 'configs/task/dynamic.yaml'):
    args.update(EasyDict(YAML().load(open(f))))
args.max_episode_steps = 4000
if use_rl: args.max_speed = max(args.max_speed, 6.0)  # let the profile's top speed through
args.seed = 1
# optional overrides: MU (tyre friction), MAX_STEER (rad), RACELINE (csv path in simulator format),
# REAL_STEER=0/1 (real-car steering limit in utils/env.py; default from configs/task/f1tenth.yaml)
if os.environ.get('MU'): args.mu = float(os.environ['MU'])
if os.environ.get('MAX_STEER'): args.max_steer = float(os.environ['MAX_STEER'])
if 'REAL_STEER' in os.environ: args.real_steer = os.environ['REAL_STEER'] != '0'
STEER_SCALE = float(os.environ.get('STEER_SCALE', 1.0))  # scale of the steering-limit table (training randomizes +-10%)
args.real_steer_rand = 0.0  # fixed tables for a repeatable check
args.real_accel_rand = 0.0
if 'REAL_ACCEL' in os.environ: args.real_accel = os.environ['REAL_ACCEL'] != '0'
ACCEL_SCALE = float(os.environ.get('ACCEL_SCALE', 1.0))  # scale of the acceleration limits
env = F1Wrapper(args=args, maps=[name])
obs, info = env.reset()
env.real_steer_scale = STEER_SCALE; env.real_accel_scale = ACCEL_SCALE
cl = env._env.track.centerline
xs, ys = np.asarray(cl.xs), np.asarray(cl.ys)
# fixed start on the centerline; lap counted by progress along it (the gym's start-zone toggle
# misfires on compact tracks where another stretch passes within 2 m of the start)
_rl = env._env.track.raceline
start = [float(_rl.xs[0]), float(_rl.ys[0]), float(_rl.yaws[0])] if use_rl else [xs[0], ys[0], float(cl.yaws[0])]
obs, info = env.reset(options={'map': name, 'poses': np.array([start])})
last_i = int(np.argmin(np.hypot(xs - start[0], ys - start[1])))
prog = 0.0
L = 0.35
CTRL = os.environ.get('CTRL', 'stanley')  # raceline mode: stanley (default) or pp (pure pursuit, oscillates above ~6 m/s)
K_E = float(os.environ.get('K_E', 3.0)); K_PSI = float(os.environ.get('K_PSI', 0.6))
V_AHEAD = float(os.environ.get('V_AHEAD', 0.2))  # s of look-ahead for the speed command (raceline mode)
LOOK0 = float(os.environ.get("LOOK0", 0.4)); LOOKV = float(os.environ.get("LOOKV", 0.09))
rl = env._env.track.raceline
rx, ry, rv = np.asarray(rl.xs), np.asarray(rl.ys), np.asarray(rl.vxs)
rpsi, rkap = np.asarray(rl.yaws), np.asarray(rl.ks)
if os.environ.get('RACELINE'):
    _r = np.loadtxt(os.environ['RACELINE'], delimiter=';', comments='#')
    rx, ry, rv = _r[:, 1], _r[:, 2], _r[:, 5]
    rpsi, rkap = _r[:, 3], _r[:, 4]
    if use_rl:
        obs, info = env.reset(options={'map': name, 'poses': np.array([[rx[0], ry[0], _r[0, 3]]])})
        last_i = int(np.argmin(np.hypot(xs - rx[0], ys - ry[0])))
maxdev = 0.0
trace = []  # TRACE=1 prints the last 2 s before the end (time, progress, planned v, actual v, wanted steer, steer limit)
t, mind, done = 0, 9.0, False
while not done and prog < float(cl.ss[-1]):
    od = info['obs_dict']
    x, y, th = od['poses_x'][0], od['poses_y'][0], od['poses_theta'][0]
    i = int(np.argmin(np.hypot(xs - x, ys - y)))
    di = (i - last_i) % len(xs)
    if di < len(xs) // 2: prog += di * 0.1
    last_i = i
    j = i
    look = 0.6 + 0.15 * v if not use_rl else 0.6
    while np.hypot(xs[j] - x, ys[j] - y) < look:
        j = (j + 1) % len(xs)
    if use_rl:
        k = int(np.argmin(np.hypot(rx - x, ry - y)))
        maxdev = max(maxdev, float(np.hypot(rx[k] - x, ry[k] - y)))
        v_now = float(rv[k]); look = LOOK0 + LOOKV * v_now
        # command the planned speed a little ahead: the gym's speed controller lags the command
        v = float(rv[(k + int(V_AHEAD * v_now / 0.1)) % len(rv)])
        j = k
        while np.hypot(rx[j] - x, ry[j] - y) < look:
            j = (j + 1) % len(rx)
        dx, dy = rx[j] - x, ry[j] - y
    else:
        dx, dy = xs[j] - x, ys[j] - y
    ly = -np.sin(th) * dx + np.cos(th) * dy
    steer = np.arctan(2 * L * ly / look ** 2)
    if use_rl and CTRL == 'stanley':
        # predict the pose after the actuation delay, then curvature feedforward + heading + lateral error
        vc = float(od['linear_vels_x'][0]); dl = 0.05
        px, py = x + vc * dl * np.cos(th), y + vc * dl * np.sin(th)
        kk = int(np.argmin(np.hypot(rx - px, ry - py)))
        e = -np.sin(rpsi[kk]) * (px - rx[kk]) + np.cos(rpsi[kk]) * (py - ry[kk])  # left of the line +
        epsi = (rpsi[kk] - th + np.pi) % (2 * np.pi) - np.pi
        steer = np.arctan(L * rkap[kk]) + K_PSI * epsi + np.arctan2(-K_E * e, vc + 1.0)
    act = np.array([np.clip(steer / args.max_steer, -1, 1), np.clip((2 * v - args.max_speed - args.min_speed) / (args.max_speed - args.min_speed), -1, 1)], np.float32)
    obs, r, term, trunc, info = env.step(act)
    trace.append((t * args.timestep, prog, v, float(info['obs_dict']['linear_vels_x'][0]), steer, env.steer_limit(env.speed) if env.real_steer else args.max_steer))
    mind = min(mind, float(np.min(info['obs_dict']['scans'][0])))
    t += 1; done = bool(info['obs_dict']['collisions'][0]) or trunc
od = info['obs_dict']
print(f'map {name}: steps {t} ({t * args.timestep:.1f} s), collision {bool(od["collisions"][0])}, '
      f'progress {prog:.1f} m, min scan {mind:.2f} m, track length {cl.ss[-1]:.1f} m' + (f', max distance from raceline {maxdev:.2f} m' if use_rl else ''))
if os.environ.get('TRACE'):
    for row in trace[-80::(1 if len(trace) < 80 else 4)]:
        print('t %5.2f s  prog %5.1f m  plan %4.2f  actual %4.2f m/s  steer wanted %+.3f  limit %.3f' % row)
