"""Finalize an8m/s experiment report from frozen results, without retraining."""
import hashlib
import json
from pathlib import Path

import numpy as np

from train_response_policy import REPO


def main():
    run = next((REPO/'src/f1tenth/results/imitation').glob('10_*'))
    file = run/'sim2real/deployment.json'
    result = json.loads(file.read_text())
    policy = run/'sim2real/driving_policy.ts'
    if hashlib.sha256(policy.read_bytes()).hexdigest() != result['sha256']:
        raise ValueError('Frozen policy changed')
    software = json.loads((run/'software_checks.json').read_text())
    audit = json.loads((run/'speed_command_audit.json').read_text())
    base = json.loads((run/'base_comparison_audit.json').read_text())
    if software['artifact_sha256'] != result['sha256'] or audit['policy_sha256'] != result['sha256']:
        raise ValueError('Software/command audit belongs to another model')
    primary = run/'evaluation/independent_raw8_erpm'
    a = json.loads((primary/'model10_cap6.json').read_text())
    b = json.loads((primary/'model10_cap8.json').read_text())
    exact = all(np.array_equal(x['trace'], y['trace']) for x, y in zip(a, b))
    groups = result['results']
    model9 = next(run.parent.glob('9_*'))
    def expert_lap(directory):
        rows = [json.loads(p.read_text()) for p in (directory/'data/base').glob('*/episode.json')]
        return float(np.mean([r['elapsed_s']/r['required_laps'] for r in rows]))
    reference = groups['independent_raw8_erpm/model9_cap6']['mean_lap_s']
    variant = groups['independent_raw8_erpm/model10_cap8']['mean_lap_s']
    result.update(software_checks=software, speed_command_audit=audit, base_comparison_audit=base,
        selected_checkpoint_uses_dagger=result['selection']['selected_stage'] > 0,
        closed_loop_simulation_passed=all(g['completed']==g['episodes'] for g in groups.values()),
        recommendation='Experimental comparison only; no speed/reliability improvement over Model9 established.',
        interpretation=dict(cap6_cap8_trajectories_exactly_equal=exact,
            primary_lap_delta_s=variant-reference,
            primary_lap_delta_percent=(variant/reference-1.)*100.,
            command_ceiling8_never_active_in_primary_test=audit['fraction_raw_speed_above6']==0.,
            expert_mean_lap_speedup_s=expert_lap(model9)-expert_lap(run),
            causal_limit='Different output normalization and a single training seed also affect learned weights. Do not attribute the small slowdown uniquely to the speed ceiling.'),
        figure='reports/figures/model10_response_8mps_training_20261204.png',
        speed_figure='reports/figures/model10_response_8mps_speed_choice_20261204.png')
    software['measured_during_parallel_cpu_rollouts'] = True
    plot_speed_choice(result, run)
    file.write_text(json.dumps(result, indent=2)+'\n')
    (REPO/'reports/model10_response_8mps_training_20261204.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result['interpretation'], indent=2))


def plot_speed_choice(result, run):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    model9 = next(run.parent.glob('9_*'))
    fig, axes = plt.subplots(3, 1, figsize=(13, 12))
    for name, directory, color in [('Model9 expert cap6', model9, '#69777e'),
                                     ('Model10 expert cap8', run, '#d58327')]:
        labels = np.concatenate([np.load(p)['actions'][:, 1] for p in (directory/'data/base').glob('*/episode.npz')])
        axes[0].hist(labels, bins=np.linspace(0, 8, 160), density=True, cumulative=True,
                     histtype='step', linewidth=1.8, color=color, label=name)
    axes[0].axvline(6, ls='--', color='#b94440', label='Old6m/s ceiling')
    axes[0].set_xlim(0, 8); axes[0].set_ylim(0, 1.02)
    axes[0].set_xlabel('Expert speed command [m/s]'); axes[0].set_ylabel('Cumulative fraction of labels')
    fraction = result['teacher_labels']['model10']['fraction_command_above6']*100
    axes[0].set_title(f'{fraction:.3f}% of new expert labels exceed 6 m/s'); axes[0].legend()
    for name, label, color in [('model9_cap6', 'Model9, cap6', '#69777e'),
                                ('model10_cap8', 'Model10, cap8', '#d58327')]:
        row = json.loads((run/f'evaluation/independent_raw8_erpm/{name}.json').read_text())[0]
        trace = np.asarray(row['trace']); trace = trace[trace[:, 0] <= 25.]
        axes[1].plot(trace[:, 0], trace[:, 6], label=label, color=color)
        axes[2].plot(trace[:, 0], trace[:, 4], label=label, color=color)
    for axis in axes[1:]:
        axis.axhline(6, ls='--', lw=1., color='#b94440', label='6m/s')
        axis.axhline(8, ls=':', lw=1., color='#777777', label='8m/s')
        axis.set_ylim(0, 8.3); axis.set_xlabel('Simulation time [s], common start21000'); axis.legend()
    axes[1].set_ylabel('Applied speed command [m/s] (10Hz plot)')
    audit = result['speed_command_audit']
    axes[1].set_title(f'All {audit["evaluation_samples"]:,} policy steps separately audited: Model 10 maximum raw command {audit["max_raw_command_speed_mps"]:.3f} m/s')
    axes[2].set_ylabel('Simulated vehicle speed [m/s]')
    for axis in axes:
        axis.grid(alpha=.2)
    fig.suptitle('An 8 m/s-cap policy does not necessarily choose 8 m/s\nIndependent ERPM response surrogate; simulation only, high-speed extrapolation')
    fig.tight_layout(); fig.savefig(REPO/result['speed_figure'], dpi=160); plt.close(fig)


if __name__ == '__main__':
    main()
