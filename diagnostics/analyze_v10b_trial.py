#!/usr/bin/env python3
"""Read-only, ROS-free v10b field recording diagnostics. No policy changes."""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'ros2_ws/src/f1tenth/tools/mapping'))
import bagdec


def stats(values):
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if not len(values):
        return None
    return dict(n=len(values), minimum=float(values.min()), median=float(np.median(values)),
                p95=float(np.percentile(values, 95)), maximum=float(values.max()), mean=float(values.mean()))


def header_ns(data):
    reader = bagdec.R(data)
    return reader.i32()*10**9+reader.u32()


def load(bag):
    databases = sorted(bag.glob('*.db3'))
    if len(databases) != 1:
        raise ValueError('This diagnostic requires exactly one SQLite recording file')
    db = databases[0]
    con = sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True)
    start, end = con.execute('select min(timestamp),max(timestamp) from messages').fetchone()
    topics = {i: (name, typ) for i, name, typ in con.execute('select id,name,type from topics')}
    counts, rows, scans, errors = Counter(), {}, [], []
    scan_metadata = None
    for tid, timestamp, data in con.execute('select topic_id,timestamp,data from messages order by timestamp,id'):
        name, typ = topics[tid]
        counts[name] += 1
        t = (timestamp-start)/1e9
        try:
            if typ == 'std_msgs/msg/String':
                value = json.loads(bagdec.string(data))
            elif name == '/external_trial/armed':
                value = bool(bagdec.R(data).u8())
            elif name == '/scan':
                reader = bagdec.R(data)
                stamp, frame = reader.hdr()
                names = ('angle_min', 'angle_max', 'angle_increment', 'time_increment',
                         'scan_time', 'range_min', 'range_max')
                scan_metadata = dict(zip(names, [reader.f32() for _ in names]))
                scan_metadata['frame_id'] = frame
                ranges = np.asarray(reader.f32arr(), dtype=np.float32)
                scans.append((t, header_ns(data), ranges))
                continue
            elif typ in bagdec.DEC:
                value = bagdec.DEC[typ](data)
                if isinstance(value, dict) and 'stamp' in value:
                    value['header_ns'] = header_ns(data)
            else:
                continue
            rows.setdefault(name, []).append(dict(t=t, value=value))
        except Exception as exc:
            errors.append(dict(t=t, topic=name, error=str(exc)))
    con.close()
    if errors:
        raise ValueError('Failed to decode recorded messages: '+repr(errors[:5]))
    metadata = dict(bag=bag.name, database=db.name, database_sha256=hashlib.sha256(db.read_bytes()).hexdigest(),
                    start_unix_ns=start, duration_s=(end-start)/1e9, topic_counts=dict(counts),
                    scan_metadata=scan_metadata, decode_errors=errors)
    return rows, scans, metadata


def inside(times, windows):
    result = np.zeros(len(times), dtype=bool)
    for a, b in windows:
        result |= (times >= a) & (times < b)
    return result


