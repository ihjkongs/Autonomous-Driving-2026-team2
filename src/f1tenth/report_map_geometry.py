"""Plot and document the frozen Model24 map-position validation."""
from collections import defaultdict
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
import numpy as np
from PIL import Image
from scipy.ndimage import label
from ruamel.yaml import YAML

from train_clearance_rl import MAP, REPO, sha
from utils.body_clearance import RasterBodyClearance


def load_raster(case):
    path = Path(case['map_yaml'])
    spec = YAML(typ='safe').load(path.read_text())
    occupied = np.asarray(Image.open(path.parent/spec['image']).convert('L')) <= 128
    h, w = occupied.shape
    x, y = spec['origin'][:2]
    r = float(spec['resolution'])
    return occupied, [x, x+w*r, y, y+h*r]


def overview(cases, output):
    old, extent = load_raster(cases[0])
    fig, axes = plt.subplots(5, 3, figsize=(18, 14), layout='constrained')
    for ax, case in zip(axes.ravel(), cases):
        image, _ = load_raster(case)
        colors = np.where(old, 0, 1).astype(int)
        colors[image & ~old] = 2
        colors[old & ~image] = 3
        ax.imshow(colors[::-1], origin='lower', extent=extent,
                  cmap=ListedColormap(['#17212e', '#f5f7fb', '#f06c57', '#36a8d1']),
                  vmin=0, vmax=3, interpolation='nearest')
        audit = case['geometry_audit']
        ax.set_title(case['id']+'\nboundary change max '+f"{audit['boundary_hausdorff_sampled_m']*100:.1f}cm", fontsize=10)
        ax.set_aspect('equal'); ax.set_xticks([]); ax.set_yticks([])
    fig.suptitle('Model24 | frozen wall-position tests\nRed: new occupied cells; blue: newly free cells. No policy or original-map edits.', fontsize=15)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=180)
    plt.close(fig)


def plot_results(report, output):
    cases = report['protocol']['cases']
    fig, axes = plt.subplots(2, 2, figsize=(17, 10), layout='constrained')
    x = np.arange(len(cases))
    labels = [c['id'].replace('_corner', '').replace('_walls', '') for c in cases]
    for row, world in enumerate(['primary', 'stress']):
        for j, cap in enumerate([6, 8]):
            stats = [report['results'][f"{c['id']}/{world}/cap{cap}"] for c in cases]
            offset = (j-.5)*.35
            counts = [s['completed'] for s in stats]
            axes[row, 0].bar(x+offset, counts, width=.33,
                             color=['#258b78', '#4874ce'][j], label=f'cap {cap}m/s')
            times = [s['mean_lap_s'] if s['mean_lap_s'] is not None else np.nan for s in stats]
            axes[row, 1].plot(x, times, 'o-', label=f'cap {cap}m/s')
        for col in [0, 1]:
            axes[row, col].set_xticks(x, labels, rotation=65, ha='right', fontsize=8)
            axes[row, col].legend()
            axes[row, col].grid(axis='y', alpha=.2)
        axes[row, 0].set_ylim(0, 6.7)
        axes[row, 0].set_ylabel('Completed 10-lap trials /6')
        axes[row, 0].set_title(world+(' | base response, no added noise' if row == 0 else ' | varied responses +8mm Gaussian noise'))
        axes[row, 1].set_ylabel('Mean lap seconds, successful trials only')
        axes[row, 1].set_title('Lap time must be read alongside failures')
    fig.suptitle('Model24 | map geometry only, frozen policy | paired starts and parameters\n360 trials, up to10 continuous laps each; ResponseSim, not physical validation', fontsize=14)
    fig.savefig(output, dpi=180)
    plt.close(fig)


