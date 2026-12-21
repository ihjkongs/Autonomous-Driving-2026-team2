"""Report paired clearance/lap outcomes, including failed trials."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
from PIL import Image
import yaml
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'reports/data/model26_wall_entry_20261208'
NAME='vectorized18_h35'


def load(folder,name):
    return {(f.parts[-3],f.parts[-2],int(f.stem)):json.loads(f.read_text())
        for f in (folder/name).glob('*/*/*.json')}


def entry_gap(row):
    a=np.asarray(row['trace'])
    mask=(a[:,1]>13)&(a[:,2]>-.5)&(a[:,2]<1.5)&(np.cos(a[:,3])<-.55)
    return float(a[mask,7].min()) if mask.any() else None


def paired(baseline,candidate):
    pairs=[]
    assert baseline.keys()==candidate.keys()
    for key in sorted(baseline):
        b=baseline[key];c=candidate[key]
        assert b['initial_pose']==c['initial_pose'] and b['parameters']==c['parameters']
        assert b['required_laps']==c['required_laps']==10
        both=b['outcome']==c['outcome']=='complete'
        row=dict(world=key[0],cap=key[1],seed=key[2],reference_outcome=b['outcome'],candidate_outcome=c['outcome'],
            reference_progress_laps=b['progress_laps'],candidate_progress_laps=c['progress_laps'],
            reference_minimum_40hz_m=b['minimum_body_clearance_40hz_m'],candidate_minimum_40hz_m=c['minimum_body_clearance_40hz_m'],
            reference_entry_minimum_10hz_m=entry_gap(b),candidate_entry_minimum_10hz_m=entry_gap(c))
        if both:
            bv=float(np.mean(b['flying_lap_times_s']));cv=float(np.mean(c['flying_lap_times_s']))
            row.update(reference_flying_lap_s=bv,candidate_flying_lap_s=cv,extra_lap_s=cv-bv)
        pairs.append(row)
    good=[r for r in pairs if 'extra_lap_s' in r]
    by_world={}
    for world in ['current','current_stress','old','old_stress']:
        for cap in ['cap6','cap8']:
            rows=[r for r in pairs if r['world']==world and r['cap']==cap]
            if not rows:continue
            matched=[r for r in rows if 'extra_lap_s' in r]
            by_world[world+'/'+cap]=dict(conditions=len(rows),reference_completed=sum(r['reference_outcome']=='complete' for r in rows),
                candidate_completed=sum(r['candidate_outcome']=='complete' for r in rows),
                reference_flying_lap_s=float(np.mean([r['reference_flying_lap_s'] for r in matched])) if matched else None,
                candidate_flying_lap_s=float(np.mean([r['candidate_flying_lap_s'] for r in matched])) if matched else None,
                reference_minimum_40hz_m=min(r['reference_minimum_40hz_m'] for r in rows),candidate_minimum_40hz_m=min(r['candidate_minimum_40hz_m'] for r in rows),
                reference_entry_minimum_10hz_m=min(r['reference_entry_minimum_10hz_m'] for r in rows if r['reference_entry_minimum_10hz_m'] is not None),
                candidate_entry_minimum_10hz_m=min(r['candidate_entry_minimum_10hz_m'] for r in rows if r['candidate_entry_minimum_10hz_m'] is not None))
    return dict(conditions=len(pairs),reference_completed=sum(r['reference_outcome']=='complete' for r in pairs),
        candidate_completed=sum(r['candidate_outcome']=='complete' for r in pairs),
        paired_successful_conditions=len(good),mean_extra_lap_s=float(np.mean([r['extra_lap_s'] for r in good])) if good else None,
        reference_global_minimum_40hz_m=min(r['reference_minimum_40hz_m'] for r in pairs),
        candidate_global_minimum_40hz_m=min(r['candidate_minimum_40hz_m'] for r in pairs),
        failures=[r for r in pairs if r['reference_outcome']!='complete' or r['candidate_outcome']!='complete'],
        by_world=by_world,pairs=pairs)


def draw(report,folder):
    b=load(folder,'driving_policy')[('current','cap8',408940)]
    c=load(folder,NAME)[('current','cap8',408940)]
    spec=ROOT/'src/f1tenth/installation/maps/Qualifying_20261201/Qualifying_20261201_map.yaml'
    config=yaml.safe_load(spec.read_text());im=np.array(Image.open(spec.parent/config['image']).convert('L'))
    ox,oy,_=config['origin'];r=config['resolution'];extent=[ox,ox+im.shape[1]*r,oy,oy+im.shape[0]*r]
    fig,ax=plt.subplots(2,2,figsize=(13,9),constrained_layout=True)
    for a in ax[0]:
        a.imshow(im,cmap='gray',extent=extent,origin='upper',vmin=0,vmax=255)
        a.set_aspect('equal');a.set_xlabel('Map x (m)');a.set_ylabel('Map y (m)')
        for row,color,label in [(b,'#2d62a9','Model26 reference'),(c,'#e1731c','Predictive candidate')]:
            trace=np.array(row['trace']);start=sum(row['lap_times_s'][:8]);end=sum(row['lap_times_s'][:9])
            k=(trace[:,0]>=start)&(trace[:,0]<=end)
            a.plot(trace[k,1],trace[k,2],color=color,linewidth=1.8,label=label)
    ax[0,0].set_title('Paired simulated flying lap: same initial state/response')
    ax[0,0].legend(fontsize=8);ax[0,1].set_xlim(14.,18.8);ax[0,1].set_ylim(-2.2,1.6)
    ax[0,1].set_title('J-turn / straight entry (simulation)')
    groups=report['heldout']['by_world'];keys=['current/cap6','current/cap8','current_stress/cap6','current_stress/cap8']
    xx=np.arange(len(keys))
    for offset,color,label,prefix in [(-.18,'#2d62a9','Reference','reference'),(.18,'#e1731c','Candidate','candidate')]:
        ax[1,0].bar(xx+offset,[groups[k][prefix+'_entry_minimum_10hz_m']*100 for k in keys],.35,color=color,label=label)
        ax[1,1].bar(xx+offset,[groups[k][prefix+'_flying_lap_s'] for k in keys],.35,color=color,label=label)
    for a in ax[1]:a.set_xticks(xx,['Fit /6','Fit /8','Stress /6','Stress /8']);a.legend(fontsize=8)
    ax[1,0].set_ylabel('Minimum entry clearance (cm, sampled10Hz)');ax[1,0].set_title('Held-out starts: larger is better')
    ax[1,1].set_ylabel('Flying lap time (s; matched completed pairs)');ax[1,1].set_title('Held-out starts: smaller is faster')
    fig.suptitle('Frozen Model26 CNN + predictive clearance correction\nCalibrated-response simulation; no physical candidate validation')
    path=ROOT/'reports/figures/model26_predictive_clearance_20261208.png';fig.savefig(path,dpi=170);plt.close(fig)


def main():
    development=paired(load(DATA/'development','driving_policy'),load(DATA/'vectorized_development',NAME))
    heldout=paired(load(DATA/'heldout','driving_policy'),load(DATA/'heldout',NAME))
    alternatives={}
    base=load(DATA/'development','driving_policy')
    for name in ['predictive16_h30','predictive18_h35','predictive20_h30']:
        alternatives[name]=paired(base,load(DATA/'development',name))
    policy=DATA/'candidates'/f'{NAME}.ts'
    import torch
    extra={'metadata.json':''};torch.jit.load(str(policy),map_location='cpu',_extra_files=extra)
    source_files=['tools/model26_predictive_clearance.py','tools/model26_predictive_clearance_fast.py',
        'tools/analyze_model26_wall_entry.py','tools/check_model26_clearance_candidate.py','tools/report_model26_wall_entry.py',
        'tools/validate_model26_wall_entry_maps.py',
        'tools/tests/test_model26_predictive_clearance.py','tools/model24_exit_experiment.py',
        'src/f1tenth/evaluate_clearance_speed_caps.py','src/f1tenth/utils/clearance_rl.py','src/f1tenth/utils/response_learning.py',
        'reports/model24_exit_response_20261207.json']
    diagnosis=json.loads((ROOT/'reports/model26_wall_entry_diagnosis_20261208.json').read_text())
    wall_shifts=json.loads((DATA/'wall_shifts/summary.json').read_text())
    report=dict(finished_at=datetime.now().astimezone().isoformat(),
        purpose='Reduce turn-exit wall proximity while preserving Model26 neural weights and positive/negative speed slew settings',
        diagnosis=diagnosis,selected_candidate=NAME,policy=str(policy.relative_to(ROOT)),
        policy_sha256=hashlib.sha256(policy.read_bytes()).hexdigest(),metadata=json.loads(extra['metadata.json']),
        protocol=dict(development_seeds=[408800,408801],heldout_seeds=[408940,408941],
            worlds=['current','current_stress','old','old_stress'],speed_caps_mps=[6,8],continuous_laps=10,
            paired_initial_state_and_response=True,world_coordinates_never_policy_inputs=True,
            current='December7 effective-response fit',old='Earlier ERPM response fit',
            stress='Existing seeded response randomization strength1.25; not newly measured physical limits',
            collision_and_whole_track_gap_hz=40,entry_gap_trace_hz=10),
        development=development,heldout=heldout,alternatives=alternatives,wall_shifts=wall_shifts,
        combined_completion=dict(conditions=development['conditions']+heldout['conditions']+wall_shifts['results'][NAME]['conditions'],
            reference_completed=development['reference_completed']+heldout['reference_completed']+wall_shifts['results']['driving_policy']['completed'],
            candidate_completed=development['candidate_completed']+heldout['candidate_completed']+wall_shifts['results'][NAME]['completed']),
        laptop_preflight=json.loads((DATA/'laptop_vectorized_preflight.json').read_text()),
        physical_vehicle_validated=False,jetson_timing_validated=False,reference_replaced=False,
        reference_unchanged=diagnosis['reference_unchanged'],
        research_references=[dict(url='https://arxiv.org/abs/2102.11907',
            role='Predictive filtering concept only. Our finite sampled heuristic does not implement the paper invariant set / recursive feasibility proof.')],
        limitations=['Fixed real-scan corrections do not establish changed real trajectories.',
            '18cm is a cost threshold, not a guaranteed minimum body gap.',
            'Observed returns only: occluded walls, rolling acquisition and model mismatch remain.',
            'Response estimates reuse fitted speed/yaw proxies; no wheel-angle or independent ground-speed measurements.',
            'Vectorized predictor uses a total-change envelope for response saturation; evaluated separately from stepwise candidates.',
            'Lap times are simulation results; actual Model26 run mean18.133s is a different measurement.',
            'Laptop runtime results do not demonstrate Jetson40Hz timing; its earlier preflight failure remains unresolved.'],
        source_sha256={f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in source_files})
    for source in source_files:
        dst=DATA/'backup'/source;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/source,dst)
    (ROOT/'reports/model26_predictive_clearance_20261208.json').write_text(json.dumps(report,indent=2)+'\n')
    draw(report,DATA/'heldout')
    current=heldout['by_world']['current/cap8'];stress=heldout['by_world']['current_stress/cap8']
    guide=f'''모델26: 코너 출구 벽 접근을 줄이는 예측 보정 후보 — 2026-12-08

1. 결론과 현재 상태

기준 모델26의 신경망과 원본 파일을 보존한 채, 라이다로 짧은 미래의 차체 궤적을
검사하고 위험할 때만 조향을 수정하는 후보를 구현했다. 신경망 재학습은 하지 않았다.
새 공식 모델 번호나 실차 기본 정책으로 등록하지 않았다. 모델27도 사용하지 않는다.
실차 주행으로 접촉 제거를 확인한 상태는 아니다.

선택 후보:
  reports/data/model26_wall_entry_20261208/candidates/vectorized18_h35.ts
SHA256:
  {report['policy_sha256']}

2. 왜 가속 제한6을 먼저 건드리지 않았는가

기준 rosbag: drive_model24_exit_limit8_20261208_145201
기존 재생과 동일한 accepted scan/selected command를 이용해 검사했다.
문제의 코너 출구에서 차체-반사점 추정거리가12cm 미만인110개 샘플 모두,
재구성한 직선 가속 보정 게이트가 꺼져 있었다.
따라서 그 주행에서 벽에 가까워지는 일을 가속6 활성화의 직접 결과로 해석하기 어렵다.
조향 명령을 바꿔도 추정 바퀴 조향이 남는 지연, 늦은 반대 조향과 탈출 경로를
우선 다룬다. 실제 바퀴 각도 센서가 없으므로 기계적 원인을 확정한 것은 아니다.

지도 위 위치는 오프라인 정합의 추정값이다. 그림의 점이 벽 가까이 보인다는 사실만으로
실제 간격/충돌 시점을 단정하지 않았다. 원시 라이다에 가정한 차체 크기를 적용한
거리도 회전 스캔/센서 위치 오차의 영향을 받으며 음수라고 충돌을 확정하지 않는다.

3. 새 제어의 동작

입력: 기존과 같은4프레임 라이다, 실제 선택한 이전 명령, 시간 간격.
지도 좌표, SLAM 위치, 다음 프레임이나 시뮬레이터의 참 상태를 입력하지 않는다.
기존 모델26이 먼저 조향/속도 명령을 제안한다.
선택 명령 이력으로부터 추정한 조향/속도 응답을 이용해0.35초 뒤까지9개 차체 자세를
예측한다. 조향 지연/응답 시정수와 유효 미끄럼은 기존 실측 적합값을 사용한다.
7개의 가까운 조향 후보를 평가해, 관측한 벽과의 거리 비용과 기존 명령 변경 비용이
작은 후보를 고른다. 조향 범위±0.48rad와 변화율3.5rad/s를 계속 지킨다.
1080개 빔을6개씩 묶되 각 묶음의 가장 가까운 유효 반사점을 원래 각도로 보존한다.
30m 결측값은 벽으로 만들지 않는다. 보이지 않은 벽에 대한 보장은 없다.

18cm는 거리 비용을 부과하는 기준이다. 항상18cm 이상 떨어진다는 하한이 아니다.
행렬 계산 버전은 예측 구간 내 조향 포화의 총 변화량을 근사한다. 단계별 적분 버전과
별도의 파일로 저장하고 별도로 주행 검증했다. 실차 상태의 정확한 복제품은 아니다.

4. 유지한 설정

신경망 가중치: 비트 단위 동일.
속도 상한:6/8m/s로 각각 평가. 상한이 실제 도달 속도를 뜻하지 않는다.
기존 가속 명령 제한:3+3×기존 정렬 게이트, 즉3~6m/s².
감속 명령 제한:6m/s². ROS의 추가 limiter/response compensation/left assist 없음.
후보는 같은 입력/상태의 속도 명령을 그대로 사용한다. 조향이 달라지면 다음 라이다와
신경망 목표속도가 달라지므로 폐루프 주행의 속도/랩타임은 달라질 수 있다.
차량 gain3350, offset0, servo gain1, servo offset0.512를 바꾸지 않았다.

5. 비교 결과 — 모두 실차 응답을 반영한 시뮬레이션

개발16조건: 기준{development['reference_completed']}/16, 후보{development['candidate_completed']}/16에서10바퀴 연속 완주.
새 시작점16조건: 기준{heldout['reference_completed']}/16, 후보{heldout['candidate_completed']}/16에서10바퀴 연속 완주.
벽5cm 변형6조건: 기준{wall_shifts['results']['driving_policy']['completed']}/6, 후보{wall_shifts['results'][NAME]['completed']}/6에서10바퀴 연속 완주.
합계: 기준{report['combined_completion']['reference_completed']}/38, 후보{report['combined_completion']['candidate_completed']}/38.
두 가지 실차 응답 적합 모델, 응답 파라미터 흔들림, 상한6/8을 사용했다.
이는 유한한 시험 집합이다. 임의의 맵/센서 오차/실차 조건에 대한 성공 확률은 아니다.

새 시작점 / 최근 응답 / 상한8:
  평균 flying lap: {current['reference_flying_lap_s']:.3f} -> {current['candidate_flying_lap_s']:.3f}초.
  전체 최소 차체 간격(40Hz): {100*current['reference_minimum_40hz_m']:.2f} -> {100*current['candidate_minimum_40hz_m']:.2f}cm.
  직선 진입부 최소 간격(10Hz): {100*current['reference_entry_minimum_10hz_m']:.2f} -> {100*current['candidate_entry_minimum_10hz_m']:.2f}cm.
새 시작점 / 최근 응답 흔들림 / 상한8:
  직선 진입부 최소 간격(10Hz): {100*stress['reference_entry_minimum_10hz_m']:.2f} -> {100*stress['candidate_entry_minimum_10hz_m']:.2f}cm.
새 시작점 전체의 평균 랩타임 손실: {heldout['mean_extra_lap_s']:.3f}초.
이번 후보는 간격 확보가 우선이다. 벽 접근을 줄이면서 더 빨라졌다는 결과는 아니다.
실제 기준 주행의 평균18.133초와 위 시뮬레이션 랩타임을 직접 섞어 비교하면 안 된다.

6. 확인할 파일

전체 보고서: reports/model26_predictive_clearance_20261208.json
실측 진단: reports/model26_wall_entry_diagnosis_20261208.json
비교 그림: reports/figures/model26_predictive_clearance_20261208.png
실측 시간축: reports/figures/model26_wall_entry_diagnosis_20261208.png
개별10랩 결과/trace: reports/data/model26_wall_entry_20261208/
실험 당시 소스 복사: 같은 폴더의 backup/
단위 검사: tools/tests/test_model26_predictive_clearance.py

7. 재현 / 하드웨어 명령을 보내지 않는 검사

프로젝트 루트에서:
  source ~/venv/torch210/bin/activate
  python tools/check_model26_clearance_candidate.py \\
    --policy reports/data/model26_wall_entry_20261208/candidates/vectorized18_h35.ts \\
    --speed-cap 8 \\
    --output /tmp/model26_clearance_preflight.json

노트북에서 CPU/CUDA 오차 및40Hz 검사 통과. 그 결과를 Jetson 성능으로 해석하지 않는다.
Jetson에서 파일을 Git으로 받은 이후 위 검사를 해당 Jetson에서 통과해야 한다.
기존 Jetson p95 초과 문제는 이 작업으로 해결됐다고 확인한 상태가 아니다.
실차 기본 런치와 모델26 등록 파일은 교체하지 않았다.

8. 방법의 출처와 한계

https://arxiv.org/abs/2102.11907
학습 제어기의 제안을 미래 예측으로 검사한다는 predictive safety filtering 개념을
참고했다. 해당 논문의 불변 집합, 재귀적 실행 가능성, 안전 보장을 구현한 것은 아니다.
우리 구현은 관측한 라이다 반사점과 근사 응답을 이용하는 유한 후보 예측 보정이다.
실차의 동일 구간 반복 비교와 Jetson 지연 검증이 다음 확인 사항이다.
'''
    (ROOT/'docs/model26_predictive_clearance_guide.txt').write_text(guide)
    for name in ['development','heldout']:
        r=report[name];print(name,r['reference_completed'],r['candidate_completed'],'/',r['conditions'],
            'min',r['reference_global_minimum_40hz_m'],r['candidate_global_minimum_40hz_m'],'lapcost',r['mean_extra_lap_s'])
    print(json.dumps(heldout['by_world'],indent=2))


if __name__=='__main__':main()