def icp_module(output):
    # Reuse the existing project point-to-line registration, with all derived
    # output kept beside this analysis. It neither loads nor edits a policy.
    path = ROOT.parent/'Autonomous-Driving-2026-team2/maps/qualifying_20261201/scripts/pose_graph.py'
    os.environ['F1_MAPPING_WORKDIR'] = str(output)
    spec = importlib.util.spec_from_file_location('v10b_diagnostic_pair_icp', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def analyze(rows, scans, meta, settings, output):
    candidates = rows['/external_trial/candidate']
    status = rows['/external_trial/status']
    core = rows['/sensors/core']
    ct = np.asarray([r['t'] for r in candidates])
    cp = [r['value'] for r in candidates]
    st = np.asarray([r['t'] for r in status])
    co = np.asarray([r['t'] for r in core])
    tt = np.asarray([r[0] for r in scans])
    header = np.asarray([r[1] for r in scans], dtype=np.int64)
    ranges = np.asarray([r[2] for r in scans])
    field = lambda k: np.asarray([p[k] for p in cp])
    scan_meta = meta['scan_metadata']
    angles = scan_meta['angle_min']+np.arange(ranges.shape[1])*scan_meta['angle_increment']
    valid = np.isfinite(ranges) & (ranges >= scan_meta['range_min']) & (ranges <= scan_meta['range_max'])
    rr = np.where(valid, ranges, 30.)
    front = np.percentile(rr[:, abs(angles) < np.deg2rad(10)], 10, axis=1)
    steering = np.asarray([[r['t'], r['value']['steer'], r['value']['speed']] for r in rows['/drive']])
    core_speed = np.asarray([r['value']['speed']/3350. for r in core])
    core_current = np.asarray([r['value']['current_motor'] for r in core])
    active, transitions = None, []
    windows = []
    last = False
    for r in rows['/external_trial/armed']:
        if r['value'] != last:
            transitions.append(dict(t=r['t'], armed=r['value']))
            if r['value']:
                active = r['t']
            elif active is not None:
                windows.append([active, r['t']]); active = None
            last = r['value']
    if active is not None:
        windows.append([active, meta['duration_s']])
    kst = timezone(timedelta(hours=9))
    absolute = lambda t: datetime.fromtimestamp(meta['start_unix_ns']/1e9+t, kst).isoformat(timespec='milliseconds')
    attempts = []
    for number, (a, b) in enumerate(windows, 1):
        ci = (ct >= a) & (ct < b)
        si = (tt >= a) & (tt < b)
        vi = (co >= a) & (co < b)
        after = next((r for r in status if r['t'] >= b and not r['value']['armed']), None)
        attempts.append(dict(number=number, start_bag_s=a, end_bag_s=b, duration_s=b-a,
            start_kst=absolute(a), end_kst=absolute(b),
            first_disarmed_status=after,
            compute_ms=stats(field('compute_ms')[ci]), quality=stats(field('quality')[ci]),
            localization_ms=stats(field('localization_ms')[ci]),
            wheel_speed_erpm3350_mps=stats(core_speed[vi]), current_motor_a=stats(core_current[vi]),
            front_p10_m=stats(front[si]),
            localization_modes=dict(Counter(p['mode'] for p, use in zip(cp, ci) if use))))
    source_lookup = {int(h): t for h, t in zip(header, tt)}
    pred_delay = []
    for row in rows['/external_trial/prediction']:
        source = source_lookup.get(row['value']['header_ns'])
        if source is not None:
            pred_delay.append((row['t'], 1000*(row['t']-source)))
    by_header = {r['value']['header_ns']: r['value'] for r in rows['/drive']}
    matches = [(by_header[r['value']['header_ns']], r['value']) for r in rows['/ackermann_cmd']
               if r['value']['header_ns'] in by_header]
    max_error = np.max([[abs(a['steer']-b['steer']), abs(a['speed']-b['speed'])] for a, b in matches], axis=0)
    gate_events, prior = [], None
    for row in status:
        p = row['value']; key = (p['armed'], p['reason'])
        if key != prior:
            gate_events.append(dict(t=row['t'], kst=absolute(row['t']), **p)); prior = key
    keys, prior = [], None
    for row in rows['/external_trial/keyboard']:
        p = row['value']
        if p['token'] != prior:
            keys.append(dict(t=row['t'], kst=absolute(row['t']), enabled=p['enabled']))
            prior = p['token']
    module = icp_module(output)
    jumps = []
    for j in np.flatnonzero(np.linalg.norm(np.diff(np.c_[field('x'), field('y')], axis=0), axis=1) > .4)+1:
        a, b = cp[j-1], cp[j]
        ia = int(np.argmin(abs(header/1e9-a['input_stamp'])))
        ib = int(np.argmin(abs(header/1e9-b['input_stamp'])))
        dt = (int(header[ib])-int(header[ia]))/1e9
        mid = (tt[ia]+tt[ib])/2
        speed = float(np.interp(mid, co, core_speed))
        result = module.icp(*module.cloud(ranges[ia], angles), module.cloud(ranges[ib], angles)[0],
                            np.array([max(speed, 0)*dt, 0., 0.]), maxdist=.4, iterations=35)
        registration = None if result is None else dict(relative_lidar_pose=result[0].tolist(),
            translation_m=float(np.linalg.norm(result[0][:2])), yaw_rad=float(result[0][2]),
            rmse_m=result[1], overlap=result[2], condition=result[3])
        common = valid[ia] & valid[ib]
        jumps.append(dict(t=ct[j], kst=absolute(ct[j]), dt_source_s=dt,
            estimated_position_jump_m=float(np.hypot(b['x']-a['x'], b['y']-a['y'])),
            before={k: a[k] for k in ('x', 'y', 'yaw', 's', 'quality', 'mode', 'steering_rad', 'target_speed_mps')},
            after={k: b[k] for k in ('x', 'y', 'yaw', 's', 'quality', 'mode', 'steering_rad', 'target_speed_mps')},
            source_scan_indices=[ia, ib], paired_scan_registration=registration,
            paired_scan_abs_range_difference_median_m=float(np.median(abs(ranges[ia, common]-ranges[ib, common]))),
            calibrated_wheel_speed_proxy_mps=speed))
    # Short relative registrations near the final approach; this is estimated
    # local motion, never an independently measured global trajectory.
    motion = []
    chosen = np.flatnonzero((tt >= windows[-1][0]) & (tt <= windows[-1][1]))[::4]
    omega = 0.
    for ia, ib in zip(chosen[:-1], chosen[1:]):
        dt = (int(header[ib])-int(header[ia]))/1e9
        speed = max(0., float(np.interp((tt[ia]+tt[ib])/2, co, core_speed)))
        prior = np.array([speed*dt, 0., float(np.clip(omega*dt, -.3, .3))])
        result = module.icp(*module.cloud(ranges[ia], angles), module.cloud(ranges[ib], angles)[0],
                            prior, maxdist=.5, iterations=35)
        if result is None:
            continue
        pose, rmse, overlap, condition = result
        if rmse > .07 or overlap < .55:
            continue
        omega = pose[2]/dt
        body = pose[:2]+.13*np.array([1-np.cos(pose[2]), -np.sin(pose[2])])
        motion.append([(tt[ia]+tt[ib])/2, np.linalg.norm(body)/dt, omega, rmse, overlap, condition])
    # Continuous relative-scan odometry is justified for this recording by the
    # operator's confirmation that no manual relocation occurred. It still
    # drifts and uses the first estimated pose as a map-frame anchor.
    selected = np.unique(np.r_[np.arange(0, len(tt), 4), len(tt)-1])
    first = cp[0]
    pose = np.array([first['x']+.13*np.cos(first['yaw']),
                     first['y']+.13*np.sin(first['yaw']), first['yaw']])
    trajectory = [[float(tt[selected[0]]), first['x'], first['y'], first['yaw'], 0., 1., 0.]]
    omega = 0.
    for ia, ib in zip(selected[:-1], selected[1:]):
        dt = (int(header[ib])-int(header[ia]))/1e9
        mid = (tt[ia]+tt[ib])/2
        speed = max(0., float(np.interp(mid, co, core_speed)))
        dyaw = float(np.clip(omega*dt, -.4, .4))
        prior = np.array([speed*dt*np.cos(dyaw/2)+.13*(np.cos(dyaw)-1),
                          speed*dt*np.sin(dyaw/2)+.13*np.sin(dyaw), dyaw])
        result = module.icp(*module.cloud(ranges[ia], angles, speed, omega),
                            module.cloud(ranges[ib], angles, speed, omega)[0],
                            prior, maxdist=.5, iterations=35)
        accepted = result is not None and result[1] <= .07 and result[2] >= .55
        relative = result[0] if accepted else prior
        pose = module.compose(pose, relative)
        omega = float(relative[2]/dt)
        base = pose[:2]-.13*np.array([np.cos(pose[2]), np.sin(pose[2])])
        trajectory.append([float(tt[ib]), *base, pose[2], result[1] if accepted else .1,
                           result[2] if accepted else 0., 0. if accepted else 1.])
    trajectory = np.asarray(trajectory)
    gaps = np.diff(co)
    final = windows[-1]
    low = (ct >= final[0]) & (ct < final[1]) & (field('quality') < .1)
    low_blocks = np.flatnonzero(np.diff(np.r_[False, low, False])).reshape(-1, 2)
    low_runs = [dict(start_bag_s=float(ct[a]), end_bag_s=float(ct[min(b, len(ct)-1)]),
                    duration_s=float(ct[min(b, len(ct)-1)]-ct[a])) for a, b in low_blocks]
    ack = rows['/ackermann_cmd']; at = np.asarray([r['t'] for r in ack])
    conversion = {}
    for name, column in [('/commands/motor/speed', 'speed'), ('/commands/servo/position', 'steer')]:
        times = np.asarray([r['t'] for r in rows[name]])
        values = np.asarray([r['value'] for r in rows[name]])
        right = np.clip(np.searchsorted(at, times), 0, len(at)-1)
        left = np.maximum(0, right-1)
        indices = np.where(abs(at[left]-times) < abs(at[right]-times), left, right)
        accepted = abs(at[indices]-times) < .005
        x = np.asarray([ack[k]['value'][column] for k in indices])
        fit = np.polyfit(x[accepted], values[accepted], 1)
        conversion[name] = dict(samples=int(accepted.sum()), gain=float(fit[0]), offset=float(fit[1]),
            absolute_residual=stats(abs(values[accepted]-np.polyval(fit, x[accepted]))),
            association='Closest receive-time pair within5ms; transient outliers may be association errors.')
    final_stop_key = next(r['t'] for r in reversed(keys) if not r['enabled'])
    zero = steering[(steering[:, 0] >= final_stop_key) & (steering[:, 2] == 0)][0, 0]
    summary = dict(**meta, start_kst=absolute(0.), commit=(settings/'commit.txt').read_text().strip(),
        settings_git_dirty=(settings/'git_status.txt').read_text(),
        preflight=json.loads((settings/'preflight.json').read_text()),
        policy_sha256=cp[0].get('policy_sha256', json.loads((settings/'runtime_status.json').read_text())['policy_sha256']),
        attempts=attempts, armed_transitions=transitions, key_events=keys, state_events=gate_events,
        recorded_candidate_count=len(cp), invalid_candidates=sum(not p.get('valid') for p in cp),
        compute_all_ms=stats(field('compute_ms')), localization_all_ms=stats(field('localization_ms')),
        scan_receive_intervals_ms=stats(np.diff(tt)*1000),
        prediction_scan_exact_header_receive_difference_ms=stats([v for t, v in pred_delay]),
        drive_to_mux_exact_header=dict(pairs=len(matches), max_abs_steering_rad=float(max_error[0]),
                                       max_abs_speed_mps=float(max_error[1])),
        scalar_conversion_fits=conversion,
        last_s_to_first_zero_drive_receive_difference_ms=1000*(zero-final_stop_key),
        faults=dict(Counter(str(r['value']['fault']) for r in core)),
        core_receive_intervals_ms=stats(gaps*1000),
        core_gaps_over250ms=[dict(start_bag_s=float(co[i]), end_bag_s=float(co[i+1]), gap_ms=float(gaps[i]*1000))
                            for i in np.flatnonzero(gaps > .25)],
        position_jumps=jumps,
        final_below_0p1_quality_runs=low_runs,
        max_continuous_low_quality_s=max((r['duration_s'] for r in low_runs), default=0.),
        compute_by_twin_active={str(value): stats([p['compute_ms'] for p in cp
            if p['localization_twin_active'] is value]) for value in (True, False)},
        user_observation=dict(manual_relocation=False, final_collision_reported=True,
                              final_collision_body_part=None, final_collision_course_section=None),
        relative_scan_odometry=dict(samples=len(trajectory),
            fallback_pairs=int(trajectory[:, -1].sum()),
            final_estimated_body_pose=trajectory[-1, 1:4].tolist(),
            anchor='First recorded v10b map pose; local increments use pairwise LiDAR, no map relocalization.',
            limitation='Accumulated scan-matching drift and approximate rolling-scan compensation; not surveyed ground truth.'),
        final_armed_interval=[*final],
        final_front_first_below_0p25m=(float(tt[np.flatnonzero((tt >= final[0]) & (tt < final[1]) & (front < .25))[0]])
                                      if np.any((tt >= final[0]) & (tt < final[1]) & (front < .25)) else None),
        limits=[
            'Recorded map poses are the failing estimator output, not independent vehicle positions.',
            'Paired LiDAR registration is an estimate with geometric degeneracy and rolling-scan error.',
            'Receive-time differences include recorder/DDS scheduling and are not actuator response times.',
            'ERPM/3350 is a calibrated wheel-rotation proxy, not independent ground speed.',
            'Neither exact contact time/body side nor manual relocation is instrumented.',
            'One short trial cannot establish performance on every map or condemn all related weights.'])
    arrays = dict(t=tt, header_ns=header, ranges=ranges, angles=angles, front_p10=front,
        candidate_t=ct, candidate_pose=np.c_[field('x'), field('y'), field('yaw')],
        candidate_quality=field('quality'), candidate_compute_ms=field('compute_ms'),
        candidate_localization_ms=field('localization_ms'), candidate_phase=field('s'),
        candidate_steer=field('steering_rad'), candidate_speed=field('target_speed_mps'),
        status_t=st, status_compute_p95=np.asarray([r['value']['compute_p95_ms'] for r in status]),
        core_t=co, core_speed=core_speed, core_current=core_current, drive=steering,
        prediction_delay=np.asarray(pred_delay), relative_motion=np.asarray(motion),
        scan_odometry=trajectory)
    np.savez_compressed(output/'extracted.npz', **arrays)
    (output/'recorded_events.json').write_text(json.dumps(rows, indent=2, allow_nan=False)+'\n')
    return summary, arrays


def figures(summary, z, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    import yaml

    windows = [(p['start_bag_s'], p['end_bag_s']) for p in summary['attempts']]
    fig, axes = plt.subplots(6, 1, figsize=(15, 16), sharex=True)
    ax = axes[0]
    ax.plot(z['candidate_t'], z['candidate_speed'], label='Policy target (external speed interpretation)')
    ax.plot(z['drive'][:, 0], z['drive'][:, 2], label='ROS speed command', alpha=.8)
    ax.plot(z['core_t'], z['core_speed'], label='ERPM / 3350 wheel proxy', lw=1)
    ax.set_ylabel('Speed (m/s)'); ax.legend(loc='upper left')
    ax = axes[1]
    ax.plot(z['drive'][:, 0], z['drive'][:, 1], label='Delivered steering command')
    ax.axhline(.48, color='gray', ls=':'); ax.axhline(-.48, color='gray', ls=':')
    ax.set_ylabel('Steering (rad)'); ax.legend(loc='upper left')
    ax = axes[2]
    ax.plot(z['candidate_t'], z['candidate_quality'], label='Localization quality')
    ax.axhline(.6, color='orange', ls='--', label='Start threshold .6')
    ax.axhline(.1, color='red', ls=':', label='Loss threshold .1 (0.3s required)')
    ax.set_ylim(0, 1.05); ax.set_ylabel('Quality score'); ax.legend(loc='lower left')
    ax = axes[3]
    ax.plot(z['candidate_t'], z['candidate_compute_ms'], alpha=.4, label='Per-frame compute')
    ax.plot(z['status_t'], z['status_compute_p95'], label='Gate rolling p95', lw=2)
    ax.axhline(25, color='red', ls='--', label='25ms limit')
    ax.set_ylabel('Compute (ms)'); ax.legend(loc='upper left')
    ax = axes[4]
    ax.plot(z['candidate_t'], z['candidate_phase'], label='Recorded estimated raceline progress')
    ax.set_ylabel('Map phase (m)'); ax.legend(loc='upper left')
    ax = axes[5]
    ax.plot(z['t'], z['front_p10'], label='Front +/-10deg distance p10')
    ax.set_ylim(0, 5); ax.set_ylabel('Front distance (m)'); ax.set_xlabel('Recorded bag time (s)')
    ax2 = ax.twinx(); ax2.plot(z['core_t'], z['core_current'], color='orange', alpha=.6, label='Motor current')
    ax2.set_ylabel('Motor current (A)')
    ax.legend(loc='upper left'); ax2.legend(loc='upper right')
    for ax in axes:
        for start, end in windows:
            ax.axvspan(start, end, color='green', alpha=.07)
        for jump in summary['position_jumps']:
            if jump['estimated_position_jump_m'] > 2.:
                ax.axvline(jump['t'], color='purple', ls='--', alpha=.6)
        ax.grid(alpha=.2)
    fig.suptitle('External v10b trial: stops, localization discontinuities and final approach\n'
                 'Green = armed; purple = estimator jumps >2m. Map poses are not ground truth.', fontsize=14)
    fig.tight_layout(rect=[0, 0, 1, .96]); fig.savefig(output/'timeline.png', dpi=150); plt.close(fig)

    map_folder = ROOT/'ros2_ws/src/f1tenth/installation/maps/QUAL1201'
    m = yaml.safe_load((map_folder/'QUAL1201_map.yaml').read_text())
    image = plt.imread(map_folder/m['image'])
    res, origin = float(m['resolution']), m['origin']
    extent = [origin[0], origin[0]+image.shape[1]*res, origin[1], origin[1]+image.shape[0]*res]
    fig, ax = plt.subplots(figsize=(15, 8))
    ax.imshow(image, origin='upper', extent=extent, cmap='gray', vmin=0, vmax=255 if image.max()>1 else 1)
    discontinuity = np.r_[False, np.linalg.norm(np.diff(z['candidate_pose'][:, :2], axis=0), axis=1) > .4]
    for number, (a, b) in enumerate(windows, 1):
        use = (z['candidate_t'] >= a) & (z['candidate_t'] < b)
        xy = z['candidate_pose'][:, :2].copy()
        xy[~use | discontinuity] = np.nan
        ax.plot(xy[:, 0], xy[:, 1], lw=2, label='Attempt%d: estimated pose' % number)
    odometry = z['scan_odometry']
    ax.plot(odometry[:, 1], odometry[:, 2], color='magenta', lw=2,
            label='Continuous relative-scan estimate (drifts; initial map anchor)')
    for jump in summary['position_jumps']:
        if jump['estimated_position_jump_m'] <= 2.:
            continue
        a, b = jump['before'], jump['after']
        ax.annotate('', xy=(b['x'], b['y']), xytext=(a['x'], a['y']),
                    arrowprops=dict(arrowstyle='->', color='red', linestyle='--', lw=2))
        ax.text((a['x']+b['x'])/2, (a['y']+b['y'])/2,
                '%.2fm estimator jump @ %.2fs' % (jump['estimated_position_jump_m'], jump['t']), color='red')
    ax.set_aspect('equal'); ax.set_xlabel('Map x (m)'); ax.set_ylabel('Map y (m)')
    ax.set_title('Recorded estimated positions: discontinuities are estimator output, not physical travel')
    ax.legend(); fig.tight_layout(); fig.savefig(output/'estimated_positions.png', dpi=160); plt.close(fig)

    fig, axes = plt.subplots(2, 3, figsize=(15, 9))
    for ax, when in zip(axes.ravel(), (35.9, 39.2, 39.5, 40.2, 41.6, 44.5)):
        k = int(np.argmin(abs(z['t']-when)))
        rr = z['ranges'][k]; ang = z['angles']
        use = np.isfinite(rr) & (rr > .02) & (rr < 5.)
        ax.scatter(rr[use]*np.cos(ang[use])+.13, rr[use]*np.sin(ang[use]), s=3)
        ax.add_patch(Rectangle((-.285, -.145), .57, .29, fill=False, color='red'))
        ax.scatter([.13], [0], marker='+', color='red'); ax.arrow(0, 0, .6, 0, width=.015, color='black')
        ax.set_xlim(-1.5, 4); ax.set_ylim(-2.5, 2.5); ax.set_aspect('equal'); ax.grid(alpha=.2)
        ax.set_title('t=%.2fs; front p10=%.2fm' % (z['t'][k], z['front_p10'][k]))
        ax.set_xlabel('Forward x (m)'); ax.set_ylabel('Left y (m)')
    fig.suptitle('Raw LiDAR near final approach; red rectangle = assumed body outline, not a surveyed contact sensor')
    fig.tight_layout(rect=[0, 0, 1, .95]); fig.savefig(output/'final_approach_scans.png', dpi=150); plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bag', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    rows, scans, meta = load(a.bag)
    summary, arrays = analyze(rows, scans, meta, Path(str(a.bag)+'_settings'), a.output)
    (a.output/'summary.json').write_text(json.dumps(summary, indent=2, allow_nan=False)+'\n')
    figures(summary, arrays, a.output)
    print(json.dumps(dict(start_kst=summary['start_kst'], duration_s=summary['duration_s'],
        attempts=summary['attempts'], position_jumps=summary['position_jumps'], faults=summary['faults'],
        receive_delay_ms=summary['prediction_scan_exact_header_receive_difference_ms'],
        final_front_first_below_0p25m=summary['final_front_first_below_0p25m']), indent=2))
    print('Analysis:', a.output)


if __name__ == '__main__':
    main()
