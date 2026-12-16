"""Lap times of a field drive at one fixed gate (read only): the gate is the line across the track at centre-line s = GATE; a lap is the time
between two crossings in driving direction, interpolated between map-matched frames. Also start laps: from 'enabled by l' to the first
crossing after a full lap. Laps that contain a stop key are not laps and are left out.
usage: lap_times.py NAME=BAG:TRACK.npz [...]    env GATE (default 20.0: the middle of a clean stretch, pose fit good there; also prints s=0)"""
import sys, os, glob, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import localize as Z
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../tools')]
import guard_bag_replay as GB, final_bag_check as FB
def cross(A, g):
    k = np.argmin(abs(Z.S - g)); c, h = Z.cl[k], Z.TH[k]; u = (A[:, 3] - c[0]) * np.cos(h) + (A[:, 4] - c[1]) * np.sin(h); v = -(A[:, 3] - c[0]) * np.sin(h) + (A[:, 4] - c[1]) * np.cos(h); X = []
    for i in range(len(A) - 1):
        dt = A[i + 1, 0] - A[i, 0]
        if u[i] < 0 <= u[i + 1] and dt < .4 and abs(v[i]) < 1. and u[i + 1] - u[i] < 2.5 and np.cos(A[i, 5] - h) > .3: X.append(A[i, 0] + dt * -u[i] / (u[i + 1] - u[i]))
    return np.array(X)
def segs(b):
    c = GB.connect(sorted(glob.glob(os.path.join(os.path.expanduser('~/projects'), b, '*.db3')))[0]); t0 = GB.rows(c, '/scan')[0][0] * 1e-9; on = None; out = []
    for r in GB.rows(c, '/rosout'):
        t = r[0] * 1e-9 - t0; m = FB.parse_log(bytes(r[1]))[-1]
        if 'enabled by l' in m: on = t
        elif ('stopped by s' in m or 'heartbeat lost' in m or 'disarm' in m.lower()) and on is not None: out.append((on, t)); on = None
    return out + ([(on, 1e9)] if on is not None else [])
if __name__ == '__main__':
    for a in sys.argv[1:]:
        n, r = a.split('=', 1); b, npz = r.split(':'); A = np.load(npz)['A']; A = A[A[:, 6] < .06]; print(n)
        for k, (l, s) in enumerate(segs(b)):
            for g in (float(os.environ.get('GATE', 20.)), 0.):
                X = cross(A[(A[:, 0] >= l) & (A[:, 0] <= s)], g); X = X[np.r_[True, np.diff(X) > 5.]] if len(X) else X; D = np.diff(X)
                print('  segment %d (l %.1f - s %.1f) gate s=%4.1f: crossings %s | laps %s%s' % (k + 1, l, s, g, np.round(X, 2).tolist(), np.round(D, 2).tolist(), ' | start lap (l key to s=0 a full lap later) %.2f' % ([x for x in X if x - l > 6.][0] - l) if g == 0. and len([x for x in X if x - l > 6.]) else ''))
