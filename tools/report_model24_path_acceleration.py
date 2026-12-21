"""Summarize all failed and surviving path-gate trials without survivor hiding."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'reports/data/model24_path_acceleration_20261208'
REFERENCE='driving_policy_exit_release'
LATEST=['path_rolling']

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def summarize(folder,name):
    refs={(f.parts[-3],int(f.stem)):json.loads(f.read_text()) for f in (folder/REFERENCE).glob('*/*/*.json')}
    rows=[];pairs=[];failures=[];worlds={}
    for f in sorted((folder/name).glob('*/*/*.json')):
        r=json.loads(f.read_text());key=(f.parts[-3],int(f.stem));b=refs[key]
        assert b['initial_pose']==r['initial_pose'] and b['parameters']==r['parameters']
        rows.append(r);d=dict(world=key[0],seed=key[1],reference_outcome=b['outcome'],candidate_outcome=r['outcome'])
        if b['outcome']==r['outcome']=='complete':
            x=float(np.mean(b['flying_lap_times_s']));y=float(np.mean(r['flying_lap_times_s']))
            d.update(reference_flying_lap_s=x,candidate_flying_lap_s=y,reduction_s=x-y,reduction_percent=100*(x-y)/x)
            pairs.append(d)
        else:
            d.update(elapsed_s=r['elapsed_s'],progress_laps=r['progress_laps'],terminal_xy_m=r['trace'][-1][1:3],episode=str(f.relative_to(ROOT)))
            failures.append(d)
        worlds.setdefault(key[0],[]).append(d)
    out=dict(conditions=len(rows),completed=sum(r['outcome']=='complete' for r in rows),
        collisions=sum(r['outcome']=='collision' for r in rows),
        all_trials_complete=bool(rows) and all(r['outcome']=='complete' for r in rows),
        reference_completed=sum(refs[(w,int(r['seed']))]['outcome']=='complete' for w,ds in worlds.items() for r in ds),
        mean_paired_flying_lap_reduction_s=float(np.mean([r['reduction_s'] for r in pairs])) if pairs else None,
        min_body_clearance_40hz_m=min(r['minimum_body_clearance_40hz_m'] for r in rows) if rows else None,
        failures=failures,pairs=pairs)
    out['worlds']={}
    for world,ds in worlds.items():
        good=[r for r in ds if 'reduction_s' in r]
        out['worlds'][world]=dict(conditions=len(ds),reference_completed=sum(r['reference_outcome']=='complete' for r in ds),
            completed=sum(r['candidate_outcome']=='complete' for r in ds),
            reference_flying_lap_s=float(np.mean([r['reference_flying_lap_s'] for r in good])) if good else None,
            candidate_flying_lap_s=float(np.mean([r['candidate_flying_lap_s'] for r in good])) if good else None,
            reduction_s=float(np.mean([r['reduction_s'] for r in good])) if good else None)
    return out

def main():
    import torch
    dev=DATA/'development';names=sorted(p.name for p in dev.iterdir() if p.is_dir() and p.name!=REFERENCE)
    rows={name:summarize(dev,name) for name in names}
    eligible=[name for name in LATEST if name in rows and rows[name]['conditions']==8 and rows[name]['all_trials_complete']
        and rows[name]['mean_paired_flying_lap_reduction_s']>0]
    selected=max(eligible,key=lambda n:rows[n]['mean_paired_flying_lap_reduction_s']) if eligible else None
    holdout={name:summarize(DATA/'heldout',name) for name in LATEST if (DATA/'heldout'/name).exists()}
    artifacts={}
    for name in names:
        p=DATA/f'candidates/{name}.ts';extra={'metadata.json':''};m=torch.jit.load(str(p),map_location='cpu',_extra_files=extra)
        meta=json.loads(extra['metadata.json']);artifacts[name]=dict(policy=str(p.relative_to(ROOT)),sha256=sha(p),
            acceleration_permission=meta['acceleration_permission'],inactive_bit_exact_passthrough=meta.get('inactive_path_bit_exact_passthrough',False))
        (p.with_suffix('.forward.txt')).write_text(m.code)
        (p.with_suffix('.evidence.txt')).write_text(m.evidence.code)
    audits={f.stem:json.loads(f.read_text()) for f in DATA.glob('*_recorded_audit.json')}
    diagnostic_file=DATA/'disabled_branch_diagnostic.json'
    diagnostic=json.loads(diagnostic_file.read_text()) if diagnostic_file.exists() else None
    disabled_trace_exact=None
    if (DATA/'path_disabled_diagnostic.npz').exists():
        disabled_trace_exact=bool(np.array_equal(np.load(DATA/'driving_policy_exit_release_diagnostic.npz')['trace'],np.load(DATA/'path_disabled_diagnostic.npz')['trace']))
    source_files=['tools/model24_path_acceleration.py','tools/replay_model24_path_acceleration.py',
        'tools/tests/test_model24_path_acceleration.py','tools/model24_exit_experiment.py',
        'src/f1tenth/evaluate_clearance_speed_caps.py','src/f1tenth/utils/clearance_rl.py',
        'reports/model24_exit_response_20261207.json']
    report=dict(finished_at=datetime.now().astimezone().isoformat(),
        purpose='Change local positive-acceleration recognition while retaining global3/6 limits and speed cap8',
        fixed=dict(speed_cap_mps=8.,normal_acceleration_mps2=3.,aligned_acceleration_max_mps2=6.,deceleration_mps2=6.,
            steering_controller_unchanged=True,neural_weights_unchanged=True,pre_rate_speed_target_logic_unchanged=True,
            external_ros_limiter=False),
        new_recognition=['Every neural path segment from1.2m to5m agrees with the near-path tangent; do not average away S bends.',
            'Finite-return LiDAR verifies an expanded body-width free corridor and current footprint margin.',
            'Visible preview covers at least5m and a speed-dependent braking reserve using explicit design assumptions.',
            'Velocity-dependent estimated yaw rate checks the car has actually straightened.',
            'Latest rolling candidate requires estimated speed>=2m/s to enter,>=1.5m/s to hold, excluding standing-start acceleration from this comparison.',
            '75ms entry confirmation; separate relaxed hold thresholds; no blind hold through a detected obstacle/missing required evidence.',
            'Only additional positive speed slew may change; otherwise the original action passes through bit exactly.'],
        protocol=dict(continuous_laps_per_trial=10,development_seeds=[408800,408801],
            worlds=['current','current_stress','old','old_stress'],paired_initial_pose_and_response=True,
            observations='Original simulator LiDAR, without added sensor missing-return stress',collision_checks_hz=40.,
            current_response='December7 effective-response fit; same simulator as prior normal3vs4 comparison'),
        development=rows,heldout=holdout,artifacts=artifacts,recorded_audits=audits,
        selected_development_candidate=selected,
        disabled_branch_control=diagnostic,disabled_control_full_10lap_trace_bit_exact=disabled_trace_exact,
        prototype_caution='path_strict/preview5/preview6/yaw_guard recomputed baseline speed even while inactive. A fixed-record audit found float-ULP differences; those results are retained but do not isolate pure classifier effects. path_isolated variants explicitly preserve inactive outputs, tested bit exactly.',
        planning_caution='b=3m/s² and response delay0.30s are gate-design assumptions, not newly measured braking limits. A straight free-space tube is not a full actuator/slip MPC rollout.',
        source_sha256={p:sha(ROOT/p) for p in source_files},
        physical_vehicle_validated=False,deployment_replaced=False,
        limitations=['Finite response-family simulation, not an all-track/real-car guarantee.',
            'Neural path estimates extend only5m; farther tube continuation is geometrically observed free space, not a known route.',
            'Fixed-record inference is not a counterfactual vehicle trajectory.',
            'Lap-time comparisons use matched successful trials and exclude standing-start laps; failed trials are separately retained.'])
    dest=ROOT/'reports/model24_path_acceleration_20261208.json';dest.write_text(json.dumps(report,indent=2)+'\n')
    print('Development',{n:(r['completed'],r['conditions'],r['mean_paired_flying_lap_reduction_s']) for n,r in rows.items()})
    print('Selected',selected,'heldout',{n:(r['completed'],r['conditions'],r['mean_paired_flying_lap_reduction_s']) for n,r in holdout.items()})
    print(dest)

if __name__=='__main__':main()
