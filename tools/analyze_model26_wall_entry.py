"""Separate recorded wall proximity from the reconstructed acceleration gate.

Body-to-return distances use an assumed rectangular footprint and instantaneous
scans. Negative values are NOT proof of impact (rolling scan/body-frame errors).
"""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from model26_predictive_clearance import REFERENCE, REFERENCE_SHA

RECORD = ROOT.parent / 'drive_model24_exit_limit8_20261208_145201_analysis'
DATA = ROOT / 'reports/data/model26_wall_entry_20261208'


def intervals(mask):
    return np.flatnonzero(np.diff(np.r_[False, mask, False]) != 0).reshape(-1, 2)


def main():
    torch.set_num_threads(1)
    DATA.mkdir(parents=True, exist_ok=True)
    evidence = np.load(ROOT / 'reports/data/model24_path_acceleration_20261208/recorded_evidence.npz')
    u = np.load(RECORD / 'video_control_limits.npz')
    f = np.load(RECORD / 'straight_gate_factors.npz')
    scan = evidence['obs']; t = u['t']; n = len(t)
    angles = np.linspace(-2.35, 2.35, 1080)
    x = scan * np.cos(angles) + .13; y = scan * np.sin(angles)
    valid = (scan > .05) & (scan < 29.9)
    dx = abs(x) - .285; dy = abs(y) - .145
    gap = np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0)
    gap[~valid] = 30.
    nearest = gap.argmin(1); current = gap.min(1)
    rows = []
    # Regions label already recorded data only; never used by the new policy.
    entry = (f['map_x'] > 13) & (f['map_y'] > -.5) & (f['map_y'] < 1.5) & (np.cos(f['map_yaw']) < -.55)
    previous = np.vstack([[0., 0.], u['recorded_command'][:-1]])
    normalized = np.c_[previous[:, 0] / .48, previous[:, 1] / 4. - 1.].astype(np.float32)
    dt = np.r_[.025, np.diff(u['header_ns']) / 1e9].clip(.001, .1).astype(np.float32)
    replay = {}
    for name in ['predictive12_h30', 'predictive16_h45', 'predictive20_h45']:
        file = DATA / 'candidates' / (name + '.ts')
        model = torch.jit.load(str(file)).eval()
        commands = []; diagnostics = []; started = time.monotonic()
        with torch.inference_mode(), torch.jit.optimized_execution(False):
            for k in range(0, n, 64):
                sel = slice(k, k + 64)
                command, diagnostic = model.correct(torch.from_numpy(scan[sel]),
                    torch.from_numpy(u['hidden'][sel]), torch.from_numpy(u['replayed_command'][sel]).float(),
                    torch.from_numpy(normalized[sel]), torch.from_numpy(dt[sel]))
                commands.append(command.numpy()); diagnostics.append(diagnostic.numpy())
        commands = np.concatenate(commands); diagnostics = np.concatenate(diagnostics)
        replay[name] = (commands, diagnostics)
        np.savez_compressed(DATA / (name + '_fixed_record.npz'), t=t, commands=commands, diagnostic=diagnostics)
        print('Fixed-record correction', name, round(time.monotonic()-started, 1), 's', flush=True)
    for lo, hi in intervals(entry):
        if hi - lo < 5:
            continue
        i = lo + current[lo:hi].argmin()
        rows.append(dict(start_s=float(t[lo]), end_s=float(t[hi-1]), minimum_time_s=float(t[i]),
            minimum_body_to_return_proxy_m=float(current[i]),
            nearest_return_xy_m=[float(x[i, nearest[i]]), float(y[i, nearest[i]])],
            command_steering_rad=float(u['recorded_command'][i, 0]),
            command_speed_mps=float(u['recorded_command'][i, 1]),
            estimated_effective_steering_rad=float(u['hidden'][i, 48]),
            estimated_speed_mps=float(u['hidden'][i, 49]),
            reconstructed_acceleration_gate=float(u['speed_gate'][i]),
            candidate_diagnostic={name: dict(predicted_baseline_gap_m=float(d[i, 0]),
                predicted_selected_gap_m=float(d[i, 1]), steering_correction_rad=float(d[i, 4]))
                for name, (c, d) in replay.items()}))
    close = entry & (current < .12)
    report = dict(created_at=datetime.now().astimezone().isoformat(), source_bag=RECORD.name.rsplit('_analysis',1)[0],
        reference_sha256=REFERENCE_SHA, reference_unchanged=hashlib.sha256(REFERENCE.read_bytes()).hexdigest()==REFERENCE_SHA,
        entry_region_for_offline_labels_only=dict(x_min_m=13., y_m=[-.5, 1.5], heading='westward'),
        samples=n, close_entry_samples=int(close.sum()),
        close_entry_acceleration_boost_active_fraction=float(np.mean(u['speed_gate'][close] > .01)),
        events=rows,
        fixed_record_replay={name: dict(changed_steer_fraction=float(np.mean(abs(d[:,4])>1e-6)),
            changed_steer_fraction_on_entries=float(np.mean(abs(d[entry,4])>1e-6)),
            maximum_steering_correction_rad=float(abs(d[:,4]).max()),
            command_speed_bit_exact=bool(np.array_equal(c[:,1],u['replayed_command'][:,1].astype(np.float32))))
            for name,(c,d) in replay.items()},
        evidence='At the closest recorded entry samples, the reconstructed acceleration boost is off. The turn-exit steering/response must be addressed before attributing proximity to the6m/s2 acceleration mode.',
        limits=['Assumed .57x.29m body and .13m LiDAR offset; negative distance to a return is not a verified impact.',
            'Map poses/regions are offline estimates; scan/command evidence does not depend on their absolute accuracy.',
            'The effective steering and acceleration gate are reconstructed, not measured wheel angle or logged gate telemetry.',
            'Counterfactual commands on frozen scans are not changed vehicle trajectories.',
            'Response-aware sampled filtering is inspired by predictive safety filtering, but has no recursive feasibility or collision-avoidance certificate.'],
        research_reference='https://arxiv.org/abs/2102.11907', physical_vehicle_validated=False)
    (ROOT/'reports/model26_wall_entry_diagnosis_20261208.json').write_text(json.dumps(report,indent=2)+'\n')
    fig, ax = plt.subplots(3, 1, figsize=(12, 8), sharex=True, constrained_layout=True)
    selected = (t >= 82.) & (t <= 90.)
    ax[0].plot(t[selected], current[selected], label='Body-to-return proxy (recorded scan)')
    ax[0].axhline(.12, color='tomato', linestyle='--', label='12cm diagnostic threshold')
    ax[0].set_ylabel('m'); ax[0].legend()
    ax[1].plot(t[selected], u['recorded_command'][selected,0],label='Recorded steering command')
    ax[1].plot(t[selected],u['hidden'][selected,48],label='Estimated effective steering (not measured)')
    c,d = replay['predictive16_h45']
    ax[1].plot(t[selected],c[selected,0],label='Candidate on fixed scans',alpha=.8)
    ax[1].set_ylabel('rad');ax[1].legend()
    ax[2].plot(t[selected],u['acceleration_limit'][selected],label='Reconstructed acceleration limit')
    ax[2].set_ylabel('m/s²'); ax[2].set_xlabel('Recorded bag time (s)'); ax[2].legend()
    fig.suptitle('Model26 reference: turn-exit proximity precedes straight acceleration\nFixed-record diagnostics; candidate curve is not a driven trajectory')
    figure=ROOT/'reports/figures/model26_wall_entry_diagnosis_20261208.png'
    fig.savefig(figure,dpi=160);plt.close(fig)
    print(json.dumps({k: report[k] for k in ['close_entry_samples','close_entry_acceleration_boost_active_fraction','fixed_record_replay']},indent=2))


if __name__ == '__main__':
    main()
