"""Open-loop replay (laptop, no vehicle): our recorded /scan and /odom into the external U19-P6 CarDriver (LiDAR-only).
Compares U19's steering and target speed with what our model sent. usage: u19_replay.py PACKAGE_DIR BAG [V_LIMIT]"""
import sys, os, time, numpy as np
pkg, bag = sys.argv[1], sys.argv[2]; vlim = float(sys.argv[3]) if len(sys.argv) > 3 else None
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(here, '../../../tools')); import field_contact_check as F
sys.path.insert(0, os.path.join(pkg, 'src/f1tenth')); from racing.car_driver import CarDriver
d = F.load(os.path.expanduser('~/projects/') + bag); z = d['scan_t'][0]; st = d['scan_t'] - z; dt_ = d['drive_t'] - z
drv = CarDriver('', os.path.join(pkg, 'src/f1tenth/runs/final_1217/ppo_u19/U19/policy.npz'), obs_mode='lidar', v_limit=vlim, erpm_per_mps=2950., cmd_erpm_gain=3350.)
print('scan beams', d['scan'].shape[1], 'amin %.4f inc %.6f -> last %.4f rad' % (d['amin'], d['inc'], d['amin'] + d['inc'] * (d['scan'].shape[1] - 1)))
go = dt_[np.argmax(d['drive'][:, 1] > 0.05)]; S, V, C, R, M = [], [], [], [], []
for i, t in enumerate(st):
    if not drv.enabled and t >= go: drv.set_enabled(True)
    drv.on_core(t, float(np.interp(t, d['odom_t'] - z, d['odom_v'])) * 3350.)
    t0 = time.perf_counter(); s, c = drv.on_scan(t, d['scan'][i], d['amin'], d['inc']); M.append(time.perf_counter() - t0)
    S.append(s); C.append(c); V.append(drv.last['v_target']); R.append(float(np.interp(t, dt_, d['drive'][:, 0])))
S, V, C, R, M = map(np.array, (S, V, C, R, M)); on = st >= go + 1.0; mov = on & (np.interp(st, d['odom_t'] - z, d['odom_v']) > 1.0)
print('frames', len(st), 'moving', int(mov.sum()), '| compute ms mean %.2f p95 %.2f max %.2f' % (1e3 * M.mean(), 1e3 * np.percentile(M, 95), 1e3 * M.max()))
print('U19 steer range %.3f..%.3f, ours %.3f..%.3f; corr %.2f; same sign when |ours|>0.15: %.0f%%' % (S[mov].min(), S[mov].max(), R[mov].min(), R[mov].max(), np.corrcoef(S[mov], R[mov])[0, 1], 100 * np.mean(np.sign(S[mov & (abs(R) > .15)]) == np.sign(R[mov & (abs(R) > .15)]))))
print('U19 real target m/s: p5 %.2f p50 %.2f p95 %.2f max %.2f | command p50 %.2f max %.2f | nonfinite %d' % (*np.percentile(V[mov], [5, 50, 95]), V[mov].max(), np.median(C[mov]), C[mov].max(), int((~np.isfinite(S) | ~np.isfinite(C)).sum())))
print('before start (disabled): steer max |%.3f|, command max %.3f' % (abs(S[~(st >= go)]).max() if (~(st >= go)).any() else 0, C[~(st >= go)].max() if (~(st >= go)).any() else 0))
