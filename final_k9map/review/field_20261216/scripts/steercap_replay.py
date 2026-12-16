"""Open-loop replay of the steering-linked speed cap (overlay mzK_steercap.SteerCap, the W015 rule) on lap_profile tracks (read only):
where the cap would have lowered the recorded speed command, the command left in the crash corner, and the time it would cost.
Open loop: the recorded steer is used as it is; with a lower speed the model would steer differently, so this is a first estimate only.
usage: steercap_replay.py 'JSON_PARAMS' CAP=TRACK.npz [...]   e.g. '{"u0":0.38,"u1":0.46,"vtop":4.6,"vmin":4.0,"hold":0.6}' 5=r16_5.npz
columns of a track: t, s, lat, x, y, theta, fit, clearance, side, cx, wheel v, speed command, steer"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../overlay/files/src/f1tenth'))
from mzK_steercap import SteerCap
L = 50.9; P = json.loads(sys.argv[1]); print('params', P)
for a in sys.argv[2:]:
    cap, f = a.split('=', 1); A = np.load(f)['A']; u = np.unwrap(A[:, 1] * 2 * np.pi / L) * L / 2 / np.pi; laps = (u[-1] - u[0]) / L
    R = SteerCap(**P); c = [R.update(A[i, 12], A[i, 0]) for i in range(len(A))]
    c = np.array(c, float); cmd = A[:, 11]; new = np.minimum(cmd, c); on = (new < cmd - .02) & (A[:, 10] > .5); dt = np.r_[np.diff(A[:, 0]), 0.]; dt[dt > .3] = 0.
    cost = np.sum(dt[on] * (cmd[on] / np.maximum(new[on], .1) - 1.)); print('cap %s: %.1f laps, cap lowers the command %.1f%% of the time, open-loop cost %.2f s per lap' % (cap, laps, 100 * dt[on].sum() / dt.sum(), cost / laps))
    b = np.floor(A[:, 1] / 2.).astype(int); z = ['s %d-%d: %.0f%% (-%.2f)' % (2 * i, 2 * i + 2, 100 * on[b == i].mean(), (cmd - new)[(b == i) & on].mean()) for i in np.unique(b) if on[b == i].mean() > .08]; print('   where (share of frames, mean cut m/s): ' + '; '.join(z))
    lap = np.floor((u - 5.) / L); q = []
    for k in np.unique(lap):
        m = (lap == k) & (A[:, 1] >= 13.5) & (A[:, 1] < 14.5)
        if m.sum() > 2 and A[m, 10].mean() > 3.5: q.append((cmd[m].mean(), new[m].mean(), A[m, 10].mean()))
    q = np.array(q); print('   crash-corner bend s 13.5-14.5: recorded command %.2f-%.2f, with the cap %.2f-%.2f, recorded wheel %.2f-%.2f -> wheel with the cap about %.2f-%.2f (wheel/command as recorded)' % (q[:, 0].min(), q[:, 0].max(), q[:, 1].min(), q[:, 1].max(), q[:, 2].min(), q[:, 2].max(), (q[:, 2] * q[:, 1] / q[:, 0]).min(), (q[:, 2] * q[:, 1] / q[:, 0]).max()))
