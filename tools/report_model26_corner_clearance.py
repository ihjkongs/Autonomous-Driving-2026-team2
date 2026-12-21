"""Compare baseline, all-track guard and one-corner guard without hiding scope."""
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

from model26_corner_clearance import ROOT,GLOBAL,LANDMARKS,START,END
from report_model26_wall_entry import load,paired

DATA=ROOT/'reports/data/model26_corner_clearance_20261208'
PRIOR=ROOT/'reports/data/model26_wall_entry_20261208'


def main():
    development=paired(load(PRIOR/'development','driving_policy'),load(DATA/'development','jturn_only'))
    heldout=paired(load(PRIOR/'heldout','driving_policy'),load(DATA/'heldout','jturn_only'))
    localities={};rows_all=[]
    for group in ['development','heldout']:
        rows=list(load(DATA/group,'jturn_only').values());rows_all+=rows
        localities[group]=dict(conditions=len(rows),
            active_outside_true_target_envelope=sum(r['locality']['active_outside_true_target_envelope'] for r in rows),
            changed_outside_true_target_envelope=sum(r['locality']['changed_outside_true_target_envelope'] for r in rows),
            active_frames=sum(r['locality']['active_frames'] for r in rows),
            changed_frames=sum(r['locality']['changed_frames'] for r in rows))
    b=load(PRIOR/'heldout','driving_policy');g=load(PRIOR/'heldout','vectorized18_h35');c=load(DATA/'heldout','jturn_only')
    comparison=[]
    for world in ['current','current_stress','old','old_stress']:
        for cap in ['cap6','cap8']:
            keys=[k for k in b if k[:2]==(world,cap) and b[k]['outcome']==g[k]['outcome']==c[k]['outcome']=='complete']
            if not keys:continue
            detail={}
            for name,values in [('reference',b),('global',g),('corner',c)]:
                times=[float(np.mean(values[k]['flying_lap_times_s'])) for k in keys]
                gaps=[]
                for k in keys:
                    a=np.array(values[k]['trace']);mask=(a[:,1]>13)&(a[:,2]>-.5)&(a[:,2]<1.5)&(np.cos(a[:,3])<-.55)
                    gaps.append(float(a[mask,7].min()))
                detail[name]=dict(flying_lap_s=float(np.mean(times)),entry_minimum_10hz_m=min(gaps))
            comparison.append(dict(world=world,cap=cap,matched_conditions=len(keys),**detail))
    file=DATA/'candidates/jturn_only.ts';manifest=json.loads(file.with_suffix('.json').read_text())
    sources=['tools/model26_corner_clearance.py','tools/evaluate_model26_corner_clearance.py',
        'tools/replay_model26_corner_clearance.py','tools/report_model26_corner_clearance.py',
        'tools/tests/test_model26_corner_clearance.py','tools/check_model26_clearance_candidate.py']
    report=dict(created_at=datetime.now().astimezone().isoformat(),
        objective='Apply additional clearance steering only at the J-turn immediately before the longest upper straight',
        policy=str(file.relative_to(ROOT)),policy_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
        metadata=manifest['metadata'],development=development,heldout=heldout,locality=localities,
        baseline_global_local_comparison=comparison,
        fixed_record=json.loads((DATA/'fixed_record.json').read_text()),
        laptop_preflight=json.loads((DATA/'laptop_preflight.json').read_text()),
        laptop_preflight_during_parallel_simulation=json.loads((DATA/'laptop_preflight_under_simulation_load.json').read_text()),
        runtime_inputs='Current/past LiDAR, previous selected command and dt; embedded independent Dec1 map-run descriptors',
        baseline_and_global_policy_replaced=False,neural_weights_unchanged=True,
        route_region=dict(start_m=START,end_m=END,meaning='Short approach, J-turn and early exit alignment'),
        physical_vehicle_validated=False,jetson_timing_validated=False,
        source_sha256={s:hashlib.sha256((ROOT/s).read_bytes()).hexdigest() for s in sources},
        limitations=['Exact passthrough is conditional on the estimated region; true place can be misidentified.',
            'Closed-loop locality scoring uses simulator pose only for evaluation, never as controller input.',
            'Offline real-map alignment is approximate, not centimeter ground truth.',
            'No additional correction outside the region does not imply an identical downstream trajectory: a changed exit state can propagate.',
            'This qualifying-map-specific candidate does not retain the earlier map-independent input assumptions.',
            'Only the requested corner is treated; minimum clearance at other corners can remain as small as the baseline.',
            'Simulation repetition and laptop timing do not establish real-vehicle success or Jetson latency.'])
    for s in sources:
        dest=DATA/'backup'/s;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/s,dest)
    (ROOT/'reports/model26_corner_clearance_20261208.json').write_text(json.dumps(report,indent=2)+'\n')
    draw(b,g,c)
    main_case=next(r for r in comparison if r['world']=='current' and r['cap']=='cap8')
    completion=sum(r['outcome']=='complete' for r in rows_all)
    guide=f'''모델26 특정 J턴 전용 벽 간격 보정 후보 — 2026-12-08

요청 반영
기존 전 구간 보정 후보는 비교용으로 보존한다. 이번 후보는 가장 긴 상단 직선 바로
앞의 J턴에만 추가 조향 보정을 허용한다. 일반 코너/하단 직선은 모델26 명령을 통과시킨다.
모델26의 신경망, 속도 명령 생성, 가속3~6/감속6 제한과 차량 캘리브레이션은 유지한다.

선택 파일
  reports/data/model26_corner_clearance_20261208/candidates/jturn_only.ts
  SHA256: {report['policy_sha256']}
원본 모델26과 앞선 전 구간 보정 파일은 덮어쓰지 않았다. 공식 모델 번호를 추가하지 않았다.

어떻게 그 코너만 구별하나
12월1일 맵 제작 주행에서 저장한 라이다 특징을244개 장소 구간으로 묶어 내장한다.
현재/과거 라이다와 이전 명령으로 이동량을 추정해 장소 확률을 갱신한다.
맵 제작 기준 경로 거리 {START}~{END}m, 즉 J턴 진입 직전부터 출구 정렬까지의 짧은 구간을
선택한다. 벽에 접근한 뒤에만 켜면 늦을 수 있어 짧은 진입 여유를 포함한다.
장소 확률95% 이상이75ms 지속돼야 켜고, 유지 확률80%/추정 분산1m/패턴 오차0.25 등
조건이 무너지거나 범위를 벗어나면 즉시 추가 보정을 끈다. 앞이 가까워졌다는 이유만으로
회피 보정을 꺼 버리는 조건은 넣지 않았다.

이제 이 후보는 알려진 퀄리파잉 맵용이다. 지도 유래 정보를 쓰며, 다른 트랙에서 같은
모양의 코너를 자동으로 모두 보정하는 전 구간 후보와 구분해야 한다.
외부 SLAM 위치/ERPM/수동 초기 위치는 요구하지 않는다. 이전 모델27의 가속 판정을
적용한 것은 아니다. 모델26의 가속·감속 명령 제한은 그대로 유지한다.

정확히 무엇이 변하나
장소 인식이 확실하고 해당 J턴일 때에만0.35초 차체 궤적 예측과7개 조향 후보 검사를 한다.
같은 입력/상태에서 구간 밖 두 명령 성분과 부모 제어 상태는 비트 단위로 동일하다.
속도 성분은 해당 구간 안에서도 같은 입력의 모델26과 동일하다.
실제 주행은 J턴 탈출 위치가 바뀌면 그 뒤 라이다와 신경망 출력도 달라질 수 있으므로,
다른 구간의 궤적까지 과거 주행과 완전히 같다는 의미는 아니다.
장소 인식 자체가 잘못될 가능성은 남는다. 불확실할 때에는 부모 모델로 복귀한다.

검증 결과
개발16조건과 새 시작점16조건에서 각각10바퀴 연속 주행: 후보 {completion}/32조건 완주.
시뮬레이터의 참 위치로 사후 채점한 다른 코너 추가 조향 변경:
  {sum(r['changed_outside_true_target_envelope'] for r in localities.values())}프레임.
실차 기록8001프레임의 고정 입력 재생에서도 지정 범위 밖 추가 조향 변경은0프레임.
고정 기록 재생은 변경된 명령으로 실제 차가 달린 결과가 아니다.

최근 실차 응답 설정 / 속도 상한8 / 새 시작점2개 / flying lap:
                    기준26       전 구간 보정     이번 J턴 전용
  평균 랩타임       {main_case['reference']['flying_lap_s']:.3f}초       {main_case['global']['flying_lap_s']:.3f}초       {main_case['corner']['flying_lap_s']:.3f}초
  진입 최소 간격   {100*main_case['reference']['entry_minimum_10hz_m']:.2f}cm        {100*main_case['global']['entry_minimum_10hz_m']:.2f}cm        {100*main_case['corner']['entry_minimum_10hz_m']:.2f}cm
간격은0.57x0.29m 차체와 벽 픽셀 간10Hz 샘플 거리다. 실차에서 측정한 간격이 아니다.
다른 코너의 최소 간격은 개선 대상이 아니므로 전체 최소 간격은 작게 남을 수 있다.

결과 파일
  reports/model26_corner_clearance_20261208.json
  reports/figures/model26_corner_clearance_20261208.png
  reports/data/model26_corner_clearance_20261208/fixed_record.json
  reports/data/model26_corner_clearance_20261208/development/
  reports/data/model26_corner_clearance_20261208/heldout/

코드를 바꿀 위치
  tools/model26_corner_clearance.py: START/END, CornerPlace의 장소 신뢰 조건.
  tools/model26_predictive_clearance_fast.py: 벽 간격 예측/후보 비용(전 구간 후보 원본).
수치를 바꾼 파일은 새 후보로 export하고 다시 검증한다. 기준26 파일은 수정하지 않는다.

Jetson에서 하드웨어 명령 없이 검사 — 파일을 Git으로 받은 이후
  source ~/venv/torch210/bin/activate
  python tools/check_model26_clearance_candidate.py \\
    --policy reports/data/model26_corner_clearance_20261208/candidates/jturn_only.ts \\
    --fixture reports/data/model26_corner_clearance_20261208/preflight_corner_scans.npz \\
    --speed-cap 8 \\
    --output /tmp/model26_corner_preflight.json
노트북은 병렬 시뮬레이션 중 p95가28.5ms로25ms를 초과한 측정도 있었다. 그 기록도 보존했다.
시뮬레이션 작업을 종료한 후에는 p95가8.3ms로 통과했다. 부하 영향을 무시하면 안 된다.
노트북의 통과 결과를 Jetson의 추론 시간으로 해석하지 않는다. 실차 기본 정책은 교체하지 않았다.
'''
    (ROOT/'docs/model26_corner_clearance_guide.txt').write_text(guide)
    print('completion',completion,'/32','outside corrections',sum(r['changed_outside_true_target_envelope'] for r in localities.values()))
    print(json.dumps(comparison,indent=2))


