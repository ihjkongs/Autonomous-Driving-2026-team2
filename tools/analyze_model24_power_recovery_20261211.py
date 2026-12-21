"""Compare recorded Model24 command latency before/after the power-mode return.

Uses existing ROS-free extractions from analyze_response_drive.py and reads the
original bags only to check every LaserScan's format. No ROS or motor commands.
Receive-time differences are observations at the recorder, not GPU profiling.
"""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import yaml

from analyze_lidar_trial_20261211 import raw_scan_contract

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent
RUNS = (
    ('reference', 'drive_model24_exit_limit6_20261208_143730', 'Dec8 reference'),
    ('failed', 'drive_model24_exit_limit6_20261211_121839', 'Dec11 failed'),
    ('recovered', 'drive_model24_exit_limit6_20261211_141808', 'Dec11 repeat'),
)
TOPICS = ('_agent_prediction', '_agent_nominal_command', '_drive', '_ackermann_cmd')


def stats(values):
    x = np.asarray(values)
    x = x[np.isfinite(x)]
    if not len(x):
        return None
    return dict(n=int(len(x)), minimum=float(x.min()), median=float(np.median(x)),
                p95=float(np.quantile(x, .95)), p99=float(np.quantile(x, .99)),
                maximum=float(x.max()))


def read_run(key, name, label, failed_cutoff):
    folder = BASE / (name + '_analysis')
    z = dict(np.load(folder / 'extracted.npz'))
    info = json.loads((folder / 'extraction.json').read_text())
    summary = json.loads((folder / 'summary.json').read_text())
    settings = BASE / (name + '_settings')
    agent = next(iter(yaml.safe_load((settings / 'agent_node.actual.yaml').read_text()).values()))['ros__parameters']
    calibration = next(iter(yaml.safe_load((settings / 'ackermann_to_vesc.actual.yaml').read_text()).values()))['ros__parameters']
    pr = z['_agent_prediction']
    start = float(pr[0, 0])
    end = failed_cutoff if key == 'failed' else float(pr[-1, 0]) + 1e-9
    t, stamps = z['t'], z['stamp']
    assert np.all(np.diff(stamps) > 0), 'Source scan headers must be unique and ordered'
    lookup = {int(h): i for i, h in enumerate(stamps)}
    latencies = {}
    curves = {}
    for topic in TOPICS:
        a = z[topic]
        pairs = np.asarray([(i, lookup[int(h)]) for i, h in enumerate(z[topic + '_headers'])
                            if int(h) in lookup and start <= a[i, 0] < end], dtype=int)
        ct, si = a[pairs[:, 0], 0], pairs[:, 1]
        delay = (ct - t[si]) * 1000
        newer = np.searchsorted(t, ct, side='right') - 1 - si
        settled = ct >= start + 2.
        latencies[topic] = dict(
            receive_difference_ms=stats(delay), newer_scans_already_recorded=stats(newer),
            negative_receive_differences=int(np.sum(delay < 0)),
            after_first_two_seconds=dict(receive_difference_ms=stats(delay[settled]),
                newer_scans_already_recorded=stats(newer[settled]),
                over_50ms=int(np.sum(delay[settled] > 50)),
                over_100ms=int(np.sum(delay[settled] > 100))))
        curves[topic] = dict(t=ct-start, delay=delay, newer=newer)
    all_pr_headers = z['_agent_prediction_headers']
    missing = np.asarray([int(h) not in lookup for h in all_pr_headers])
    scan_mask = (t >= start + 2.) & (t < end)
    stop = [float(ti) for ti, command in info['controls'] if command == 'stop' and ti > start]
    stop_details = None
    if stop:
        event = stop[-1]
        motor = z['_commands_motor_speed']
        zeros = motor[(motor[:, 0] >= event) & (motor[:, 1] == 0.)]
        stop_details = dict(control_bag_s=event,
            first_later_zero_ERPM_bag_s=float(zeros[0, 0]) if len(zeros) else None,
            recorder_observed_delta_ms=float((zeros[0, 0]-event)*1000) if len(zeros) else None,
            note='Recorder timestamps only; not a measured physical stopping time.')
    report = dict(bag=name, database_sha256=info['database_sha256'],
        start_kst=summary['start_kst'], duration_s=info['duration_s'],
        prediction_span_bag_s=[float(pr[0, 0]), float(pr[-1, 0])],
        latency_window_bag_s=[start, end],
        latency_window_note=('Ends at the previously identified sustained front-proximity marker; '
                             'not an independently measured impact time.' if key == 'failed' else
                             'All recorded prediction-active data; recording may begin after driving started.'),
        policy_sha256=(settings / 'policy_sha256.txt').read_text().split()[0],
        git_commit=(settings / 'git_commit.txt').read_text().strip(),
        actual_agent_parameters=agent, actual_ackermann_parameters=calibration,
        scan_contract=raw_scan_contract(BASE / name),
        scan_receive_interval_ms=stats(np.diff(t)*1000),
        scan_header_interval_ms=stats(np.diff(stamps)/1e6),
        settled_active_scan_header_interval_ms=stats(np.diff(stamps[scan_mask])/1e6),
        nonfinite_raw_ranges=int(np.sum(~np.isfinite(z['ranges']))),
        scan_receive_to_command=latencies,
        prediction_messages_without_recorded_source_scan=dict(count=int(missing.sum()),
            bag_times_s=pr[missing, 0].tolist()),
        sample_counts=summary['sample_counts'],
        command_chain=summary['exact_header_matches'],
        conversion_fits=summary['conversion_fits'],
        faults_all=summary['faults_all'],
        active_statistics=summary['statistics'],
        stop=stop_details,
        warnings_and_errors=[x for x in info['logs'] if x['level'] >= 30],
        relevant_control_logs=[x for x in info['logs'] if not x['message'].startswith('scan=')])
    return report, curves


