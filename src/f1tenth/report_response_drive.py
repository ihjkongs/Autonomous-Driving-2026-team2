"""Summarize a physical response-compensation trial and its remaining gaps.

Run analyze_response_drive.py --motion first. No parameters or profiles are fitted
or written back to the vehicle. Diagnostic regressions are not calibration.
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import least_squares
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from analyze_response_drive import REPO, past, stats
from fit_response_compensation import nominal


def response_fit(m, command):
    best = None
    for delay in np.arange(0., .251, .005):
        u = np.interp(m[:, 0]-delay, command[:, 0], command[:, 1])
        fit = least_squares(lambda x: x[0]*u+x[1]-m[:, 10], [1., 0.],
                            loss='soft_l1', f_scale=.03)
        error = fit.x[0]*u+fit.x[1]-m[:, 10]
        result = dict(samples=len(m), delay_s=float(delay), gain=float(fit.x[0]),
                      bias_rad=float(fit.x[1]), residual_rmse_rad=float(np.sqrt(np.mean(error**2))))
        if best is None or result['residual_rmse_rad'] < best['residual_rmse_rad']:
            best = result
    return best


def simulate_commands(command, lo, hi):
    t = np.arange(0., hi-lo, .01)
    ids = np.clip(np.searchsorted(command[:, 0], lo+t, side='right')-1, 0, len(command)-1)
    result = nominal(dict(t=t, command=command[ids, 1:3]))
    result[:, 0] += lo
    return result


def rmse(a, b):
    return float(np.sqrt(np.mean((np.asarray(a)-np.asarray(b))**2)))


def local_endpoints(m, sim):
    # Only compare ~one-second windows whose every relative transform is present.
    errors, durations = [], []
    for i in range(0, len(m)-10, 3):
        rows = m[i:i+10]
        gaps = np.diff(rows[:, 0])-(rows[:-1, 1]+rows[1:, 1])/2
        if np.max(abs(gaps)) > 1e-5 or np.any(rows[:, 5]>.04) or np.any(rows[:, 7]>40):
            continue
        pose = np.zeros(3)
        for r in rows:
            c, s = np.cos(pose[2]), np.sin(pose[2])
            pose[:2] += [c*r[2]-s*r[3], s*r[2]+c*r[3]]
            pose[2] += r[4]
        # Transform laser motion to base_link (laser is 0.13m in front).
        measured = pose[:2]+.13*np.array([1-np.cos(pose[2]), -np.sin(pose[2])])
        a, b = rows[0, 0]-rows[0, 1]/2, rows[-1, 0]+rows[-1, 1]/2
        x0, y0, yaw = [np.interp(a, sim[:, 0], sim[:, k]) for k in (3, 4, 5)]
        x1, y1 = [np.interp(b, sim[:, 0], sim[:, k]) for k in (3, 4)]
        c, s = np.cos(yaw), np.sin(yaw)
        predicted = np.array([c*(x1-x0)+s*(y1-y0), -s*(x1-x0)+c*(y1-y0)])
        errors.append(np.linalg.norm(measured-predicted)); durations.append(b-a)
    return dict(windows=len(errors), window_duration_s=stats(durations),
                endpoint_rmse_m=rmse(errors, 0.), endpoint_error_m=stats(errors),
                note='Locally reset translations only, without registration gaps. Not a global track trajectory or a corrected-vs-uncorrected experiment.')


def recording_diagnostics(z, lo, hi):
    c = z['core']
    c = c[(c[:, 0]>=lo) & (c[:, 0]<=hi)]
    dt = np.diff(c[:, 0])
    keep = dt<=.2
    v = c[:, 8]/3350.
    p = z['_agent_prediction']
    fast = p[:, 2]>5.5
    edges = np.diff(np.r_[False, fast, False].astype(int))
    starts, ends = np.flatnonzero(edges==1), np.flatnonzero(edges==-1)-1
    durations = p[ends, 0]-p[starts, 0]
    return dict(core_message_interval_s=stats(dt), core_gaps_over_200ms=int(np.sum(~keep)),
        erpm_speed_time_weighted_mps=float(np.trapz(v, c[:, 0])/(c[-1, 0]-c[0, 0])),
        erpm_speed_time_weighted_excluding_gaps_mps=float(
            np.sum((v[1:]+v[:-1])*.5*dt*keep)/np.sum(dt[keep])),
        coverage_fraction_excluding_gaps=float(np.sum(dt[keep])/(hi-lo)),
        model_speed_above_5p5_fraction=float(np.mean(fast)),
        longest_model_speed_above_5p5_episode_s=float(max(durations, default=0.)),
        note='200ms gaps are in recorded telemetry, not proof of USB disconnect, motor stopping or VESC faults. Peaks may be missed. High-target episodes use unfiltered model output, not actual speed.')


def main(analysis, output, speed_limit=3., reported_laps=None, reference_report=None):
    output = output.resolve()
    z = dict(np.load(analysis/'extracted.npz'))
    obs = dict(np.load(analysis/'observations.npz'))
    info = json.loads((analysis/'extraction.json').read_text())
    report = json.loads((analysis/'summary.json').read_text())
    m = np.load(analysis/'lidar_motion.npy')
    lo, hi = report['active_prediction_windows_bag_s'][0]
    if len(report['active_prediction_windows_bag_s']) != 1:
        raise ValueError('This report requires one continuous trial')
    core, cmd, before = z['core'], z['_drive'], z['_agent_nominal_command']
    motion_speed_upper = max(4.5, 1.5*speed_limit)
    good = (m[:, 5]<.04) & (m[:, 7]<40) & (m[:, 8]>.2) & (m[:, 8]<motion_speed_upper)
    quality = m[good]
    turn_samples = quality[quality[:, 8]>1.]
    report['user_observation'] = dict(approximately_laps=reported_laps, collision=False,
                                    stop='See recorded control events; vehicle lifting/moving not separately confirmed.')
    report['requested_speed_limit_mps'] = speed_limit
    kst = timezone(timedelta(hours=9))
    to_time = lambda t: datetime.fromtimestamp(info['start_unix_ns']/1e9+t, kst).isoformat()
    report['active_start_kst'] = to_time(lo)
    report['active_end_kst'] = to_time(hi)
    stop_times = [t for t, value in info['controls'] if value=='stop' and t>lo]
    report['stop_command_latency_s'] = None
    if stop_times:
        zero = cmd[(cmd[:, 0]>=stop_times[-1]) & (cmd[:, 2]==0)]
        if len(zero):
            report['stop_command_latency_s'] = float(zero[0, 0]-stop_times[-1])
    startup = [r['message'] for r in info['logs'] if 'Model loaded on ' in r['message']]
    report['execution_device'] = (startup[0].split('Model loaded on ', 1)[1].split(';')[0]
                                  if startup else 'not recorded')
    report['error_log_explanation'] = ('Known experimental-profile closed-loop failure messages '
        'describe the earlier offline surrogate tests. Inspect relevant_logs for other errors; '
        'these messages alone are not VESC faults or runtime exceptions.')
    report['prediction_intervals_s'] = stats(np.diff(z['_agent_prediction'][:, 0]))
    report['recording_diagnostics'] = recording_diagnostics(z, lo, hi)
    report['startup_experiment_logs'] = [r for r in info['logs'] if 'EXPERIMENTAL response' in r['message']]
    report['lidar_registration'] = dict(accepted_pairs=len(m), quality_samples=len(quality),
        quality_thresholds=dict(rmse_below_m=.04, condition_below=40, speed_range_mps=[.2,motion_speed_upper]),
        speed_mps=stats(quality[:, 8]), yaw_rate_radps=stats(quality[:, 9]),
        data_note='No /odom heading used. Undeskewed scan-pair ICP, weak ERPM forward prior, 0.13m laser offset and 0.35m wheelbase assumed. Errors remain; this is not measured wheel angle.',
        erpm3350_speed_rmse_mps=rmse(quality[:, 8], np.interp(quality[:, 0], core[:, 0], core[:, 8]/3350.)))
    report['steering_diagnostic'] = dict(
        desired_before_compensation=response_fit(turn_samples, before),
        actual_applied_command=response_fit(turn_samples, cmd),
        interpretation='Two regressions of the same corrected-drive measurements against different signals. Gain near1/shorter lag relative to the desired command is consistent with compensation; this is not an independent before/after vehicle test or a completed calibration.')
    # Exact scan header ties outputs to the raw policy input. Check 300 frames
    # across the trial using embedded four-frame history (excluding startup).
    import torch
    torch.set_num_threads(1)
    policy = REPO/'src/f1tenth/results/imitation/8_bc_cnn_qualifying_6mps_dagger_avgpool4_270pts_4frames/sim2real/driving_policy.ts'
    model = torch.jit.load(str(policy), map_location='cpu').eval()
    stamps = {int(h): i for i, h in enumerate(z['stamp'])}
    inputs, expected = [], []
    for k in np.linspace(10, len(z['_agent_prediction'])-2, 300, dtype=int):
        i = stamps.get(int(z['_agent_prediction_headers'][k]))
        if i is None or i<3 or np.max(np.diff(z['t'][i-3:i+1]))>.06:
            continue
        inputs.append(obs['obs'][i-3:i+1].reshape(-1)); expected.append(z['_agent_prediction'][k, 1:3])
    with torch.inference_mode(), torch.jit.optimized_execution(False):
        values = np.concatenate([
            model(torch.as_tensor(np.array(inputs[i:i+8]), dtype=torch.float32)).numpy()
            for i in range(0, len(inputs), 8)])
    delta = abs(values-np.array(expected))
    report['model8_replay'] = dict(sha256=hashlib.sha256(policy.read_bytes()).hexdigest(),
                                  samples=len(inputs), max_steering_error_rad=float(delta[:, 0].max()),
                                  max_speed_error_mps=float(delta[:, 1].max()))
    print('Policy replay:', report['model8_replay'], flush=True)
    # Periodic LiDAR signature, deliberately not labeled a certified lap timer.
    ids = np.flatnonzero((z['t']>lo+3) & (z['t']<hi))[::4]
    f = np.log(np.clip(obs['obs'][ids].reshape(-1, 54, 20).mean(axis=2), .1, 8))
    lags = np.arange(150, 401)
    scores = np.array([np.mean(np.minimum(np.mean((f[k:]-f[:-k])**2, axis=1), 4)) for k in lags])
    period = float(lags[np.argmin(scores)]*np.median(np.diff(z['t'][ids])))
    report['repetition_diagnostic'] = dict(lidar_pattern_period_s=period,
        search_range_s=[15,40], certified_lap_count=None, certified_lap_time_s=None,
        note='Whole-record scan-signature recurrence. Aliasing, speed variation and map symmetry can affect it. No surveyed timing gate or accepted loop closures, so do not divide driving duration by the user estimate or call this a measured lap time.')
    sim_before = simulate_commands(before, lo, hi)
    sim_applied = simulate_commands(cmd, lo, hi)
    report['response_vs_nominal_simulation'] = {}
    for label, sim in [('desired_before_compensation', sim_before), ('actual_applied_command', sim_applied)]:
        report['response_vs_nominal_simulation'][label] = dict(
            speed_rmse_mps=rmse(quality[:, 8], np.interp(quality[:, 0], sim[:, 0], sim[:, 1])),
            yaw_rate_rmse_radps=rmse(quality[:, 9], np.interp(quality[:, 0], sim[:, 0], sim[:, 2])),
            erpm3350_vs_sim_speed_rmse_mps=rmse(np.interp(quality[:, 0], core[:, 0], core[:, 8]/3350.),
                                               np.interp(quality[:, 0], sim[:, 0], sim[:, 1])),
            local_trajectory=local_endpoints(m, sim))
    report['response_vs_nominal_simulation']['note'] = ('Open-loop ST reproduction of the recorded commands, no map collision termination. '
        'Desired-before is what the simulator expects without actuator compensation; applied is the corrected signal. '
        'Neither is a counterfactual real uncorrected drive. Different corner distributions prevent causal cross-run RMSE comparisons.')
    front_near = report['moving_front_below_0p3m_samples']
    report['conclusions'] = [
        'Active candidate commands exactly match /drive and mux output for matched headers.',
        'User reports repeated collision-free running. Recorded front-sector samples below0.30m during active predictions: %d.' % front_near,
        'The speed correction reduces the nominal cap; speed reduction and steering correction both changed, so success cannot be assigned solely to steering.',
        'This trial provides evidence for this track and the requested cap only. It does not invalidate the earlier surrogate failures or establish arbitrary-track stability.',
        'LiDAR-motion and ERPM speed disagree; turning-radius and dynamic response calibration are still incomplete.']
    report['profile_updated'] = False
    output.parent.mkdir(parents=True, exist_ok=True)
    report['source_database_sha256'] = info['database_sha256']
    figure = output.parent/'figures'/(output.stem+'.png')
    figure.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(4, 1, figsize=(15, 12), sharex=True)
    for key, label, color in [('_agent_prediction','Original model','#777777'),
                              ('_agent_nominal_command','Desired before correction','#1f77b4'),
                              ('_drive','Applied corrected','#d62728')]:
        a = z[key]; active = (a[:, 0]>=lo) & (a[:, 0]<=hi)
        ax[0].plot(a[active, 0]-lo, a[active, 1], label=label, color=color, lw=.8, alpha=.8)
        ax[1].plot(a[active, 0]-lo, a[active, 2], label=label, color=color, lw=.9)
    active = (core[:, 0]>=lo) & (core[:, 0]<=hi)
    ax[1].plot(core[active, 0]-lo, core[active, 8]/3350, label='ERPM / 3350 (wheel proxy)', color='#2ca02c', lw=.9)
    ax[2].plot(quality[:, 0]-lo, quality[:, 9], label='LiDAR pair yaw estimate', color='#2ca02c', lw=.8)
    ax[2].plot(sim_before[:, 0]-lo, sim_before[:, 2], label='ST response to desired command', color='#1f77b4', alpha=.7, lw=.8)
    scan = (z['t']>=lo) & (z['t']<=hi)
    ax[3].plot(z['t'][scan]-lo, obs['front'][scan], label='Front +/-10deg distance p10', lw=.9)
    ax[3].axhline(.3, color='red', ls='--', label='Earlier near-contact marker (not a safety guarantee)')
    for a, label in zip(ax, ['Steering [rad]', 'Speed [m/s]', 'Yaw rate [rad/s]', 'Front distance [m]']):
        a.set_ylabel(label); a.set_xlim(0, hi-lo); a.grid(alpha=.25); a.legend(loc='upper right', ncol=2, fontsize=8)
    ax[1].set_ylim(-.1, 6.4); ax[3].set_ylim(0, 6); ax[-1].set_xlabel('Seconds after first active prediction')
    fig.suptitle('Model8 corrected physical trial | user: no collision | cap%gm/s\nLiDAR motion is an estimate; original policy unchanged; correction and speed reduction applied together' % speed_limit)
    fig.tight_layout(); fig.savefig(figure, dpi=150); plt.close(fig)
    report['figure'] = str(figure.relative_to(REPO))
    if reference_report:
        reference = json.loads(reference_report.read_text())
        rows = []
        for key, stat, units in [
                ('final_speed','mean','m/s'), ('final_speed','max','m/s'),
                ('erpm3350_speed','mean','m/s'), ('erpm3350_speed','max','m/s'),
                ('motor_current_a','mean','A'), ('motor_current_a','min','A'),
                ('motor_current_a','max','A'), ('front_p10_m','min','m')]:
            a, b = reference['statistics'][key][stat], report['statistics'][key][stat]
            rows.append(dict(metric=key, statistic=stat, units=units,
                             reference=a, current=b, change=b-a,
                             change_percent=100*(b/a-1) if a else None))
        report['comparison_to_reference'] = dict(
            reference_report=str(reference_report), reference_bag=reference['source'], metrics=rows,
            reference_steering_diagnostic=reference['steering_diagnostic'],
            reference_local_1s_endpoint_rmse_m=reference['response_vs_nominal_simulation']['desired_before_compensation']['local_trajectory']['endpoint_rmse_m'],
            reference_lidar_pattern_period_s=reference['repetition_diagnostic']['lidar_pattern_period_s'],
            note='Same model8 and response profile, different speed cap and recorded trajectories. Sample means, maxima and diagnostic fits are observational, not paired causal calibration tests.')
    output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({key: report[key] for key in ['steering_diagnostic', 'repetition_diagnostic', 'response_vs_nominal_simulation', 'figure']}, indent=2), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--analysis', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--speed-limit', type=float, default=3.)
    parser.add_argument('--reported-laps', type=int)
    parser.add_argument('--reference-report', type=Path)
    args = parser.parse_args()
    main(args.analysis, args.output, args.speed_limit, args.reported_laps, args.reference_report)