def failure_examples(report, output):
    failures = report['failures']
    if not failures:
        return
    selected = []
    used = set()
    for failure in failures:
        key = (failure['case'], failure['world'])
        if key not in used:
            selected.append(failure)
            used.add(key)
        if len(selected) == 6:
            break
    fig, axes = plt.subplots(2, 3, figsize=(17, 10), layout='constrained')
    case_lookup = {case['id']: case for case in report['protocol']['cases']}
    old, _ = load_raster(report['protocol']['cases'][0])
    audit_file = REPO/'reports/model24_map_geometry_failure_audit_20261205.json'
    audits = {r['episode_file']: r for r in json.loads(audit_file.read_text())['results']} if audit_file.exists() else {}
    for ax, failure in zip(axes.ravel(), selected):
        case = case_lookup[failure['case']]
        image, extent = load_raster(case)
        row = json.loads((REPO/failure['episode_file']).read_text())
        trace = np.asarray(row['trace'])
        colors = np.where(old, 0, 1).astype(int)
        colors[image & ~old] = 2
        colors[old & ~image] = 3
        ax.imshow(colors[::-1], origin='lower', extent=extent,
            cmap=ListedColormap(['#17212e', '#f5f7fb', '#f06c57', '#36a8d1']), vmin=0, vmax=3)
        # Compare with the exact same seed and response on the unchanged map.
        baseline = REPO/report['episodes_directory']/'00cm_unchanged'/row['world']/f"cap{int(row['command_speed_cap_mps'])}"/f"{row['seed']}.json"
        ref = json.loads(baseline.read_text())
        reference = np.asarray(ref['trace'])
        ax.plot(reference[:, 1], reference[:, 2], color='#36a8d1', alpha=.5, label='unchanged-map run')
        ax.plot(trace[:, 1], trace[:, 2], color='#ee7557', lw=1.5, label='changed-map run')
        ax.scatter(*trace[-1, 1:3], color='#c92c3e', marker='x', s=90, label='failure / stop')
        approach_speed = trace[-2, 4]
        label_text = 'termination'
        audit = audits.get(failure['episode_file'])
        if audit and audit['native_ttc_events']:
            state = np.array(audit['native_ttc_events'][-1]['pre_ttc_state'])
            approach_speed = state[3]
            angle = state[4]
            corners = np.array([[.285, .145], [.285, -.145], [-.285, -.145], [-.285, .145], [.285, .145]])
            rotation = np.array([[np.cos(angle), np.sin(angle)], [-np.sin(angle), np.cos(angle)]])
            corners = corners @ rotation + state[:2]
            ax.plot(corners[:, 0], corners[:, 1], color='#9e2540', lw=1.7)
            label_text = 'body contact' if audit['confirmed_body_contact_at_termination'] else 'native TTC stop'
        x, y = trace[-1, 1:3]
        ax.set_xlim(x-2.2, x+2.2); ax.set_ylim(y-2.2, y+2.2)
        ax.set_aspect('equal')
        ax.set_title(f"{row['case']} | {row['world']} cap{row['command_speed_cap_mps']:g}\n"
                     f"{row['progress_laps']:.2f} laps, approach {approach_speed:.2f}m/s | {label_text}", fontsize=10)
    for ax in axes.ravel()[len(selected):]:
        ax.axis('off')
    axes.ravel()[0].legend(fontsize=8)
    fig.suptitle('Illustrative failures | body contact OR native imminent-contact stop at40Hz\nTrajectories share the same starting pose and fitted response; maps differ.', fontsize=14)
    fig.savefig(output, dpi=180)
    plt.close(fig)


