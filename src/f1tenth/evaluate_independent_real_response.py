"""Evaluate frozen policies on independently identified uncorrected-run responses.

The first uncorrected Model8 run identifies this effective plant. The second
uncorrected run validates it; neither run is a new physical Model9 experiment.
No profile, policy, teacher, or vehicle calibration is optimized by this script.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import numpy as np

from fit_response_compensation import measured_path, metrics, nominal
from train_response_policy import jobs_run
from utils.response_learning import EffectiveResponse, response_trace
from utils.response_rollouts import make_job

REPO = Path(__file__).resolve().parents[2]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def replay_effective(parameters, times, commands):
    """Exactly the 40Hz plant update used in closed-loop evaluation, no rays."""
    dt = float(times[1]-times[0])
    response = EffectiveResponse(parameters, dt)
    state = np.zeros(7)
    rows = [np.zeros(5)]
    for steering, speed in commands[:-1]:
        delta, velocity = response.update(steering, speed, state)
        omega = velocity*np.tan(delta)/.35
        beta = parameters[11]*delta+parameters[12]
        heading = state[4]+beta+omega*dt/2
        state[0] += velocity*np.cos(heading)*dt
        state[1] += velocity*np.sin(heading)*dt
        state[2:] = [delta, velocity, state[4]+omega*dt, omega, beta]
        rows.append([velocity, omega, state[0], state[1], state[4]])
    return np.asarray(rows)


def path_metrics(times, values, measured_t, measured_pose):
    keep = (measured_t >= times[0]) & (measured_t <= times[-1])
    mt, pose = measured_t[keep], measured_pose[keep]
    predicted = np.column_stack([np.interp(mt, times, values[:, i]) for i in (2, 3, 4)])
    angles = (predicted[:, 2]-pose[:, 2]+np.pi) % (2*np.pi)-np.pi
    return dict(position_rmse_m=float(np.sqrt(np.mean(np.sum((predicted[:, :2]-pose[:, :2])**2, axis=1)))),
                heading_rmse_rad=float(np.sqrt(np.mean(angles**2))))


def same_commands(profile, output):
    """Report agreement before evaluating any Model9 closed-loop result."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(4, 2, figsize=(14, 16))
    results = []
    for index, role in enumerate(('train', 'validation')):
        record = REPO/'reports/data/model8_response_20261203'/f'{role}.npz'
        if digest(record) != profile['record_sha256'][role]:
            raise ValueError('Frozen record checksum mismatch')
        d = dict(np.load(record))
        d['name'] = str(d['name']); d['lo'] = float(d['lo']); d['prox'] = float(d['prox'])
        if profile.get('speed_source') == 'erpm3350':
            d['v'] = d['motion'][:, 13]
        times = np.arange(0., d['t'][-1]+1e-8, .025)
        # Original source is a 100Hz zero-order-hold of /ackermann_cmd.
        indices = np.clip(np.searchsorted(d['t'], times, side='right')-1, 0, len(d['t'])-1)
        commands = d['command'][indices]
        effective = replay_effective(profile['parameters'], times, commands)
        stock = nominal(d)
        rt, real = measured_path(d)
        result = dict(role='identification' if index == 0 else 'held_out', bag=d['name'],
            window_bag_s=[d['lo'], d['prox']-.2], measurement_samples=len(d['mt']),
            nominal=metrics(d, stock[:, 0], stock[:, 1:]),
            independent_response_40hz=metrics(d, times, effective),
            nominal_path=path_metrics(stock[:, 0], stock[:, 1:], rt, real),
            independent_response_40hz_path=path_metrics(times, effective, rt, real))
        results.append(result)
        np.savez_compressed(output/f'{role}_same_commands.npz', t=times, commands=commands,
                            effective=effective, nominal=stock, measured_t=rt, measured_pose=real,
                            measurement_t=d['mt'], measured_v=d['v'], measured_w=d['w'])
        ax = axes[0, index]
        ax.plot(real[:, 0], real[:, 1], 'k', label='LiDAR registration estimate')
        ax.plot(stock[:, 3], stock[:, 4], label='Original simulator')
        ax.plot(effective[:, 2], effective[:, 3], label='Independent response (40Hz)')
        ax.set_aspect('equal', adjustable='datalim'); ax.legend(fontsize=8)
        ax.set_title(f'{result["role"]}: same recorded commands'); ax.set_xlabel('Local x [m]'); ax.set_ylabel('Local y [m]')
        for axis, column, observed, ylabel in [(axes[1, index], 0, d['v'], 'Speed [m/s]'),
                                               (axes[2, index], 1, d['w'], 'Yaw rate [rad/s]')]:
            label = 'ERPM / 3350 speed proxy' if column == 0 and profile.get('speed_source') == 'erpm3350' else 'LiDAR motion estimate'
            axis.scatter(d['mt'], observed, s=5, c='k', label=label)
            axis.plot(stock[:, 0], stock[:, column+1], label='Original simulator')
            axis.plot(times, effective[:, column], label='Independent response (40Hz)')
            axis.set_ylabel(ylabel); axis.set_xlabel('Time from first command [s]'); axis.legend(fontsize=8)
        axis = axes[3, index]
        axis.plot(times, commands[:, 0], color='#af6b20', label='Recorded steering input')
        other = axis.twinx()
        other.plot(times, commands[:, 1], color='#237bac', alpha=.7, label='Recorded speed input')
        axis.set_ylabel('Steering command [rad]'); other.set_ylabel('Speed command [m/s]')
        axis.set_xlabel('Time from first command [s]')
        axis.legend(loc='upper left', fontsize=8); other.legend(loc='upper right', fontsize=8)
    for axis in axes.flat:
        axis.grid(alpha=.2)
    fig.suptitle('Model8 WITHOUT response correction: independent plant check\nLocal ICP is an estimate; map pose/start matching is NOT established')
    fig.tight_layout(); fig.savefig(output/'same_commands.png', dpi=160); plt.close(fig)
    (output/'same_commands.json').write_text(json.dumps(results, indent=2)+'\n')
    return results