def draw(b,g,c):
    key=('current','cap8',408940)
    spec=ROOT/'src/f1tenth/installation/maps/Qualifying_20261201/Qualifying_20261201_map.yaml'
    info=yaml.safe_load(spec.read_text());im=np.array(Image.open(spec.parent/info['image']).convert('L'))
    ox,oy,_=info['origin'];r=info['resolution'];extent=[ox,ox+im.shape[1]*r,oy,oy+im.shape[0]*r]
    fig,ax=plt.subplots(1,2,figsize=(13,5),constrained_layout=True)
    for a in ax:
        a.imshow(im,cmap='gray',extent=extent,origin='upper',vmin=0,vmax=255);a.set_aspect('equal')
        for data,color,label in [(b,'#2d62a9','Reference26'),(g,'#aaa','All-track correction'),(c,'#e1731c','J-turn-only correction')]:
            row=data[key];trace=np.array(row['trace']);t0=sum(row['lap_times_s'][:8]);t1=sum(row['lap_times_s'][:9])
            mask=(trace[:,0]>=t0)&(trace[:,0]<=t1)
            a.plot(trace[mask,1],trace[mask,2],c=color,lw=1.6,label=label)
        events=np.array(c[key]['locality']['all_change_events'])
        if events.size:
            a.scatter(events[:,1],events[:,2],s=7,color='#a32430',label='Additional correction applied',zorder=5)
        a.set_xlabel('Map x (m)');a.set_ylabel('Map y (m)')
    ax[0].set_title('Only one place enables additional steering correction');ax[0].legend(fontsize=7)
    ax[1].set_xlim(15.,18.7);ax[1].set_ylim(-2.,1.3);ax[1].set_title('Requested J-turn and straight entry')
    fig.suptitle('Same frozen Model26 neural weights / original acceleration and braking\nCalibrated-response simulation; true pose used for scoring only')
    fig.savefig(ROOT/'reports/figures/model26_corner_clearance_20261208.png',dpi=170);plt.close(fig)


if __name__=='__main__':main()