def main():
    path = REPO/'reports/model24_map_geometry_20261205.json'
    manifest = REPO/'reports/data/model24_map_geometry_20261205/maps_manifest.json'
    cases = json.loads(manifest.read_text())
    overview(cases, REPO/'reports/figures/model24_map_geometry_variants_20261205.png')
    if not path.exists():
        return
    report = json.loads(path.read_text())
    centerline = np.loadtxt(MAP.parent/'Qualifying_20261201_centerline.csv', delimiter=',')[:, :2]
    corridor = {}
    for case in cases:
        image, extent = load_raster(case)
        components, _ = label(~image[::-1])
        ix = np.floor((centerline[:, 0]-extent[0])/.05).astype(int)
        iy = np.floor((centerline[:, 1]-extent[2])/.05).astype(int)
        ids = components[iy, ix]
        corridor[case['id']] = dict(original_centerline_sample_count=len(ids),
            samples_in_occupied_cells=int(np.sum(ids == 0)),
            distinct_free_components_on_original_centerline=len(set(ids.tolist())-{0}),
            topological_only_not_kinematic_feasibility=True)
    episodes = []
    for file in sorted((REPO/report['episodes_directory']).rglob('*.json')):
        episodes.append(json.loads(file.read_text()))
    references = {(r['world'], r['command_speed_cap_mps'], r['seed']): r
                  for r in episodes if r['case'] == '00cm_unchanged'}
    reference = references[('primary', 8., 266000)]
    first_lap = np.asarray(reference['trace'])
    first_lap = first_lap[first_lap[:, 0] <= reference['lap_times_s'][0]]
    fixed_path = {}
    for case in cases:
        geometry = RasterBodyClearance(case['map_yaml'])
        gaps = geometry.distance(first_lap[:, 1:3], first_lap[:, 3])
        fixed_path[case['id']] = dict(reference_seed=266000, world='primary', cap=8.,
            trace_sampling_hz=10, first_lap_only=True, sampled_poses=len(gaps),
            minimum_body_gap_m=float(gaps.min()), overlapping_or_touching_poses=int(np.sum(gaps <= 1e-9)),
            interpretation='Geometric scoring of unchanged-map path; not a physical rollout or policy evaluation')
    paired = defaultdict(lambda: defaultdict(int))
    points = []
    for row in episodes:
        if row['case'] == '00cm_unchanged':
            continue
        ref = references[(row['world'], row['command_speed_cap_mps'], row['seed'])]
        key = f"{int(round(row['nominal_wall_displacement_m']*100)):02d}cm/{row['world']}/cap{int(row['command_speed_cap_mps'])}"
        if ref['outcome'] == 'complete':
            outcome = 'both_complete' if row['outcome'] == 'complete' else 'reference_complete_variant_failed'
        else:
            outcome = 'reference_failed_variant_complete' if row['outcome'] == 'complete' else 'both_failed'
        paired[key][outcome] += 1
        if row['outcome'] != 'complete':
            last = row['trace'][-1]
            points.append(dict(case=row['case'], world=row['world'], cap=row['command_speed_cap_mps'],
                               seed=row['seed'], x=last[1], y=last[2], speed_mps=last[4],
                               progress_laps=row['progress_laps'], baseline_outcome=ref['outcome']))
    report.update(paired_outcomes=dict(paired), failure_locations=points, corridor_topology_audit=corridor,
                  fixed_reference_path_geometry_check=fixed_path,
                  report_generator_sha256=sha(Path(__file__)))
    note = 'Occupied raster speckles remain obstacles; the inward stress also expands small occupied features in the corridor. This is not a surveyed physical-wall deformation model.'
    if note not in report['limitations']:
        report['limitations'].append(note)
    audit_file = REPO/'reports/model24_map_geometry_failure_audit_20261205.json'
    if audit_file.exists():
        audit = json.loads(audit_file.read_text())
        report['pre_native_ttc_failure_audit'] = dict(report=str(audit_file.relative_to(REPO)),
            sha256=sha(audit_file), failures_audited=audit['failures_audited'],
            confirmed_body_contact_at_termination=audit['confirmed_body_contact_at_termination'],
            native_ttc_only_at_termination=audit['native_ttc_only_at_termination'],
            all_replays_exact=audit['all_replays_exact'])
    path.write_text(json.dumps(report, indent=2)+'\n')
    plot_results(report, REPO/'reports/figures/model24_map_geometry_results_20261205.png')
    failure_examples(report, REPO/'reports/figures/model24_map_geometry_failures_20261205.png')
    print(json.dumps(report['amplitude_results'], indent=2))


if __name__ == '__main__':
    main()