def fit_raw_erpm(record):
    """Same parameter bounds/measurement type as Model9, raw first run ONLY."""
    from scipy.optimize import least_squares
    d = dict(np.load(record)); m = d['motion']
    good = (d['mt'] > 1.) & (d['mt'] < d['t'][-1]-.1) & (m[:, 13] > .5)
    mt = d['mt'][good]; v = m[good, 13]; w = m[good, 9]
    x0 = [.95, -.015, .06, .07, 3., 1., 0., .15, .04, 3., 3.]
    low = [.65, -.05, .02, 0., 1.5, .85, -.1, .04, 0., 1.5, 1.5]
    high = [1.3, .05, .2, .2, 6., 1.15, .1, .5, .2, 5., 5.]
    def residual(p):
        y = response_trace(p, d['t'], d['command'])
        return np.r_[(np.interp(mt, d['t'], y[:, 0])-v)/.15,
                     (np.interp(mt, d['t'], y[:, 1])-w)/.3]
    fitted = least_squares(residual, x0, bounds=(low, high), loss='soft_l1',
                           max_nfev=100, diff_step=1e-3)
    # Effective translation angle from raw first-run scans, not Model9 data.
    dx = m[:, 2]+.13*(1-np.cos(m[:, 4]))
    dy = m[:, 3]-.13*np.sin(m[:, 4])
    beta = np.arctan2(dy, dx)-m[:, 4]/2
    valid = (m[:, 8] > 1.) & (abs(beta) < .5)
    lateral = least_squares(lambda q: q[0]*m[valid, 10]+q[1]-beta[valid],
                            [.3, 0.], loss='soft_l1', f_scale=.025)
    return np.r_[fitted.x, lateral.x].tolist(), dict(
        success=bool(fitted.success), nfev=fitted.nfev, cost=fitted.cost,
        samples=len(mt), lower_bounds=low, upper_bounds=high,
        near_bound_indices=[i for i, (x, lo, hi) in enumerate(zip(fitted.x, low, high))
                            if min(x-lo, hi-x)/(hi-lo) < .03],
        initialization=x0, optimizer='least_squares soft_l1, same bounds as response-learning-v1')


