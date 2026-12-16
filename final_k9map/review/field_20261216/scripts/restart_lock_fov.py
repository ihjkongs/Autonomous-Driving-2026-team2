"""Restart lock against the close-stop FOV (read only, no sim): the recorded scans and /drive steer of a field bag are replayed through the
close-stop rule; counted are the engagements while the car stands (wheel speed <= 0.1 m/s) and how long the rule stays active there.
The recorded steer while the node is blocked is the model's own output, so this is what the node would have seen.
usage: restart_lock_fov.py BAG [BAG ...]"""
import sys, os, glob, numpy as np
import importlib.util
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')); sys.path[:0] = [R + '/tools']
import guard_bag_replay as GB, final_bag_check as FB
sp = importlib.util.spec_from_file_location('cs', R + '/overlay/files/src/f1tenth/mzK_closestop.py'); CS = importlib.util.module_from_spec(sp); sp.loader.exec_module(CS)
P = os.path.expanduser('~/projects/'); FV = (60., 55., 50., 45.); DEG = np.degrees(CS.ANG)
for b in sys.argv[1:]:
    c = GB.connect(sorted(glob.glob(P + b + '/*.db3'))[0]); Sc = GB.rows(c, '/scan'); D = GB.rows(c, '/drive'); O = GB.rows(c, '/odom'); f = lambda r: np.array([x[0] for x in r], float) * 1e-9
    dt, dv, ot, ov = f(D), np.array([FB.parse_drive(bytes(x)) for _, x in D]).reshape(-1, 2), f(O), np.array([GB.parse_odom(bytes(x)) for _, x in O]); t0 = Sc[0][0] * 1e-9
    g = {x: CS.CloseStop(bumper=.22, fov_deg=x) for x in FV}; n = {x: [] for x in FV}; act = {x: 0 for x in FV}; ns = 0; info = []
    for ts, x in Sc:
        t = ts * 1e-9; j = min(np.searchsorted(dt, t), len(dv) - 1); w = float(np.interp(t, ot, ov)); amin, inc, _, _, r = GB.parse_scan(bytes(x)); obs = GB.to_obs(amin, inc, r); st = abs(w) <= .1; ns += st
        for fv, q in g.items():
            was = q.active; a = q.update(obs, float(dv[max(j - 1, 0), 1]), float(dv[j, 0])); act[fv] += bool(a and st)
            if a and not was and st:
                n[fv].append(round(t - t0, 1))
                if fv == 60.: m = q.box(obs, float(np.mean(q.sh))); info.append('t %.1f steer %+.2f box beams %.0f..%.0f deg at %.2f..%.2f m' % (t - t0, np.mean(q.sh), DEG[m].min(), DEG[m].max(), obs[m].min(), obs[m].max()))
    print(b[12:46], 'standing scans %d (%.0f s)' % (ns, ns * .025)); [print('   fov60 engage:', x) for x in info]
    for fv in FV: print('   fov %2d: engagements while standing %d at t %s, active while standing %.1f s' % (fv, len(n[fv]), n[fv], act[fv] * .025))