def plot(runs, curves, output):
    colors = ['#277da8', '#c5413b', '#21875f']
    fig, axes = plt.subplots(3, 1, figsize=(13, 11), constrained_layout=True)
    x = np.arange(3)
    med = [r['scan_receive_to_command']['_agent_prediction']['receive_difference_ms']['median'] for r in runs]
    p95 = [r['scan_receive_to_command']['_agent_prediction']['receive_difference_ms']['p95'] for r in runs]
    axes[0].bar(x, med, color=colors, width=.55, alpha=.8, label='Median')
    axes[0].scatter(x, p95, color='#242b33', marker='_', s=600, label='95th percentile')
    for i, (a, b) in enumerate(zip(med, p95)):
        axes[0].text(i, b+5, '%.2f / %.2f ms' % (a, b), ha='center', fontsize=10)
    axes[0].set(xticks=x, xticklabels=[x[2] for x in RUNS], ylim=(0, 175),
                ylabel='Scan receive -> prediction (ms)', title='Recorded delay returned to the earlier reference range')
    axes[0].legend(loc='upper left')
    for (_, _, label), c, color in zip(RUNS, curves, colors):
        a = c['_agent_prediction']
        axes[1].plot(a['t'], a['delay'], color=color, lw=.8, alpha=.8, label=label)
    axes[1].set(xlim=(0, 13), ylim=(-10, 175), ylabel='Receive-time difference (ms)',
                title='First 13 recorded prediction-active seconds; different physical trajectories')
    repeat = curves[2]['_agent_prediction']
    axes[2].plot(repeat['t'], repeat['delay'], color=colors[2], lw=.65, alpha=.75,
                 label='Dec11 repeat: every matched prediction')
    axes[2].set(xlim=(0, 117), ylim=(-10, 55), ylabel='Receive-time difference (ms)',
                xlabel='Seconds since first recorded prediction',
                title='Full repeat recording: no sustained return to the earlier roughly136ms delay')
    axes[2].axvspan(0, 1.1, color='#999999', alpha=.15,
                   label='Repeat recording startup has missing/bunched receives')
    for ax in axes:
        ax.grid(alpha=.2, axis='y')
        ax.legend(fontsize=8, loc='upper right')
    fig.suptitle('Model24 exit, speed cap6; source scans matched by exact header timestamp\n'
                 'Recorder observations include scheduling; they are not GPU-only execution times', fontsize=12)
    fig.savefig(output, dpi=150)
    plt.close(fig)