def freeze_profile(output, speed_source='lidar_original'):
    source = REPO/'reports/model8_response_compensation_20261203.json'
    original = json.loads(source.read_text())
    frozen_path = output/'plant.json'
    if frozen_path.exists():
        frozen = json.loads(frozen_path.read_text())
        if frozen['source_report_sha256'] != digest(source):
            raise ValueError('Frozen identification source changed')
        if speed_source == 'lidar_original' and frozen['parameters'] != original['train_plant']:
            raise ValueError('Frozen original response changed')
        if frozen.get('speed_source', 'lidar_original') != speed_source:
            raise ValueError('Cannot change speed measurements in an existing experiment')
        return frozen
    records = REPO/'reports/data/model8_response_20261203'
    report = dict(schema='independent-uncorrected-model8-response-v1',
        frozen_at_utc=datetime.now(timezone.utc).isoformat(),
        source_report=str(source.relative_to(REPO)), source_report_sha256=digest(source),
        identification_bag=original['runs'][0]['bag'], heldout_bag=original['runs'][1]['bag'],
        parameters=original['train_plant'], parameter_names=original['plant_parameter_names'],
        record_sha256={role: digest(records/f'{role}.npz') for role in ('train', 'validation')},
        database_sha256={role: json.loads((records/f'{role}.json').read_text())['database_sha256']
                         for role in ('train', 'validation')},
        used_validation_fitted_parameters=False, used_model9_training_data=False,
        optimized_in_this_experiment=False, timestep_s=.025, speed_source=speed_source,
        response_source='Previously identified on uncorrected Model8 first run only, 2026-12-03.',
        independent_of_model9_weights=True, external_command_compensation=False,
        supported_recorded_command_speed_max_mps=3.,
        calibration=dict(speed_to_erpm_gain=3350., speed_to_erpm_offset=0.,
                         steering_angle_to_servo_gain=1., steering_angle_to_servo_offset=.512),
        warnings=['Acceleration and steering-rate bounds are weakly identified in these short records.',
                  'Effective slip/yaw from undeskewed LiDAR; no surveyed pose, ground speed or wheel-angle sensor.',
                  'Speed bias is at its fit bound; model form is approximate.',
                  'The same effective-response equation family was used in Model9 training; parameter/data independence is not simulator-family independence.'])
    for role, sha in report['record_sha256'].items():
        expected = original['input_sha256'][f'reports/data/model8_response_20261203/{role}.npz']
        if sha != expected:
            raise ValueError('Raw record changed since original identification')
    if speed_source == 'erpm3350':
        report['parameters'], report['identification_fit'] = fit_raw_erpm(records/'train.npz')
        report['optimized_in_this_experiment'] = True
        report['response_source'] = 'New fit of uncorrected first Model8 run ONLY, speed proxy ERPM/3350 and scan-derived yaw. No Model9 scores seen during fit.'
        report['warnings'][2] = 'See near_bound_indices for constrained coefficients; parameters are approximate.'
    (output/'plant.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--starts', type=int, default=12)
    parser.add_argument('--laps', type=int, default=5)
    parser.add_argument('--speed-source', choices=['lidar_original', 'erpm3350'], default='lidar_original')
    parser.add_argument('--positive-control', action='store_true', help='Also evaluate the previously successful Model8 + correction')
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--render-only', action='store_true', help='Audit saved results and regenerate figures without fitting or rollouts')
    cli = parser.parse_args(); output = cli.output.resolve()
    if cli.render_only:
        enrich_and_plot(output)
        return
    if cli.starts < 1 or cli.laps < 1:
        raise ValueError('At least one start and lap required')
    if output.exists() and not cli.resume:
        raise FileExistsError(output)
    output.mkdir(parents=True, exist_ok=True)
    profile = freeze_profile(output, cli.speed_source)
    # This write precedes Model9 inference. No fit is made to its outcomes.
    agreement = same_commands(profile, output)
    models = REPO/'src/f1tenth/results/imitation'
    policies = {name: next(models.glob(f'{number}_*/sim2real/driving_policy.ts'))
                for name, number in [('model8_raw', 8), ('model9', 9)]}
    if cli.positive_control:
        policies['model8_corrected'] = policies['model8_raw']
    hashes = {key: digest(value) for key, value in policies.items()}
    frozen = dict(plant_sha256=digest(output/'plant.json'), policy_sha256=hashes,
                  seeds=list(range(21000, 21000+cli.starts)), laps=cli.laps,
                  caps=[3., 6.], model8_limiter=[2., 3.], model9_limiter=False,
                  compensation='Positive control only' if cli.positive_control else False,
                  positive_control=cli.positive_control, selection_or_training=False)
    # Resume is only safe with exactly the same model bytes and protocol.
    lock = output/'evaluation_protocol.json'
    if cli.resume and lock.exists():
        before = json.loads(lock.read_text())
        for key in ('plant_sha256', 'policy_sha256', 'seeds', 'laps', 'caps', 'model8_limiter', 'model9_limiter', 'positive_control'):
            if before[key] != frozen[key]:
                raise ValueError(f'Resume protocol changed: {key}')
    lock.write_text(json.dumps(frozen, indent=2)+'\n')
    groups, rows_by_group = {}, {}
    teacher = {'tlad': .8, 'lateral_acceleration': 4., 'mpc': True}
    for cap in (3., 6.):
        for name, policy in policies.items():
            key = f'{name}_cap{cap:g}'; destination = output/f'{key}.json'
            jobs = [make_job(seed, profile['parameters'], teacher, cli.laps,
                            policy=policy, jitter=True, baseline=('raw' if name == 'model8_raw' else
                                'corrected' if name == 'model8_corrected' else None),
                            speed_cap=cap) for seed in frozen['seeds']]
            # Always evaluate freshly. No checkpoint/parameter search from scores.
            summary, rows = jobs_run(jobs, cli.workers, destination)
            groups[key], rows_by_group[key] = summary, rows
    paired = {}
    for cap in (3., 6.):
        a, b = [rows_by_group[f'{name}_cap{cap:g}'] for name in ('model8_raw', 'model9')]
        pairs = [(x, y) for x, y in zip(a, b) if x['outcome'] == y['outcome'] == 'complete']
        for x, y in zip(a, b):
            if x['seed'] != y['seed'] or not np.allclose(x['initial_pose'], y['initial_pose']):
                raise ValueError('Paired starts differ')
        paired[f'cap{cap:g}'] = dict(common_completed=len(pairs),
            model8_mean_lap_s=float(np.mean([x['elapsed_s']/cli.laps for x, y in pairs])) if pairs else None,
            model9_mean_lap_s=float(np.mean([y['elapsed_s']/cli.laps for x, y in pairs])) if pairs else None)
    result = dict(date='2026-12-04', profile=profile, protocol=frozen,
        same_commands=agreement, closed_loop=groups, paired_completed=paired,
        retrained=False, modified_vehicle_config=False, physical_vehicle_validated=False,
        exact_real_collision_reproduced=False,
        limitations=profile['warnings']+[
            'Closed-loop starts are common simulator centerline starts with jitter; actual real-bag starts are NOT registered.',
            'No claim of reproducing the same collision corner or full real trajectory from policy alone.',
            'cap3 is within recorded command range, not a proof of plant accuracy at every state.',
            'cap6 is out-of-range extrapolation, not a calibrated high-speed prediction.',
            'Model9 cap3 uses only a hard output cap; model8 additionally retains its recorded ordinary 2/3 command limiter.',
            'Per-model mean lap uses successful episodes; use paired_completed for shared-success speed comparison.'])
    for name, policy in policies.items():
        if digest(policy) != hashes[name]:
            raise RuntimeError('Policy changed during evaluation')
    (output/'summary.json').write_text(json.dumps(result, indent=2)+'\n')
    enrich_and_plot(output)
    print(json.dumps(dict(closed_loop=groups, paired_completed=paired), indent=2), flush=True)


