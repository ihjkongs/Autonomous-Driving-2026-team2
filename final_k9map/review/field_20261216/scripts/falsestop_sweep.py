"""Replay the close-stop rule on every autonomous second of the field bags with parameter variants: engagements while the car is moving without a
car ahead are false stops. Open loop (the recorded car does not react), read only, no sim.
usage: falsestop_sweep.py [detail]"""
import sys, os, glob, importlib.util, numpy as np
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')); sys.path[:0] = [R + '/tools']
import guard_bag_replay as GB, final_bag_check as FB
sp = importlib.util.spec_from_file_location('cs', R + '/overlay/files/src/f1tenth/mzK_closestop.py'); CS = importlib.util.module_from_spec(sp); sp.loader.exec_module(CS)
P = os.path.expanduser('~/projects/')
B = sorted(os.path.basename(x) for x in glob.glob(P + 'drive_final_*') if not x.endswith('_settings')) + ['drive_k9_limit8_a3_d8_cpu_20261215_132608', 'drive_k9_limit8_a4_d7_cpu_20261215_132428', 'drive_k9_limit8_a4_d7_cpu_20261214_220304', 'drive_k9_limit8_a4_d7_cpu_20261214_175243']
V = {'now': {}, 'frames5': dict(frames=5), 'frames8': dict(frames=8), 'vmax1.5': dict(vmax=1.5), 'vmax1.2': dict(vmax=1.2), 'gap0.4': dict(gap=.4), 'gap0.35': dict(gap=.35), 'gap0.3': dict(gap=.3),
     'half0.12': dict(half_w=.12), 'half0.10': dict(half_w=.10), 'fov45': dict(fov_deg=45.), 'g.4h.12': dict(gap=.4, half_w=.12), 'g.35h.12': dict(gap=.35, half_w=.12), 'g.35f5': dict(gap=.35, frames=5), 'avg1': dict(steer_avg=1)}
tot = {k: [0, 0] for k in V}; print('%-44s' % 'bag', ' '.join('%8s' % k for k in V))
for b in B:
    db = sorted(glob.glob(P + b + '/*.db3'))[0]; c = GB.connect(db); S = GB.rows(c, '/scan'); D = GB.rows(c, '/drive'); L = GB.rows(c, '/rosout'); O = GB.rows(c, '/odom')
    dt = np.array([r[0] for r in D], float) * 1e-9; dv = np.array([FB.parse_drive(bytes(x)) for _, x in D]).reshape(-1, 2); ot = np.array([r[0] for r in O], float) * 1e-9; ov = np.array([GB.parse_odom(bytes(x)) for _, x in O])
    lg = [(r[0] * 1e-9, FB.parse_log(bytes(r[1]))[2]) for r in L]; on = sorted([(t, 1) for t, m in lg if 'enabled by l' in m] + [(t, 0) for t, m in lg if 'stopped by s' in m or 'heartbeat lost' in m]); live = [t for t, m in lg if 'stop engaged' in m]; t0 = S[0][0] * 1e-9
    g = {k: CS.CloseStop(bumper=.22, **v) for k, v in V.items()}; ev = {k: [] for k in V}; pv = None
    for ts, x in S:
        t = ts * 1e-9; st = [z for z in on if z[0] <= t]
        if not st or not st[-1][1]: continue
        if st[-1][0] != pv: pv = st[-1][0]; g = {k: CS.CloseStop(bumper=.22, **v) for k, v in V.items()}
        j = np.searchsorted(dt, t) - 1; j2 = min(j + 1, len(dv) - 1)
        if j < 0: continue
        amin, inc, _, _, r = GB.parse_scan(bytes(x)); obs = GB.to_obs(amin, inc, r); w = float(np.interp(t, ot, ov)) if len(ot) else float(dv[j, 1])
        for k, q in g.items():
            was = q.active; a = q.update(obs, float(dv[j, 1]), float(dv[j2, 0]))
            if a and not was and w > .5: ev[k].append((round(t - t0, 1), round(w, 2)))
    print('%-44s' % b[:44], ' '.join('%8d' % len(ev[k]) for k in V), ' live log', [round(t - t0, 1) for t in live], flush=True)
    if 'detail' in sys.argv: print('    now', ev['now'])
    for k in V: tot[k][0 if 'R16' in b else 1] += len(ev[k])
print('%-44s' % 'R16 total', ' '.join('%8d' % tot[k][0] for k in V)); print('%-44s' % 'other total', ' '.join('%8d' % tot[k][1] for k in V))
