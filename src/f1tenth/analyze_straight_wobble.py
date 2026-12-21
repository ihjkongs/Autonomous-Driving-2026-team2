"""Read-only diagnosis of the model8 cap6 trial; never changes vehicle settings.

Requires the cached extraction from analyze_response_drive.py. Timestamp matches
use scan headers; bag arrival times are used only for plotting and speed replay.
Open-front windows are diagnostic examples, not globally localized track labels.
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'src/f1tenth_ros/f1tenth_stack'))
from f1tenth_stack.response_compensation import ResponseCompensator
from f1tenth_stack.speed_limiter import SpeedLimiter


def summary(a):
    a = np.asarray(a)
    a = a[np.isfinite(a)]
    return dict(count=len(a), mean=float(a.mean()), min=float(a.min()),
                max=float(a.max()), p95=float(np.quantile(a, .95)))


def match(z):
    targets = ['_agent_nominal_command', '_drive']
    lookup = {k: {int(h): i for i, h in enumerate(z[k+'_headers'])}
              for k in targets}
    ids = [i for i, h in enumerate(z['_agent_prediction_headers'])
           if all(int(h) in lookup[k] for k in targets)]
    result = [z['_agent_prediction'][ids]]
    for k in targets:
        result.append(z[k][[lookup[k][int(z['_agent_prediction_headers'][i])]
                               for i in ids]])
    return result


def reversals(a, deadband=.02):
    previous, count = 0, 0
    for value in a:
        sign = 1 if value > deadband else -1 if value < -deadband else 0
        if sign:
            count += bool(previous and previous != sign)
            previous = sign
    return count


def main(analysis, output):
    output = output.resolve()
    z = dict(np.load(analysis/'extracted.npz'))
    obs = dict(np.load(analysis/'observations.npz'))
    motion = np.load(analysis/'lidar_motion.npy')
    info = json.loads((analysis/'extraction.json').read_text())
    profile_path = ROOT/'src/f1tenth_ros/f1tenth_stack/config/response_compensation_model8_20261203.json'
    profile = json.loads(profile_path.read_text())
    pred, nominal, drive = match(z)
    if not len(pred) or np.any(np.diff(pred[:, 0]) > .25):
        raise ValueError('Expected one continuous active trial')
    core = z['core']
    kst = timezone(timedelta(hours=9))
    absolute = lambda t: datetime.fromtimestamp(info['start_unix_ns']/1e9+t, kst).isoformat()
    windows = []
    for lo, hi, label in [(65.24, 66.61, 'open-front oscillating interval'),
                           (64.5, 67., 'wider straight-entry interval'),
                           (67., 68.3, 'subsequent faster interval'),
                           (122.9, 124.1, 'later repeated open-front example')]:
        keep = (pred[:, 0] >= lo) & (pred[:, 0] <= hi)
        t, raw, applied = pred[keep, 0], pred[keep], drive[keep]
        selected_motion = motion[(motion[:, 0] >= lo) & (motion[:, 0] <= hi)
                                  & (motion[:, 5] < .04) & (motion[:, 7] < 40)]
        raw_tv = np.sum(abs(np.diff(raw[:, 1])))/(t[-1]-t[0])
        applied_tv = np.sum(abs(np.diff(applied[:, 1])))/(t[-1]-t[0])
        windows.append(dict(label=label, bag_seconds=[lo, hi],
            start_kst=absolute(lo), end_kst=absolute(hi),
            samples=int(keep.sum()), raw_steer_deg=summary(np.rad2deg(raw[:, 1])),
            applied_steer_deg=summary(np.rad2deg(applied[:, 1])),
            raw_steering_reversals_deadband_0p02rad=reversals(raw[:, 1]),
            raw_total_variation_rad_per_s=float(raw_tv),
            applied_total_variation_rad_per_s=float(applied_tv),
            total_variation_ratio=float(applied_tv/raw_tv),
            raw_speed_mps=summary(raw[:, 2]),
            largest_adjacent_raw_speed_change_mps=float(max(abs(np.diff(raw[:, 2])))),
            final_speed_mps=summary(applied[:, 2]),
            erpm3350_speed_mps=summary(np.interp(t, core[:, 0], core[:, 8]/3350.)),
            front_sector_p10_m=summary(np.interp(t, z['t'], obs['front'])),
            lidar_yaw_rate_radps=summary(selected_motion[:, 9])))

    # Fixed recorded policy outputs: this isolates slew arithmetic only. It does
    # not predict changed scans, steering, motor current, collisions or lap time.
    replays = []
    raw_pred = z['_agent_prediction']
    for acceleration in [2., 3., 4.]:
        limiter = SpeedLimiter(acceleration, 3.)
        compensator = ResponseCompensator(profile, 6., acceleration, 3.,
                                         experimental_max_speed=6.)
        out = []
        for t, steering, speed in raw_pred:
            target = limiter.update(min(speed, 6.), t)
            out.append(compensator.update(steering, target, t)[1])
        out = np.asarray(out)
        row = dict(acceleration_mps2=acceleration, deceleration_mps2=3.,
                   final_command_mps=summary(out))
        if acceleration == 2.:
            ids = np.searchsorted(raw_pred[:, 0], pred[:, 0])
            residual = out[ids]-drive[:, 2]
            row['recorded_command_speed_rmse_mps'] = float(np.sqrt(np.mean(residual**2)))
        replays.append(row)

    policy = ROOT/'src/f1tenth/results/imitation/8_bc_cnn_qualifying_6mps_dagger_avgpool4_270pts_4frames/sim2real/driving_policy.ts'
    import torch
    extra = {'metadata.json': ''}
    module = torch.jit.load(str(policy), map_location='cpu', _extra_files=extra)
    metadata = json.loads(extra['metadata.json'])
    # Exported/frozen TorchScript inlines the physical scaling constants.
    # Keep its code and constants as evidence rather than expecting attributes.
    embedded_code = module.code
    embedded_constants = {k: float(v) for k, v in
                          module.code_with_constants[1].const_mapping.items()}
    active = (core[:, 0] >= pred[0, 0]) & (core[:, 0] <= pred[-1, 0])
    fast = raw_pred[:, 2] > 5.5
    edges = np.flatnonzero(np.diff(np.r_[False, fast, False].astype(int)))
    durations = [raw_pred[b-1, 0]-raw_pred[a, 0] for a, b in edges.reshape(-1, 2)]
    report = dict(source_bag=info['bag'], source_database_sha256=info['database_sha256'],
        extraction_sha256=hashlib.sha256((analysis/'extracted.npz').read_bytes()).hexdigest(),
        policy_sha256=hashlib.sha256(policy.read_bytes()).hexdigest(),
        policy_forward_code=embedded_code, policy_constants=embedded_constants,
        profile_sha256=hashlib.sha256(profile_path.read_bytes()).hexdigest(),
        aligned_predictions=len(pred), diagnostic_windows=windows,
        active_run=dict(raw_speed_mps=summary(pred[:, 2]),
                        final_command_mps=summary(drive[:, 2]),
                        erpm3350_speed_mps=summary(core[active, 8]/3350.),
                        duty_fraction=summary(core[active, 7]),
                        battery_voltage=summary(core[active, 9]),
                        motor_current_a=summary(core[active, 3]),
                        fault_codes=np.unique(core[active, 16]).astype(int).tolist(),
                        raw_speed_above_5p5_fraction=float(fast.mean()),
                        longest_raw_speed_above_5p5_s=float(max(durations))),
        fixed_input_speed_replay=replays,
        speed_8_feasibility=dict(model_embedded_max_speed_mps=metadata['max_speed'],
            response_experimental_code_max_mps=6.,
            response_identification_data_max_mps=profile['max_input_speed_mps'],
            assumed_calibration_gain=3350., assumed_calibration_offset=0.,
            target8_corresponds_to_erpm=3350.*8., local_yaml_erpm_ceiling=30000.,
            local_yaml_ceiling_speed_equivalent_mps=30000./3350.,
            hardware_top_speed_mps=None,
            theoretical_example=dict(entry_exit_speed_mps=3., target_mps=8.,
                assumed_acceleration_mps2=2., assumed_braking_mps2=3.,
                accelerate_distance_m=(8.**2-3.**2)/(2*2.),
                decelerate_distance_m=(8.**2-3.**2)/(2*3.),
                note='Hypothetical constant ground acceleration; command slew is not a physical deceleration measurement. Excludes latency, cruise and margin.')),
        findings=[
            'Raw model output already alternates before response compensation.',
            'Recorded applied steering increases raw steering variation; local LiDAR yaw also alternates.',
            'Measured speed-target fluctuations and slew limits inhibit acceleration; they do not prove all loss is caused by wobble.',
            'Both training and real scan cadence are approximately 40Hz, not an established factor-of-two history mismatch.',
            'Motor speed saturation was not established; no recorded faults and peak duty is low. Configured firmware duty/current/ramp limits are unknown.'
        ],
        limitations=[
            'Windows chosen after inspecting this record; not unbiased track-wide straight detection.',
            'No accepted global map pose for this drive. Open-front distance alone does not establish a safe route or usable straight length.',
            'Steering degrees are commands, not measured wheel angles. Local undeskewed ICP yaw has registration error.',
            'No independent ground-speed measurement. Telemetry gaps can hide peaks and transients.',
            'Fixed-input replay cannot establish stable higher-speed closed-loop performance.',
            'No vehicle, profile, learned model or launch configuration changed.'
        ])
    output.parent.mkdir(parents=True, exist_ok=True)
    figure = output.with_suffix('.png')
    plt.rcParams.update({'font.family': 'Noto Sans CJK JP', 'axes.unicode_minus': False})
    fig, axes = plt.subplots(4, 1, figsize=(14, 10), sharex=True)
    lo, hi = 64.5, 69.2
    keep = (pred[:, 0] >= lo) & (pred[:, 0] <= hi)
    t = pred[keep, 0]
    axes[0].plot(t, np.rad2deg(pred[keep, 1]), label='모델 원출력', color='#3978ba')
    axes[0].plot(t, np.rad2deg(drive[keep, 1]), label='보정 후 실제 전송 명령', color='#d7523d', alpha=.85)
    axes[0].set_ylabel('조향 명령 [도]'); axes[0].axhline(0, color='#888', lw=.7)
    axes[1].plot(t, pred[keep, 2], label='모델 목표속도', color='#888', alpha=.8)
    axes[1].plot(t, nominal[keep, 2], label='가감속 제한 후', color='#3978ba')
    axes[1].plot(t, drive[keep, 2], label='최종 명령', color='#d7523d')
    axes[1].plot(t, np.interp(t, core[:, 0], core[:, 8]/3350.), label='ERPM/3350 환산속도', color='#149a80')
    axes[1].set_ylabel('속도 [m/s]')
    good = (motion[:, 0] >= lo) & (motion[:, 0] <= hi) & (motion[:, 5] < .04) & (motion[:, 7] < 40)
    axes[2].plot(motion[good, 0], motion[good, 9], '.-', label='라이다 ICP 추정 회전속도', color='#8868b4')
    axes[2].axhline(0, color='#888', lw=.7); axes[2].set_ylabel('회전속도 [rad/s]')
    axes[3].plot(t, np.interp(t, z['t'], obs['front']), label='정면 ±10° 거리 10백분위', color='#149a80')
    axes[3].set_ylabel('전방 거리 [m]'); axes[3].set_ylim(0, 6)
    for ax in axes:
        ax.axvspan(65.24, 66.61, color='#f7c66d', alpha=.18)
        ax.grid(alpha=.2); ax.legend(loc='upper left', fontsize=9, ncol=2)
        ax.set_xlim(lo, hi)
    axes[-1].set_xlabel('로스백 시작 후 시간 [s] (음영: 대표 직선 진동 구간)')
    fig.suptitle('모델 8 마지막 실차 기록: 원출력 진동 + 조향 보정 증폭 + 속도 출렁임\n명령·환산속도·지역 회전 추정의 비교이며, 전역 궤적/실제 바퀴 조향각 측정은 아님', fontsize=13)
    fig.tight_layout(); fig.savefig(figure, dpi=150); plt.close(fig)
    report['figure'] = str(figure.relative_to(ROOT))
    output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(report=str(output), figure=str(figure),
                         first_window=windows[0], replay=replays), indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--analysis', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    main(args.analysis, args.output)
