"""Read-only, episode-separated diagnostics of the Dec13 Model26 recording.

Receive-time differences are recorder observations. Map poses and scan-motion
fits are estimates, not measured wheel angles or independently surveyed poses.
No deployed policy, calibration, or original recording is modified.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist
import torch
import yaml

from analyze_lidar_trial_20261211 import raw_scan_contract
from localize_recorded_drive import Localizer, periodic_alignment, wrap

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent
NAME = 'drive_model26_reference_limit6_20261213_170519'
OUT = BASE / (NAME + '_analysis')
SETTINGS = BASE / (NAME + '_settings')
POLICY = ROOT / ('src/f1tenth/results/imitation/'
    '26_qualifying_reference_8mps_1080_270_4frames_realtest_20261208/'
    'sim2real/driving_policy.ts')
KST = timezone(timedelta(hours=9))
# Selected offline around the repeated left/right/left command sequence, not
# surveyed impact instants or a route controller's runtime region definitions.
VISITS = [
    (1, 'Attempt1: blocked', 190.9, 193.2, 191.8, 192.3),
    (2, 'Attempt2: blocked', 281.0, 283.3, 281.85, 282.4),
    (3, 'Attempt3: pass1', 343.9, 346.2, 345.0, 345.4),
    (3, 'Attempt3: pass2', 362.9, 365.2, 363.75, 364.2),
    (3, 'Attempt3: pass3', 382.0, 384.3, 382.85, 383.3),
]


def stats(x):
    x = np.asarray(x)
    x = x[np.isfinite(x)]
    if not len(x):
        return None
    return dict(n=len(x), minimum=float(x.min()), median=float(np.median(x)),
                p95=float(np.quantile(x, .95)), maximum=float(x.max()))


def blocks(mask):
    return np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1, 2)


def actual_params(folder, filename):
    return next(iter(yaml.safe_load((folder / filename).read_text()).values()))['ros__parameters']


def reference_route():
    map_yaml = ROOT / 'maps/qualifying_20261201/map.yaml'
    report = json.loads((map_yaml.parent / 'mapping_report.json').read_text())
    trajectory = map_yaml.parent / 'trajectory.csv'
    assert hashlib.sha256(trajectory.read_bytes()).hexdigest() == report['sha256']['trajectory.csv']
    ref = BASE / (report['source_bag'] + '_analysis')
    poses = np.load(ref / 'final_graph_poses.npy')
    graph = json.loads((ref / 'final_graph.json').read_text())
    closure = next(x for x in graph['anchor_matches'] if x['accepted'])
    route = poses[closure['a']:closure['b']].copy()
    route[:, 2] = np.unwrap(route[:, 2])
    s = np.r_[0., np.cumsum(np.linalg.norm(np.diff(route[:, :2], axis=0), axis=1))]
    length = s[-1] + np.linalg.norm(route[-1, :2] - route[0, :2])
    n = int(np.ceil(length / .12)); step = length / n; ss = np.arange(n) * step
    xy = np.c_[np.interp(ss, s, route[:, 0]), np.interp(ss, s, route[:, 1])]
    yaw = np.interp(ss, s, route[:, 2])
    features = np.c_[xy, .5*np.cos(yaw), .5*np.sin(yaw)]
    _, bins = cKDTree(features).query(np.c_[poses[:, :2], .5*np.cos(poses[:, 2]), .5*np.sin(poses[:, 2])])
    ref_sel = np.load(ref / 'icp_odometry.npz')['sel']
    with np.load(ref / 'extracted.npz') as f:
        ranges = f['ranges'][ref_sel]
    desc = np.log1p(np.clip(np.nan_to_num(ranges, nan=12., posinf=12.), .05, 12.))[:, ::8]
    return map_yaml, xy, yaw, ss, length, step, bins, desc


def localize_episodes(z, info, windows):
    """Each L/S episode has its own phase fit; never connect manual movements."""
    cache = OUT / 'episode_localization.npz'
    if cache.exists():
        return dict(np.load(cache))
    map_yaml, xy, yaw, ss, length, step, bins, ref_desc = reference_route()
    localizer = Localizer(map_yaml)
    motion = np.load(OUT / 'lidar_motion.npy')
    meta = info['scan_metadata']
    angle = meta['angle_min'] + np.arange(z['ranges'].shape[1])*meta['angle_increment']
    result = []
    for ep, (start, end) in enumerate(windows, 1):
        selected = np.flatnonzero((z['t'] >= start) & (z['t'] <= end))[::4]
        tt = z['t'][selected]
        desc = np.log1p(np.clip(np.nan_to_num(z['ranges'][selected], nan=12., posinf=12.), .05, 12.))[:, ::8]
        distance = cdist(desc, ref_desc, metric='cityblock') / desc.shape[1]
        cost = np.full((len(selected), len(xy)), 1.)
        for b in range(len(xy)):
            ids = np.flatnonzero(bins == b)
            if len(ids):
                cost[:, b] = distance[:, ids].min(1)
        cost = np.minimum.reduce([np.roll(cost, k, axis=1)+abs(k)*.002 for k in range(-2, 3)])
        mm = motion[(motion[:, 0] >= start) & (motion[:, 0] <= end)]
        speed = np.interp(tt, mm[:, 0], mm[:, 8])
        omega = np.interp(tt, mm[:, 0], mm[:, 9])
        phase = periodic_alignment(cost, speed, np.r_[.1, np.diff(tt)], step)
        for k, i in enumerate(selected):
            rr = z['ranges'][i]
            scan_dt = np.arange(len(rr))*meta['time_increment']-(len(rr)-1)*meta['time_increment']/2
            good = np.isfinite(rr) & (rr > .15) & (rr < 12.)
            x, y = rr*np.cos(angle)+.13, rr*np.sin(angle)
            a = omega[k]*scan_dt
            points = np.c_[np.cos(a)*x-np.sin(a)*y+speed[k]*scan_dt-.13,
                            np.sin(a)*x+np.cos(a)*y][good][::3]
            initial = np.array([*xy[phase[k]], yaw[phase[k]]])
            pose, q = localizer.refine(points, initial, bound=.8, yaw_bound=.6, prior_weight=.5)
            base = pose[:2]-.13*np.array([np.cos(pose[2]), np.sin(pose[2])])
            result.append([ep, i, tt[k], *base, pose[2], ss[phase[k]],
                           cost[k, phase[k]], q['median_error_m'], q['p90_error_m'],
                           q['within_20cm'], np.linalg.norm(pose[:2]-initial[:2])])
        print('Localized independent episode', ep, 'frames', len(selected), flush=True)
    result = dict(rows=np.asarray(result), route_xy=xy, route_yaw=yaw,
                  route_s=ss, route_length=np.asarray(length))
    np.savez_compressed(cache, **result)
    return result


def replay(z, windows):
    """Recorded scans and selected commands; no simulated replacement trajectory."""
    cache = OUT / 'recorded_policy_state.npz'
    if cache.exists():
        return dict(np.load(cache))
    torch.set_num_threads(1)
    extra = {'metadata.json': ''}
    model = torch.jit.load(str(POLICY), map_location='cpu', _extra_files=extra).eval()
    metadata = json.loads(extra['metadata.json'])
    assert hashlib.sha256(POLICY.read_bytes()).hexdigest() == (SETTINGS/'policy_sha256.txt').read_text().split()[0]
    with np.load(OUT/'observations.npz') as f:
        obs = f['obs']
    lookup = {int(h): i for i, h in enumerate(z['stamp'])}
    pr = z['_agent_prediction']; headers = z['_agent_prediction_headers']
    selected = {int(h): row[1:] for h, row in zip(z['_drive_headers'], z['_drive'])}
    commands, states, raw, aux, episode, indices = [], [], [], [], [], []
    with torch.inference_mode(), torch.jit.optimized_execution(False):
        for ep, (start, end) in enumerate(windows, 1):
            ids = np.flatnonzero((pr[:, 0] >= start) & (pr[:, 0] <= end))
            hidden = torch.zeros(1, 1, int(metadata['hidden_size']))
            history = []; previous = torch.tensor([[0., -1.]])
            last_header = None
            for k in ids:
                scan_i = lookup[int(headers[k])]
                history.append(obs[scan_i]); history = history[-4:]
                while len(history) < 4:
                    history.insert(0, history[0])
                dt = .025 if last_header is None else float(np.clip((int(headers[k])-last_header)/1e9, .001, .1))
                x = torch.from_numpy(np.concatenate(history)[None, :])
                action, hidden = model(x, hidden, previous, torch.tensor([[dt]]))
                targets, auxiliary = model.base.targets(x)
                commands.append(action[0].numpy()); states.append(hidden[0, 0].numpy())
                raw.append(targets[0].numpy()); aux.append(auxiliary[0].numpy())
                episode.append(ep); indices.append(scan_i)
                executed = selected.get(int(headers[k]), pr[k, 1:])
                previous = torch.tensor([[executed[0]/.48, executed[1]/4.-1.]], dtype=torch.float32)
                last_header = int(headers[k])
            print('Reconstructed recorded state for episode', ep, flush=True)
    result = dict(command=np.asarray(commands), hidden=np.asarray(states), raw=np.asarray(raw),
                  aux=np.asarray(aux), episode=np.asarray(episode), scan_ids=np.asarray(indices))
    np.savez_compressed(cache, **result)
    return result


def latency(z, start, end, topic='_agent_prediction'):
    lookup = {int(h): i for i, h in enumerate(z['stamp'])}
    a = z[topic]
    pairs = np.asarray([(i, lookup[int(h)]) for i, h in enumerate(z[topic+'_headers'])
                        if start <= a[i, 0] <= end and int(h) in lookup], dtype=int)
    ct = a[pairs[:, 0], 0]; si = pairs[:, 1]
    delay = (ct-z['t'][si])*1000
    newer = np.searchsorted(z['t'], ct, side='right')-1-si
    return dict(matched=len(pairs), receive_difference_ms=stats(delay),
                over_50ms=int(np.sum(delay > 50)), over_100ms=int(np.sum(delay > 100)),
                negative_receive_differences=int(np.sum(delay < 0)), newer_scans=stats(newer)), (ct, delay)


def proximity(z, info):
    rr = z['ranges']; meta = info['scan_metadata']
    angles = meta['angle_min']+np.arange(rr.shape[1])*meta['angle_increment']
    valid = np.isfinite(rr) & (rr >= meta['range_min']) & (rr <= meta['range_max'])
    r = np.where(valid, rr, 30.)
    front = np.quantile(r[:, abs(angles) < np.deg2rad(10)], .1, axis=1)
    # Body-centered assumed footprint from previous project analyses.
    xx = r*np.cos(angles)+.13; yy = r*np.sin(angles)
    dx = abs(xx)-.285; dy = abs(yy)-.145
    gap = np.hypot(np.maximum(dx, 0), np.maximum(dy, 0))+np.minimum(np.maximum(dx, dy), 0)
    use = valid & (r > .05) & (r < 12.) & (xx > .13) & (yy < 0) & (yy > -.8)
    right_front_gap = np.min(np.where(use, gap, 30.), axis=1)
    return dict(front=front, right_front_body_proxy=right_front_gap,
                invalid_front90_fraction=(~valid[:, abs(angles) < np.pi/4]).mean(1))


def inspect_visits(z, info, replayed, proximity_data):
    pr = z['_agent_prediction']; motion = np.load(OUT/'lidar_motion.npy')
    result = []
    for ep, label, start, end, lo, hi in VISITS:
        kk = np.flatnonzero((pr[:, 0] >= lo) & (pr[:, 0] <= hi))
        worst = kk[np.argmin(pr[kk, 1])]
        negative = next((a, b) for a, b in blocks(pr[:, 1] < 0) if a <= worst < b)
        a, b = negative; onset = pr[a, 0]
        si = replayed['scan_ids'][worst]
        selected = (pr[:, 0] >= start) & (pr[:, 0] <= end)
        scans = np.flatnonzero((z['t'] >= start) & (z['t'] <= end))
        closest = scans[np.argmin(proximity_data['front'][scans])]
        omega = motion[(motion[:, 0] >= onset-.1) & (motion[:, 0] <= onset+.5)]
        c = z['core'][(z['core'][:, 0] >= onset) & (z['core'][:, 0] <= pr[b-1, 0])]
        points = replayed['aux'][worst, :14].reshape(7, 2)*5.
        path_steer = np.arctan(.7*points[:, 1]/np.maximum(.04, (points*points).sum(1)))*1.12
        result.append(dict(attempt=ep, label=label,
            diagnostic_window_bag_s=[start, end],
            reverse_onset_bag_s=float(onset), reverse_end_bag_s=float(pr[b-1, 0]),
            reverse_duration_s=float(pr[b, 0]-onset),
            minimum_steering_rad=float(pr[worst, 1]), minimum_steering_bag_s=float(pr[worst, 0]),
            neural_target_at_minimum_rad=float(np.clip(replayed['raw'][worst, 0]*1.12, -.48, .48)),
            auxiliary_path_pursuit_equivalent_rad=path_steer[2:5].tolist(),
            auxiliary_path_points_m=points[2:5].tolist(),
            auxiliary_path_note='Another learned output head, not measured correct path or an independent ground-truth expert.',
            corridor_blend_gate_maximum=float(replayed['hidden'][selected, 51].max()),
            speed_boost_gate_maximum=float(replayed['hidden'][selected, 54].max()),
            corridor_blend_gate_during_reverse_maximum=float(replayed['hidden'][a:b, 51].max()),
            speed_boost_gate_during_reverse_maximum=float(replayed['hidden'][a:b, 54].max()),
            reconstructed_acceleration_limit_min_max_mps2=[
                float((3+3*replayed['hidden'][selected, 54]).min()),
                float((3+3*replayed['hidden'][selected, 54]).max())],
            reverse_wheel_speed_proxy_mps=stats(c[:, 8]/3350),
            scan_receive_to_prediction_at_minimum_ms=float((pr[worst, 0]-z['t'][si])*1000),
            minimum_local_scan_yaw_rate_radps=float(omega[:, 9].min()),
            nearest_front_bag_s=float(z['t'][closest]),
            nearest_front_kst=datetime.fromtimestamp(info['start_unix_ns']/1e9+z['t'][closest], KST).isoformat(),
            minimum_front_range_p10_m=float(proximity_data['front'][closest]),
            minimum_right_front_body_gap_proxy_m=float(proximity_data['right_front_body_proxy'][scans].min()),
            minimum_front_scan_index=int(closest)))
    return result


def figures(z, info, p, replayed, report):
    folder = ROOT/'reports/figures'
    pr = z['_agent_prediction']; c = z['core']; t = z['t']
    motion = np.load(OUT/'lidar_motion.npy')
    colors = ['#b83737', '#dc8632', '#207c55', '#4177bd', '#8766a8']
    fig, axes = plt.subplots(5, 1, figsize=(13, 13), sharex=True, constrained_layout=True)
    for event, color in zip(report['corner_command_comparisons'], colors):
        onset = event['reverse_onset_bag_s']; lo, hi = event['diagnostic_window_bag_s']
        mask = (pr[:, 0] >= lo) & (pr[:, 0] <= hi)
        sm = (t >= lo) & (t <= hi)
        mm = (motion[:, 0] >= lo) & (motion[:, 0] <= hi)
        cm = (c[:, 0] >= lo) & (c[:, 0] <= hi)
        label = event['label']
        axes[0].plot(pr[mask, 0]-onset, pr[mask, 1], color=color, label=label)
        axes[1].plot(motion[mm, 0]-onset, motion[mm, 9], color=color)
        axes[2].plot(c[cm, 0]-onset, c[cm, 8]/3350, color=color)
        axes[3].plot(t[sm]-onset, p['front'][sm], color=color)
        axes[4].plot(pr[mask, 0]-onset, 3+3*replayed['hidden'][mask, 54], color=color)
    axes[0].axhline(0, color='gray', lw=.7)
    axes[0].set(ylabel='Steering command (rad)', ylim=(-.55, .55),
                title='Positive = left; negative = right. All five visits reverse briefly during the J-turn.')
    axes[0].legend(ncol=3, fontsize=9)
    axes[1].axhline(0, color='gray', lw=.7)
    axes[1].set(ylabel='Local scan yaw rate (rad/s)',
                title='Short-time ICP estimate: actual scan rotation briefly follows the rightward command')
    axes[2].set(ylabel='ERPM /3350 (m/s)',
                title='Calibrated wheel-speed proxy; not independent ground speed')
    axes[3].axhline(.3, color='gray', ls='--', lw=.8)
    axes[3].set(ylabel='Front +/-10deg p10 (m)', ylim=(0, 2.),
                title='The strongest initial reversals are followed by blocked right-front approaches')
    axes[4].set(ylabel='Replayed acceleration limit', ylim=(2.8, 6.2),
                xlabel='Seconds relative to rightward-command onset',
                title='Bound=3m/s² during the reversal; successful exit subsequently unlocks straight acceleration')
    for ax in axes:
        ax.axvline(0, color='gray', ls=':', lw=.8)
        ax.grid(alpha=.2); ax.set_xlim(-.65, 1.3)
    fig.suptitle('Model26 cap6, Dec13: repeated J-turn command and response pattern\n'
                 'Recorded signals and offline estimates; aligned by command onset, not by ground-truth pose', fontsize=13)
    fig.savefig(folder/'model26_repeated_contacts_20261213.png', dpi=155)
    plt.close(fig)

    fig, axes = plt.subplots(1, 5, figsize=(17, 5), sharex=True, sharey=True, constrained_layout=True)
    angles = info['scan_metadata']['angle_min']+np.arange(z['ranges'].shape[1])*info['scan_metadata']['angle_increment']
    for ax, event, color in zip(axes, report['corner_command_comparisons'], colors):
        i = event['minimum_front_scan_index']; rr = z['ranges'][i]
        good = np.isfinite(rr) & (rr > .02) & (rr < 8.)
        xx = rr*np.cos(angles)+.13; yy = rr*np.sin(angles)
        ax.scatter(-yy[good], xx[good], s=5, color=color)
        ax.add_patch(Rectangle((-.145, -.285), .29, .57, ec='#263238', fc='#ced9dd', alpha=.7))
        ax.plot(0, .13, 'k+', ms=7)
        ax.annotate('', xy=(0, .9), xytext=(0, .35), arrowprops=dict(arrowstyle='->', color='#263238'))
        ax.set(title=event['label']+'\nfront p10=%.2fm' % event['minimum_front_range_p10_m'],
               xlabel='Right (m)', xlim=(-1.2, 1.2), ylim=(-.5, 2.3), aspect='equal')
        ax.grid(alpha=.2)
    axes[0].set_ylabel('Forward (m)')
    fig.suptitle('Raw LiDAR snapshots at each diagnostic window\'s nearest front approach\n'
                 'Assumed .57x.29m body and .13m laser offset; points inside the rectangle do not independently prove impact')
    fig.savefig(folder/'model26_repeated_contacts_scans_20261213.png', dpi=155)
    plt.close(fig)

    fig, axes = plt.subplots(3, 1, figsize=(12, 8), constrained_layout=True)
    for attempt, color in zip(report['attempts'], colors):
        start = attempt['start_bag_s']; end = attempt['end_bag_s']
        _, (ct, delays) = latency(z, start, end)
        mask = (pr[:, 0] >= start) & (pr[:, 0] <= end)
        sm = (t >= start) & (t <= end)
        label = 'Attempt%d' % attempt['attempt']
        axes[0].plot(ct-start, delays, color=color, lw=.7, label=label)
        axes[1].plot(pr[mask, 0]-start, pr[mask, 1], color=color, lw=.7, label=label)
        axes[2].plot(t[sm]-start, p['front'][sm], color=color, lw=.7, label=label)
    axes[0].axhline(25, color='gray', ls='--', label='25ms input period')
    axes[0].set(ylabel='Receive difference (ms)', ylim=(-5, 85),
                title='No sustained return of the earlier136ms recording delay')
    axes[1].set(ylabel='Steering (rad)')
    axes[2].set(ylabel='Front p10 (m)', ylim=(0, 6), xlabel='Seconds since each attempt\'s first prediction')
    for ax in axes:
        ax.grid(alpha=.2); ax.legend(loc='upper right', fontsize=9)
    fig.suptitle('Separate L/S attempts; manual movements between them are excluded')
    fig.savefig(folder/'model26_repeated_contacts_latency_20261213.png', dpi=155)
    plt.close(fig)


def main():
    z = dict(np.load(OUT/'extracted.npz'))
    info = json.loads((OUT/'extraction.json').read_text())
    summary = json.loads((OUT/'summary.json').read_text())
    windows = summary['active_prediction_windows_bag_s']
    assert len(windows) == 3
    assert np.all(np.diff(z['stamp']) > 0)
    loc = localize_episodes(z, info, windows)
    replayed = replay(z, windows)
    p = proximity(z, info)
    np.savez_compressed(OUT/'proximity.npz', **p)
    report = dict(created_at=datetime.now(KST).isoformat(), source_bag=NAME,
        source_database_sha256=info['database_sha256'], start_kst=summary['start_kst'],
        duration_s=info['duration_s'], user_observation={
            'first_two_contacts': 'right front corner before longest straight',
            'manual_repositioning_between_attempts': True,
            'third_attempt': 'barely passed, later light contact, then manual S stop'},
        policy_sha256=(SETTINGS/'policy_sha256.txt').read_text().split()[0],
        git_commit=(SETTINGS/'git_commit.txt').read_text().strip(),
        agent_parameters=actual_params(SETTINGS, 'agent_node.actual.yaml'),
        calibration=actual_params(SETTINGS, 'ackermann_to_vesc.actual.yaml'),
        power_snapshot_file='model26_state_20261213_171824.txt',
        power_snapshot_is_after_driving=True,
        scan_contract=raw_scan_contract(BASE/NAME),
        scan_header_interval_ms=stats(np.diff(z['stamp'])/1e6),
        raw_overrange_values=np.unique(z['ranges'][z['ranges'] > info['scan_metadata']['range_max']]).tolist(),
        raw_nonfinite_values=int(np.sum(~np.isfinite(z['ranges']))),
        faults_all=summary['faults_all'], command_chain=summary['exact_header_matches'],
        conversion_fits=summary['conversion_fits'], controls=info['controls'],
        warnings_and_errors=[r for r in info['logs'] if r['level'] >= 30],
        attempts=[], target_corner_visits=[],
        replay=dict(uses='recorded scans and actual selected-command feedback; source header delta approximates unrecorded monotonic callback delta',
            steering_abs_error_rad=stats(abs(replayed['command'][:, 0]-z['_agent_prediction'][:, 1])),
            speed_abs_error_mps=stats(abs(replayed['command'][:, 1]-z['_agent_prediction'][:, 2]))),
        limitations=[
            'Impact times are not instrumented; proximity times are diagnostic markers, not independently verified impacts.',
            'Bag receive differences include recorder/DDS scheduling and are not GPU-only or sensor-to-wheel delay.',
            'Map localization is offline, reference-constrained and approximate; walls have moved since map creation.',
            'Each L/S episode is localized separately. Manual movement between episodes is excluded.',
            'ERPM/3350 is a calibrated wheel-speed proxy; slip and post-contact spinning can invalidate ground-speed interpretation.',
            'LiDAR motion and equivalent steering use short-time ICP, assumed .35m wheelbase and no measured wheel angle.',
            'Right-front body gap assumes .57x.29m rectangle and .13m laser offset; zero/negative values do not prove contact.',
            'Replayed controller gates are estimates; there was no live gate telemetry for this Model26 recording.',
            'Frozen recorded-input replay cannot establish the physical result of a changed controller.',
            'No model, live controller or calibration is changed by this diagnostic script.'])
    for ep, (start, end) in enumerate(windows, 1):
        ls, curve = latency(z, start, end)
        scanmask = (z['t'] >= start) & (z['t'] <= end)
        c = z['core'][(z['core'][:, 0] >= start) & (z['core'][:, 0] <= end)]
        severe = []
        for lo, hi in blocks(scanmask & (p['front'] < .3)):
            if z['t'][hi-1]-z['t'][lo] >= .075:
                severe.append([float(z['t'][lo]), float(z['t'][hi-1])])
        report['attempts'].append(dict(attempt=ep, start_bag_s=start, end_bag_s=end,
            start_kst=datetime.fromtimestamp(info['start_unix_ns']/1e9+start, KST).isoformat(),
            duration_s=end-start, scan_to_prediction=ls,
            scan_to_mux=latency(z, start, end, '_ackermann_cmd')[0],
            severe_front_proximity_intervals=severe,
            wheel_speed_proxy_mps=stats(c[:, 8]/3350), motor_current_a=stats(c[:, 3]),
            invalid_front90_fraction=stats(p['invalid_front90_fraction'][scanmask])))
        # Persistent closeness in the first two episodes is consistent with
        # the user's blocked-car account, but is not an impact timestamp.
        sustained = [s for s in severe if s[1]-s[0] > 1.]
        if sustained:
            marker = sustained[0][0]
            post = c[c[:, 0] >= marker+.6]
            drive = z['_drive']
            dc = drive[(drive[:, 0] >= marker+.6) & (drive[:, 0] <= end)]
            report['attempts'][-1]['after_sustained_front_proximity'] = dict(
                marker_bag_s=marker, note='Proximity marker; not an instrumented impact instant.',
                motor_current_a=stats(post[:, 3]), wheel_speed_proxy_mps=stats(post[:, 8]/3350),
                selected_speed_command_mps=stats(dc[:, 2]))
    report['corner_command_comparisons'] = inspect_visits(z, info, replayed, p)
    rows = loc['rows']
    # Offline map envelope labels the upper-right J bend, never controls a car.
    in_corner = (rows[:, 3] > 16.) & (rows[:, 4] > -1.9) & (rows[:, 4] < 1.4)
    for lo, hi in blocks(in_corner):
        if hi-lo < 6:
            continue
        ep = int(rows[lo, 0]); subset = rows[lo:hi]
        ids = subset[:, 1].astype(int)
        closest = ids[np.argmin(p['front'][ids])]
        report['target_corner_visits'].append(dict(attempt=ep,
            start_bag_s=float(subset[0, 2]), end_bag_s=float(subset[-1, 2]),
            closest_front_bag_s=float(z['t'][closest]),
            min_front_p10_m=float(p['front'][closest]),
            min_right_front_body_gap_proxy_m=float(p['right_front_body_proxy'][ids].min()),
            median_scan_map_error_m=float(np.median(subset[:, 8]))))
    report['map_localization_quality'] = dict(
        note='First two episodes align ambiguously to the lower-right bend in the old map. '
             'Their absolute poses are rejected for causal comparison. The repeated-corner '
             'comparison uses raw scans/commands and the user account. Only episode3 '
             'J-turn visits are recognizable in this offline map alignment.',
        episode_median_endpoint_error_m={str(ep):float(np.median(rows[rows[:,0] == ep,8]))
                                         for ep in (1,2,3)},
        absolute_trajectory_validated=False)
    historical = json.loads((ROOT/'reports/model24_power_recovery_20261211.json').read_text())
    report['historical_prediction_latency_ms'] = {
        key:r['scan_receive_to_command']['_agent_prediction']['receive_difference_ms']
        for key,r in historical['runs'].items()}
    report['findings'] = [
        'All three attempts have median recorded scan-to-prediction delay around12-13ms; '
        'the old sustained136ms delay did not recur.',
        'The first two blocked attempts reach rightward steering -0.48rad in the left-hand '
        'J-turn sequence. The first pass of attempt3 reaches about-0.31rad and leaves more room.',
        'The negative target already exists in the frozen CNN action head. The reconstructed '
        'corridor blend and straight speed boost are both0 during all five reversals. '
        'The clear pass later activates corridor/acceleration control after the exit.',
        'At the strongest negative commands, the same CNN\'s auxiliary path points remain '
        'left-bending: point-pursuit-equivalent angles are positive. This learned-head '
        'disagreement provides a candidate consistency check, not a ground-truth safe action.',
        'Short-time scan registration shows rightward yaw following the reverse command, before '
        'rapid right-front closure. This supports premature/strong steering reversal plus actuator '
        'response as the leading mechanism, not a proven exact servo calibration fault.',
        'VESC faults remain0 and the recorded output chain agrees. Near30A after the car is '
        'blocked is a consequence consistent with continuing forward torque, not evidence that '
        'an overcurrent trip caused the original contact.',
        'Front clearance does not independently override the neural speed request in this policy. '
        'The computed safe_speed is used to increase speed with relu(safe_speed-speed), not as '
        'an upper bound. This explains continuing commands after entering an unfamiliar blocked state.',
        'The recording does not identify whether changed walls, entry pose, tire/servo response '
        'or their combination initially pushed the policy beyond its corner clearance margin.']
    report['next_steps'] = [
        'Retain Model26 unchanged as the reference; do not raise speed or acceleration as a response to this failure.',
        'Use the five same-corner windows to evaluate a J-turn-only recovery rule that prevents '
        'premature strong rightward release while preserving necessary exit countersteer.',
        'Gate the rule by local path/wall geometry, predicted swept footprint and approach direction; '
        'do not apply a global steering clamp or assume maximum left steering is always correct.',
        'Pair any steering candidate with a near-wall speed ceiling or stop condition that can '
        'reduce speed, rather than only an acceleration boost.',
        'Use fixed-record replay to check scope and command continuity, then response-simulator '
        'closed-loop forks with entry pose, wall displacement and actuator variations. Replays '
        'alone cannot establish collision-free behavior.',
        'On Jetson, compare actual runtime throughput again before any new physical trial; '
        'do not weaken the timing check to accommodate an expensive safety correction.']
    dest = ROOT/'reports/model26_repeated_contacts_20261213.json'
    dest.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)+'\n')
    figures(z, info, p, replayed, report)
    readable_report(report)
    print(json.dumps(dict(report=str(dest), attempts=report['attempts'], visits=report['target_corner_visits'],
                          corners=report['corner_command_comparisons'], replay=report['replay']), indent=2), flush=True)


def readable_report(report):
    lines = [
        '모델26 반복 우측 앞 모서리 접촉 분석 — 2026-12-13',
        '',
        '분석 대상: '+NAME,
        '원본 DB SHA256: '+report['source_database_sha256'],
        '기록 시작: '+report['start_kst']+' / 총 %.2f초' % report['duration_s'],
        '작업 범위: 원본 읽기 및 분석 파일 생성. 모델·캘리브레이션·주행 코드 변경 없음.',
        '',
        '1. 결론',
        '이번 충돌의 우선 단서는 계산 지연이 아니라 J턴 도중의 강한 반대 조향이다.',
        '좌회전 → 우측 반대 조향 → 다시 좌측 최대 조향이라는 공통 패턴이 나타났다.',
        '첫 두 번은 우측 -0.48rad까지 명령하고 벽 앞에 막혔다. 세 번째 시도의 첫 통과는',
        '우측 반전이 -0.306rad로 작고 짧았으며 정면 거리도 더 남았다.',
        '짧은 구간의 라이다 정합에서도 우측 회전이 추정된 뒤 우측 앞 벽 거리가 급감한다.',
        '따라서 코너 탈출 전의 큰 반대 조향과 차량 응답이 겹친 것이 유력한 발생 과정이다.',
        '벽 이동, 진입 자세, 타이어·서보 상태 중 어떤 변화가 최초 원인인지는 확정할 수 없다.',
        '',
        '2. 계산 지연 재발 여부 (동일 원본 스캔 헤더끼리 비교)',
        '아래 값은 기록기 수신 시각 차이이며 GPU 순수 계산시간이나 센서→바퀴 지연이 아니다.',
    ]
    for a in report['attempts']:
        s = a['scan_to_prediction']['receive_difference_ms']
        lines.append('시도%d: 중앙값 %.2fms / p95 %.2fms / 최대 %.2fms / 100ms 초과 %d건' % (
            a['attempt'], s['median'], s['p95'], s['maximum'], a['scan_to_prediction']['over_100ms']))
    lines += [
        '기존 12/11 실패 기록 중앙값 약135.8ms와 달리 이번에는 지속적인 밀림이 없다.',
        '시도3의 최대71.3ms는 기록352.009초 부근으로, 비교한 J턴 접촉 근접 시점과 다르다.',
        '서로 다른 토픽의 기록 순서 차이로 -0.56ms 수준의 음수도 소수 발생하므로 물리적',
        '계산시간으로 해석하면 안 된다. 시도1·2에는50ms 초과 지연도 없다.',
        '',
        '3. 같은 코너의 다섯 통과/접근 구간 비교',
        '정면 거리는 센서 정면±10도 유효 거리의10분위수이며 범퍼와 벽 사이 간격이 아니다.',
    ]
    for v in report['corner_command_comparisons']:
        lines.append('%s: 우측 최소 %.3frad / 반전 약%.3f초 / 반전 중 ERPM속도 중앙값 %.2fm/s / 정면 최소 %.3fm' % (
            v['label'], v['minimum_steering_rad'], v['reverse_duration_s'],
            v['reverse_wheel_speed_proxy_mps']['median'], v['minimum_front_range_p10_m']))
        lines.append('  최소 정면 거리 시각 %s; 반대 조향 시작 bag %.3f초' % (
            v['nearest_front_kst'], v['reverse_onset_bag_s']))
    lines += [
        '시도3의 뒤 두 번도 벽에 매우 가까웠다. 접촉 횟수·접촉 시각을 라이다만으로 단정하지 않는다.',
        '사용자는 첫 두 번 우측 앞 모서리 접촉, S 이후 수동 위치/방향 변경, 마지막 직접 S 정지를 보고했다.',
        '세 L/S 주행 사이 수동 이동은 모든 주행 비교에서 제외했다.',
        '',
        '4. 어느 제어에서 나온 조향인가?',
        '고정된 모델과 입력을 재실행하고 실제 최종 명령을 이전 명령으로 피드백했다.',
        '실제 콜백의 monotonic 시각은 미기록이므로 스캔 헤더 간격으로 근사했다.',
        '재현 조향 오차 중앙값 %.7frad / p95 %.7frad.' % (
            report['replay']['steering_abs_error_rad']['median'], report['replay']['steering_abs_error_rad']['p95']),
        '다섯 반대 조향 구간에서 직선 보정 혼합과 가속 부스트는 모두0이었다.',
        '이때 내부 가감속 한도는3/6m/s²이다. 세 번째 시도의 첫 통과 후 직선에 들어가면',
        '가속 한도가 다시3→6으로 올라가는 것은 정상적인 출구 해제 동작이다.',
        '따라서 이번 반대 조향을 직선 가속6 설정이 코너에서 켜져 생긴 현상으로 보기는 어렵다.',
        '우측 조향은 신경망 직접 조향 출력에서 나왔다. 동시에 같은 신경망의 별도 경로 예측',
        '출력은 좌측으로 휘는 점들을 내놓아 조향 출력과 방향이 불일치했다.',
        '예: 시도1 우측최대 시점에 경로점 추종 환산 각도는 '+
            ', '.join('%+.3f' % x for x in report['corner_command_comparisons'][0]['auxiliary_path_pursuit_equivalent_rad'])+'rad.',
        '예측 경로 또한 학습된 출력이므로 정답 궤적이라는 보장은 없다. 이 불일치를 후보 보정의',
        '검사 신호로 활용할 수 있으나, 반대 조향을 무조건 없애면 된다는 뜻은 아니다.',
        '',
        '5. 라이다·모터·명령 변환',
        '스캔 형식은1081개, frame=laser, 약40Hz이며 모든 기록의 형식이 일정하다.',
        '원시65.533m 초과범위 반환은 이전 정상 기록에도 있었다. 이번 기록만으로 센서 고장을 확정할 수 없다.',
        'VESC fault_code는 전체17369개 기록에서0이다. 명령→mux 간 조향·속도 차이는0이다.',
        '실제 캘리브레이션은3350 /0 /1 /.512이며, 기록된 서보 변환도 동일하다.',
        '첫 두 번 벽 앞에 막힌 뒤에도 속도 명령 중앙값은 각각약4.14와3.97m/s,',
        '모터 전류 중앙값은 약30A였다. 실제 지상 속도는 이 ERPM 값으로 알 수 없다.',
        '이 전류 상승은 충돌 후에도 전진을 요구한 결과와 부합한다. 전류 보호 차단이 최초 충돌',
        '원인이었다는 증거는 아니다. fault0이 전류 제한 미작동까지 보증하지는 않는다.',
        '코드의 safe_speed는 속도를 낮추는 상한이 아니라 속도를 올리는 부스트에만 사용된다.',
        '따라서 벽 가까이에 갔다고 별도 거리 기반 비상 정지가 자동 실행되는 구조가 아니다.',
        '',
        '6. 우선 수정할 방향 (이번 분석에서는 적용하지 않음)',
        '모델26 원본과3350 캘리브레이션, 기본3/6은 보존한다.',
        'J턴 접근/탈출 구간에 한정해 조향 출력과 예측 경로·벽 방향·차체 예상 궤적을 대조하고,',
        '탈출 전에 강한 우측 반대 조향이 나오는 것을 제한하는 후보를 만든다.',
        '필요한 탈출 반대 조향까지 막는 전역 클램프나 항상 좌측 최대를 주는 방식은 피한다.',
        '정면/우측 앞 차체의 예상 벽 간격이 부족하면 속도를 실제로 낮출 수 있는 상한도 함께 검토한다.',
        '기록 재생은 적용 구간과 명령 연속성 검사용이다. 바뀐 궤적의 무충돌을 검증하지 못한다.',
        '실차 유사 응답 시뮬레이터에서 해당 코너의 진입 위치·각도·벽 이동·서보 응답 변동을 넣은',
        '닫힌 고리 시험과 Jetson 계산시간 검사를 통과시킨 뒤 실차에서 비교한다.',
        '',
        '7. 위치 추정과 기타 한계',
        '첫 두 시도는 옛 지도에서 아래쪽 비슷한 코너로 잘못 맞춰지는 모호성이 있어 절대 위치를',
        '원인 판단에 사용하지 않았다. 신뢰할 수 없는 지도 궤적을 사실처럼 제시하지 않는다.',
        '차체 간격은가정한 .57x.29m 직사각형 및라이다 오프셋 .13m 기준의 참고값이다.',
        '스캔 정합 기반 회전 추정은 실제 앞바퀴 조향각·IMU 측정이 아니다.',
        '전원 상태 파일은17:18:24에 얻은 주행 후 상태이며 실시간 부하/온도 추적이 아니다.',
        '',
        '관련 그림: reports/figures/model26_repeated_contacts_20261213.png',
        '라이다 단면: reports/figures/model26_repeated_contacts_scans_20261213.png',
        '지연 전체: reports/figures/model26_repeated_contacts_latency_20261213.png',
        '수치 보고서: reports/model26_repeated_contacts_20261213.json',
        '재현 명령: OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 '
        '/home/jiwon/venv/torch210/bin/python tools/analyze_model26_contacts_20261213.py',
    ]
    (ROOT/'reports/model26_repeated_contacts_20261213.txt').write_text('\n'.join(lines)+'\n')


if __name__ == '__main__':
    main()
