"""Effective full-lock steering vs speed from real drives (SLAM yaw rate, wheel speed), against the table the
line / sim use (EFF_S). Samples: |steer command| >= 0.45 held for >= 0.4 s, from 0.25 s after it started (servo and
yaw settled) to its end, where the SLAM speed is within 25 % of the wheel speed. eff = atan(|w| / v * 0.33), v = ERPM / 2950.
usage: steer_env.py <label>=<prefix with _dyn.npz> ..."""
import sys, numpy as np
EFF_V = np.array([0.0, 1.3, 2.1, 2.7, 3.5, 4.5, 6.0, 9.0]); EFF_S = np.array([0.48, 0.442, 0.338, 0.311, 0.293, 0.293, 0.293, 0.293])
BINS = [(1.0, 1.6), (1.6, 2.2), (2.2, 2.8), (2.8, 3.5), (3.5, 4.5)]
allv, alle = [], []
for arg in sys.argv[1:]:
    lab, pref = arg.split('=', 1)
    D = np.load(pref + '_dyn.npz'); t, w, steer, erpm = D['t'], D['w'], D['steer'], D['erpm']
    v = erpm / 2950.0
    full = np.abs(steer) >= 0.45
    keep = np.zeros(len(t), bool)
    edges = np.flatnonzero(np.diff(np.r_[0, full.astype(int), 0]))
    for a, b in zip(edges[::2], edges[1::2]):
        if t[b - 1] - t[a] >= 0.4:
            keep[a:b] = t[a:b] >= t[a] + 0.25
    vs = D['v']  # SLAM speed: wheel speed must agree (no wheel spin, car not held)
    keep &= (v > 0.8) & (np.sign(w) == np.sign(steer)) & (np.abs(vs / np.maximum(v, 0.1) - 1) < 0.25)
    eff = np.arctan(np.abs(w) / np.maximum(v, 0.1) * 0.33)
    allv.append(v[keep]); alle.append(eff[keep])
    row = []
    for lo, hi in BINS:
        m = keep & (v >= lo) & (v < hi)
        tab = np.interp((lo + hi) / 2, EFF_V, EFF_S)
        row.append(f'{lo:.1f}-{hi:.1f}: n {m.sum():3d}' + (f' p50 {np.median(eff[m]):.3f} p90 {np.percentile(eff[m], 90):.3f} (table {tab:.3f})' if m.sum() >= 5 else ''))
    print(f'{lab:10s} ' + ' | '.join(row))
v, e = np.concatenate(allv), np.concatenate(alle)
print('ALL')
for lo, hi in BINS:
    m = (v >= lo) & (v < hi); tab = np.interp((lo + hi) / 2, EFF_V, EFF_S)
    if m.sum() >= 5:
        print(f'  v {lo:.1f}-{hi:.1f}: n {m.sum():4d}  eff p25 {np.percentile(e[m], 25):.3f} p50 {np.median(e[m]):.3f} p75 {np.percentile(e[m], 75):.3f} p90 {np.percentile(e[m], 90):.3f} | table {tab:.3f} | p50/table {np.median(e[m]) / tab:.2f}  a_lat p50 {np.median(v[m] ** 2 * np.tan(e[m]) / 0.33):.1f}')