def plot_scores(result, path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for index, cap in enumerate((3, 6)):
        names = ['model8_raw', 'model9']
        labels = ['Model8 raw\n+ slew limit', 'Model9\nno correction']
        if result['protocol']['positive_control']:
            names.append('model8_corrected'); labels.append('Model8 corrected\npositive control')
        keys = [f'{name}_cap{cap}' for name in names]
        completed = [result['closed_loop'][key]['completed'] for key in keys]
        axes[index].bar(labels, completed, color=['#d88b35', '#2888b8', '#4a9b6b'][:len(names)])
        count = len(result['protocol']['seeds'])
        axes[index].set_ylim(0, count+1); axes[index].set_ylabel(f'Completed {result["protocol"]["laps"]}-lap episodes')
        axes[index].set_title(f'Command cap {cap}m/s'+(' (EXTRAPOLATION)' if cap == 6 else ' (recorded command range)'))
        for x, value in enumerate(completed):
            axes[index].text(x, value+.15, f'{value}/{count}', ha='center')
    fig.suptitle('Independent raw-Model8 response parameters; simulation only')
    fig.tight_layout(); path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160); plt.close(fig)


def enrich_and_plot(output):
    """Audit recorded rows; never tune dynamics or select a model from scores."""
    import shutil
    result = json.loads((output/'summary.json').read_text())
    profile = json.loads((output/'plant.json').read_text())
    if digest(output/'plant.json') != result['protocol']['plant_sha256']:
        raise ValueError('Frozen plant changed since evaluation')
    models = REPO/'src/f1tenth/results/imitation'
    for name, sha in result['protocol']['policy_sha256'].items():
        number = 9 if name == 'model9' else 8
        if digest(next(models.glob(f'{number}_*/sim2real/driving_policy.ts'))) != sha:
            raise ValueError('Evaluated policy changed')
    paired = {}
    for cap in (3, 6):
        student = json.loads((output/f'model9_cap{cap}.json').read_text())
        for comparator in ('model8_raw', 'model8_corrected'):
            file = output/f'{comparator}_cap{cap}.json'
            if not file.exists():
                continue
            baseline = json.loads(file.read_text())
            if len(baseline) != len(student) or len(student) != len(result['protocol']['seeds']):
                raise ValueError('Evaluation episode count mismatch')
            pairs = []
            for i, (a, b) in enumerate(zip(baseline, student)):
                if a['seed'] != b['seed'] or a['seed'] != result['protocol']['seeds'][i]:
                    raise ValueError('Evaluation seed mismatch')
                if not np.allclose(a['initial_pose'], b['initial_pose']):
                    raise ValueError('Evaluation starts mismatch')
                for row in (a, b):
                    if row['parameters'] != profile['parameters'] or row['required_laps'] != result['protocol']['laps']:
                        raise ValueError('Evaluation response/lap mismatch')
                    if row['speed_cap'] != cap:
                        raise ValueError('Evaluation cap mismatch')
                if a['outcome'] == b['outcome'] == 'complete':
                    pairs.append((a, b))
            paired[f'{comparator}_vs_model9_cap{cap}'] = dict(
                common_completed=len(pairs),
                comparator_lap_s=float(np.mean([a['elapsed_s']/a['required_laps'] for a, b in pairs])) if pairs else None,
                model9_lap_s=float(np.mean([b['elapsed_s']/b['required_laps'] for a, b in pairs])) if pairs else None)
    result['paired_all_comparators'] = paired
    result['audit'] = dict(frozen_plant_unchanged=True, frozen_policies_unchanged=True,
                          same_starts_parameters_caps_laps_verified=True)
    same_commands(profile, output)
    result['figure'] = f'reports/figures/{output.name}.png'
    result['same_commands_figure'] = f'reports/figures/{output.name}_same_commands.png'
    result['trajectory_figure'] = f'reports/figures/{output.name}_trajectories.png'
    shutil.copyfile(output/'same_commands.png', REPO/result['same_commands_figure'])
    plot_scores(result, REPO/result['figure'])
    plot_trajectories(result, output, REPO/result['trajectory_figure'])
    (output/'summary.json').write_text(json.dumps(result, indent=2)+'\n')
    (REPO/'reports'/f'{output.name}.json').write_text(json.dumps(result, indent=2)+'\n')
    print('[Audit]', json.dumps(paired), flush=True)


