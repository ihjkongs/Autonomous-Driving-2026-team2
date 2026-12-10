"""Build the dashboard's grip dataset from SLAM poses (yaw over 0.5 s windows) and ERPM speed.
usage: build_grip_json.py <out.json> <slam_prefix>... (each needs _poses.npy and _dyn.npz)"""
import sys, os, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
out, prefs = sys.argv[1], sys.argv[2:]
W, L = 0.5, 0.33
V, Wz, ST, RNG = [], [], [], []
for p in prefs:
    P = np.load(p + '_poses.npy'); t, x, y, th = P.T; th = np.unwrap(th)
    D = np.load(p + '_dyn.npz'); v = D['erpm'] / 2950.0; steer = D['steer']
    i0 = np.searchsorted(t, t - W / 2); i1 = np.clip(np.searchsorted(t, t + W / 2), 0, len(t) - 1)
    dt = t[i1] - t[i0]; ok = (dt > 0.6 * W) & (v > 0.8)
    w = (th[i1] - th[i0]) / np.maximum(dt, 1e-6)
    rng = np.array([np.ptp(steer[a:b + 1]) for a, b in zip(i0, i1)])
    V.append(v[ok]); Wz.append(w[ok]); ST.append(steer[ok]); RNG.append(rng[ok])
v, w, steer, rng = map(np.concatenate, (V, Wz, ST, RNG))
rows = []
for lo, hi in ((0.8, 1.8), (1.8, 2.4), (2.4, 3.0), (3.0, 4.0)):
    s = (v >= lo) & (v < hi)
    fl = s & (np.abs(steer) >= 0.4) & (rng < 0.1)
    if fl.sum() < 10:
        continue
    alat_all = v[s] * np.abs(w[s]); alat = v[fl] * np.abs(w[fl])
    cmd_w = v[fl] * np.tan(np.abs(steer[fl])) / L
    rows.append({'speed_lo': lo, 'speed_hi': hi, 'label': f'{lo:.1f}-{hi:.1f} m/s', 'samples': int(fl.sum()),
                 'cmd_steer_abs': round(float(np.mean(np.abs(steer[fl]))), 3),
                 'turn_ratio': round(float(np.median(np.abs(w[fl]) / cmd_w)), 2),
                 'eff_steer_rad': round(float(np.median(np.arctan(np.abs(w[fl]) * L / v[fl]))), 3),
                 'lat_accel_med': round(float(np.median(alat)), 1),
                 'lat_accel_p90': round(float(np.percentile(alat_all, 90)), 1)})
code = [{'label': f, 'value': open(os.path.join(HERE, f), encoding='utf-8').read(), 'type': 'code', 'lang': 'python'}
        for f in ('build_grip_json.py', 'slam.py', 'calib_from_slam.py', 'extract_bag.py', 'bagdec.py')]
meta = code + [
    {'label': 'Method', 'value': 'Car poses from offline LiDAR SLAM (scan-to-map matching with loop closure). Yaw rate = SLAM heading change over 0.5 s windows; speed = VESC ERPM / 2950 (SLAM speed agrees within 1%). Only steady full-lock samples: |steer| >= 0.4 rad and steering range within the window < 0.1 rad. eff_steer = steering angle that gives the measured yaw rate with a 0.33 m wheelbase; lat_accel = speed x yaw rate; lat_accel_p90 = 90th percentile over all samples in the speed bin.'},
    {'label': 'Runs', 'value': 'qualifying_mapping_model5_leftassist_20261201_214851 (first 3.2 laps), drive_model24_decel6_limit6_20261207_125412 (first 2.2 laps)'},
    {'label': 'Correction', 'value': 'Replaces the 2026-12-08 estimate from LiDAR signature rotation, which under-measured yaw rate by about half (it gave 3.1-3.6 m/s^2).'},
    {'label': 'Simulator', 'value': 'configs/task/dynamic.yaml mu = 1.0489, about 10.3 m/s^2 of lateral grip'}]
json.dump({'rows': rows, 'meta': meta}, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
for r in rows: print(r)