def main():
    earlier = json.loads((ROOT / 'reports/model24_exit_collision_20261211.json').read_text())
    cutoff = earlier['failed']['analyzed_before_sustained_proximity_bag_s']
    results = [read_run(key, name, label, cutoff) for key, name, label in RUNS]
    runs, curves = [x[0] for x in results], [x[1] for x in results]
    agents = [r['actual_agent_parameters'] for r in runs]
    parameter_differences = {k: [a.get(k) for a in agents]
        for k in sorted(set().union(*(set(a) for a in agents)))
        if not agents[0].get(k) == agents[1].get(k) == agents[2].get(k)}
    failed_med = runs[1]['scan_receive_to_command']['_agent_prediction']['receive_difference_ms']['median']
    recovered_med = runs[2]['scan_receive_to_command']['_agent_prediction']['receive_difference_ms']['median']
    # Code, artifact and actual runtime/calibration parameters of today's pair.
    assert runs[1]['git_commit'] == runs[2]['git_commit']
    assert runs[1]['policy_sha256'] == runs[2]['policy_sha256']
    assert agents[1] == agents[2]
    assert runs[1]['actual_ackermann_parameters'] == runs[2]['actual_ackermann_parameters']
    report = dict(
        created_at=datetime.now(timezone(timedelta(hours=9))).isoformat(),
        scope='Read-only comparison of three physical-run recordings; no runtime/model/calibration changes.',
        method='Match original scan header nanoseconds to command header nanoseconds; subtract bag receive timestamps.',
        runs={key: r for (key, _, _), r in zip(RUNS, runs)},
        settings_comparison=dict(agent_parameter_differences_across_three_runs=parameter_differences,
            todays_git_commit_identical=True, todays_policy_identical=True,
            todays_actual_agent_parameters_identical=True, todays_actual_calibration_identical=True),
        median_receive_difference_reduction_percent=(1-recovered_med/failed_med)*100,
        conclusion='The persistent roughly136ms recorded delay is absent in the new run; '
                   'the roughly20ms median is similar to the earlier successful reference. '
                   'This supports a runtime/power-environment contribution, not a proven sole CPU-frequency cause.',
        power_state_evidence=dict(
            source='User-provided Jetson console logs; nvpmodel/clocks were not stored in these bag snapshots.',
            reported_failed_mode='MODE_15W_4CORE ID1',
            reported_repeat_mode='MODE_10W_DESKTOP ID5 after nvpmodel -m5, without reapplying jetson_clocks',
            observed_CPU_max_GHz_before_after=[1.4208, 1.9072],
            observed_GPU_max_GHz_before_after=[1.10925, .510],
            separate_preflight_median_ms_before_after=[19.280260, 15.252209],
            scope='Before/after comparison; inference-time CPU/GPU frequency/temperature traces are unavailable.'),
        recording_caveats=[
            'The repeat recorder started after driving was already active. Its first27 predictions lack a recorded source scan, all within the first0.93s.',
            'Early repeat messages are bunched in receive time; one matched prediction precedes its scan receive by6.12ms. '
            'This is recorder-observation skew, not negative physical execution time. Both all-matched and after-first2s statistics are retained.',
            'The repeat prediction receive gap0.55065->0.91836s corresponds to only30.04ms between its source scan headers. '
            'It does not establish an actual367.7ms policy pause.',
            'After the first2s, repeat median20.18ms and p9524.80ms, max45.64ms; no matched prediction exceeds50ms.',
            'Receive-time latency is not callback/GPU profiling or end-to-end sensor-to-wheel delay.',
            'No repeated physical A/B test with power mode as the only intervention; CPU frequency alone is not proven causal.',
            'User reported about5 laps. Lap count, lap time and absence of light contact were not independently validated here.',
            'ERPM/3350 is a calibrated wheel-speed proxy, not independent ground speed.',
            'Stable scan metadata/rate and this successful run do not certify every LiDAR beam or exclude intermittent hardware faults.'])
    output = ROOT / 'reports/model24_power_recovery_20261211.json'
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)+'\n')
    figure = ROOT / 'reports/figures/model24_power_recovery_20261211.png'
    plot(runs, curves, figure)
    print(json.dumps(dict(report=str(output), figure=str(figure),
        latencies={key: r['scan_receive_to_command']['_agent_prediction']
                   for (key, _, _), r in zip(RUNS, runs)},
        agent_parameter_differences=parameter_differences), indent=2))


if __name__ == '__main__':
    main()