def plot_trajectories(result, output, path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from PIL import Image
    import yaml
    mapfile = REPO/'maps/qualifying_20261201/map.yaml'
    meta = yaml.safe_load(mapfile.read_text())
    image = np.flipud(np.asarray(Image.open(mapfile.parent/meta['image'])))
    x, y = meta['origin'][:2]; resolution = meta['resolution']
    extent = [x, x+image.shape[1]*resolution, y, y+image.shape[0]*resolution]
    fig, axes = plt.subplots(2, 1, figsize=(15, 13))
    for axis, cap in zip(axes, (3, 6)):
        axis.imshow(image, origin='lower', extent=extent, cmap='gray', vmin=0, vmax=255)
        for name, color in [('model8_raw', '#e48413'), ('model9', '#168acc'), ('model8_corrected', '#24944a')]:
            file = output/f'{name}_cap{cap}.json'
            if not file.exists():
                continue
            row = json.loads(file.read_text())[0]
            trace = np.asarray(row['trace'])
            axis.plot(trace[:, 1], trace[:, 2], lw=1., color=color, label=f'{name}: {row["outcome"]}', alpha=.85)
            if row['outcome'] == 'collision':
                axis.scatter(*trace[-1, 1:3], color=color, marker='x', s=100, zorder=5)
        axis.set_aspect('equal'); axis.set_xlabel('Map x [m]'); axis.set_ylabel('Map y [m]')
        axis.legend(fontsize=9); axis.set_title(f'Simulated trajectories, common start seed21000, command cap{cap}m/s'+
            (' (extrapolation)' if cap == 6 else ''))
    fig.suptitle('Fresh simulated LiDAR, independent raw-run response; NOT measured global trajectories')
    fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig)


if __name__ == '__main__':
    main()
