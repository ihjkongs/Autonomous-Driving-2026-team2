"""Paired cap8 ten-lap experiment: normal acceleration3 vs4, straight6/braking6.

Frozen CNN, geometry, steering and speed targets; no deployment replacement.
The closed-loop simulator supplies fresh scans after each selected action.
"""
import argparse
from collections import deque
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import torch

from export_model24_exit import export

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'src/f1tenth/results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real'
REFERENCE=BASE/'driving_policy_exit_release.ts'
DATA=ROOT/'reports/data/model24_normal_acceleration_20261208'
REPORT=ROOT/'reports/model24_normal_acceleration_20261208.json'

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def prepare():
    torch.set_num_threads(1)
    extra={'metadata.json':''};original=torch.jit.load(str(REFERENCE),map_location='cpu',_extra_files=extra).eval()
    metadata=json.loads(extra['metadata.json'])
    expected='4e389ebf9ce19b8d012f124bb5641d3e07c1a1cf7b15b885ec35486c69ddbde4'
    assert sha(REFERENCE)==expected and not hasattr(original,'path_consensus')
    options=dict(blend=original.blend,preview=original.preview,boost=original.boost,
        auxiliary_blend=original.auxiliary_blend,motion_feedback=original.motion_feedback,
        persistence=original.persistence,envelope=original.envelope,
        straight_acceleration=original.straight_acceleration,braking_preview=original.braking_preview,
        release_fast=original.release_fast,path_consensus=False)
    assert options==dict(blend=1.,preview=.06,boost=1.,auxiliary_blend=0.,motion_feedback=0.,persistence=.08,envelope=0.,straight_acceleration=6.,braking_preview=0.,release_fast=True,path_consensus=False)
    rebuilt=DATA/'candidates/rebuilt_normal3.ts';candidate=DATA/'candidates/normal4_straight6_decel6.ts'
    for file,acc in [(rebuilt,3.),(candidate,4.)]:
        export(file,**options,normal_acceleration=acc)
        # Match the exact deployment input contract, with experimental metadata.
        loaded=torch.jit.load(str(file),map_location='cpu').eval()
        info=dict(metadata,experiment='normal_acceleration_ablation',physical_vehicle_validated=False,
            acceleration_schedule=dict(normal_mps2=acc,aligned_corridor_max_mps2=6.,formula=f'{acc}+(6-{acc})*speed_gate'),
            internal_command_rates=dict(steering_radps=3.5,acceleration_mps2=acc,deceleration_mps2=6.),
            parent_policy_sha256=expected,neural_weights_unchanged=True,simulation_candidate_only=True)
        info['controller']=dict(metadata['controller'],normal_acceleration_mps2=acc)
        torch.jit.save(loaded,str(file),_extra_files={'metadata.json':json.dumps(info)})
    m3=torch.jit.load(str(rebuilt)).eval();m4=torch.jit.load(str(candidate)).eval()
    for other in [m3,m4]:
        assert original.base.state_dict().keys()==other.base.state_dict().keys()
        for k,v in original.base.state_dict().items():assert torch.equal(v,other.base.state_dict()[k])
    scans=np.load(BASE/'preflight_exit_scans.npz')['scans'].astype(np.float32)
    h=torch.zeros(1,1,59);history=deque(maxlen=4);previous=torch.tensor([[0.,-1.]])
    changed=0;checks=0;max_formula_error=0.;max_default_error=0.
    with torch.inference_mode(),torch.jit.optimized_execution(False):
        for k,scan in enumerate(scans):
            if not history:history.extend([scan]*4)
            else:history.append(scan)
            x=torch.from_numpy(np.concatenate(history))[None];dt=torch.tensor([[.025]])
            y,hnext=original(x,h,previous,dt);y3,h3=m3(x,h,previous,dt)
            assert torch.equal(y,y3) and torch.equal(hnext,h3)
            for speed in [0.,2.,4.,6.,8.]:
                selected=previous.clone();selected[:,1]=speed/4.-1.
                ya,ha=m3(x,h,selected,dt);yb,hb=m4(x,h,selected,dt)
                assert torch.equal(ha,hb) and torch.equal(ya[:,0],yb[:,0])
                raw,_=m3.base.targets(x);goal=(raw[:,1]*.97).clamp(0,8)
                front=x.reshape(-1,4,1080)[:,-1,527:553].amin(-1)
                safe=(6.*(front-.9).clamp_min(0.)).sqrt().clamp(0,8)
                gate=ha[0,:,54];goal=goal+torch.relu(safe-goal)*gate
                for normal,actual in [(3.,ya),(4.,yb)]:
                    limit=normal+(6.-normal)*gate
                    expected_speed=torch.maximum(torch.tensor(speed)-6.*dt[0],torch.minimum(torch.tensor(speed)+limit*dt[0],goal))
                    max_formula_error=max(max_formula_error,float(abs(actual[:,1]-expected_speed).max()))
                assert float(yb[:,1]-ya[:,1])>=-1e-6
                assert float(yb[:,1]-ya[:,1])<=.025001
                changed+=int(float(yb[:,1]-ya[:,1])>1e-6);checks+=1
            h=hnext;previous=torch.stack([y[:,0]/.48,y[:,1]/4.-1.],1)
    assert max_formula_error<1e-6 and changed>0
    audit=dict(reference_sha256=expected,candidate_sha256=sha(candidate),neural_weights_bit_exact=True,
        default_rebuild_bit_exact_frames=len(scans),same_input_steering_and_state_bit_exact_cases=checks,
        speed_changed_cases=changed,max_speed_formula_error_mps=max_formula_error,
        formula_reference='3+3*speed_gate',formula_candidate='4+2*speed_gate',
        changed_only='Normal positive command acceleration; corridor gate, steering, speed target, straight maximum6 and braking6 unchanged')
    (DATA/'preflight.json').write_text(json.dumps(audit,indent=2)+'\n')
    print('PREFLIGHT',json.dumps(audit),flush=True)
    return candidate,audit

def finish(candidate,audit):
    results=json.loads((DATA/'episodes/summary.json').read_text());paired={};failures=[]
    for world in ['current','current_stress','old','old_stress']:
        differences=[];a_all=[];b_all=[]
        for seed in range(408800,408804):
            a=json.loads((DATA/f'episodes/{REFERENCE.stem}/{world}/cap8/{seed}.json').read_text())
            b=json.loads((DATA/f'episodes/{candidate.stem}/{world}/cap8/{seed}.json').read_text())
            assert a['initial_pose']==b['initial_pose'] and a['parameters']==b['parameters']
            a_all.append(a);b_all.append(b)
            if b['outcome']!='complete':
                before=b['trace'][-2]
                failures.append(dict(world=world,seed=seed,outcome=b['outcome'],elapsed_s=b['elapsed_s'],progress_laps=b['progress_laps'],
                    reference_outcome=a['outcome'],terminal_xy_m=b['trace'][-1][1:3],
                    previous_logged_state=dict(time_s=before[0],speed_mps=before[4],steering_command_rad=before[5],speed_command_mps=before[6],body_clearance_m=before[7]),
                    terminal_state_note='Native collision handling zeros speed/yaw; use the last preterminal sample for motion diagnostics. Collision is a simulator criterion, not a real-car impact measurement.',
                    candidate_episode=str((DATA/f'episodes/{candidate.stem}/{world}/cap8/{seed}.json').relative_to(ROOT))))
            if a['outcome']==b['outcome']=='complete':
                va=float(np.mean(a['flying_lap_times_s']));vb=float(np.mean(b['flying_lap_times_s']))
                differences.append(dict(seed=seed,reference_flying_lap_s=va,candidate_flying_lap_s=vb,
                    reduction_s=va-vb,reduction_percent=100*(va-vb)/va))
        paired[world]=dict(conditions=4,reference_completed=sum(a['outcome']=='complete' for a in a_all),
            candidate_completed=sum(a['outcome']=='complete' for a in b_all),matched_successful_conditions=len(differences),
            reference_flying_lap_s=float(np.mean([d['reference_flying_lap_s'] for d in differences])) if differences else None,
            candidate_flying_lap_s=float(np.mean([d['candidate_flying_lap_s'] for d in differences])) if differences else None,
            reduction_s=float(np.mean([d['reduction_s'] for d in differences])) if differences else None,
            reduction_percent=float(np.mean([d['reduction_percent'] for d in differences])) if differences else None,
            reference_min_body_clearance_m=min(a['minimum_body_clearance_40hz_m'] for a in a_all),
            candidate_min_body_clearance_m=min(a['minimum_body_clearance_40hz_m'] for a in b_all),pairs=differences)
    sources=['tools/export_model24_exit.py','tools/model24_exit_experiment.py','src/f1tenth/evaluate_clearance_speed_caps.py',
        'src/f1tenth/utils/clearance_rl.py','src/f1tenth/utils/response_learning.py',
        'reports/model24_exit_response_20261207.json','src/f1tenth/installation/maps/Qualifying_20261201/Qualifying_20261201_map.yaml']
    report=dict(finished_at=datetime.now().astimezone().isoformat(),purpose='Cap8: isolate normal command acceleration3 versus4 before changing straight recognition',
        preflight=audit,settings=dict(speed_cap_mps=8.,normal_acceleration_mps2=[3.,4.],aligned_straight_acceleration_mps2=6.,deceleration_mps2=6.,steering_slew_radps=3.5,
            straight_recognition_unchanged=True,speed_target_logic_unchanged=True,external_ros_limiter=False),
        protocol=dict(required_continuous_laps=10,seeds=list(range(408800,408804)),paired_initial_poses_and_response=True,
            worlds=['current','current_stress','old','old_stress'],current_response='December7 identified effective response',
            stress='Previously defined parameter randomization strength1.25; same randomized plant for each pair',
            observations='Original simulator LiDAR; no added missing-return stress',collision_checks_hz=40.,
            source_sha256={s:sha(ROOT/s) for s in sources}),
        paired=paired,results=results,candidate_failures=failures,
        completion_summary=dict(reference_completed=sum(d['reference_completed'] for d in paired.values()),candidate_completed=sum(d['candidate_completed'] for d in paired.values()),conditions_per_policy=16,laps_required_per_condition=10),
        interpretation='Normal acceleration4 is faster by roughly0.07..0.10s per flying lap on matched successful cases, but fails one current-response stress case that normal3 completes. Do not promote on lap time alone.',
        physical_vehicle_validated=False,deployment_replaced=False,
        limitations=['Finite simulation evidence, not a real-car collision guarantee.',
            'Normal and stress cases reuse the same effective-response model family; not independent physical vehicles.',
            'No new current/voltage/tyre physics identified by raising a command-rate limit.',
            'Flying-lap means exclude the standing-start lap; failed trials remain visible and are excluded only from matched lap-time means.'])
    REPORT.write_text(json.dumps(report,indent=2)+'\n')
    print('PAIRED',json.dumps(paired,indent=2),flush=True);print('REPORT',REPORT,flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workers',type=int,default=6);p.add_argument('--prepare-only',action='store_true');args=p.parse_args()
    candidate,audit=prepare()
    if args.prepare_only:return
    subprocess.run([sys.executable,str(ROOT/'tools/model24_exit_experiment.py'),'--output',str(DATA/'episodes'),
        '--policies',str(REFERENCE),str(candidate),'--seeds','4','--seed-start','408800','--laps','10','--caps','8',
        '--worlds','current','current_stress','old','old_stress','--workers',str(args.workers)],cwd=ROOT,check=True)
    finish(candidate,audit)

if __name__=='__main__':main()
