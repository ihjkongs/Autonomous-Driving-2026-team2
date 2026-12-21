"""Engineering report, offline playback and Jetson bundle for the selected variant."""
from datetime import datetime
from pathlib import Path
import base64
import hashlib
import html
import json
import tarfile
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'reports/data/model24_exit_20261207'
DOC=ROOT/'docs/model24_exit_20261207'
MODEL=ROOT/'src/f1tenth/results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real'


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_rows(directory):
    return [json.loads(f.read_text()) for f in sorted(directory.glob('*.json'))]


def optional_audit(folder):
    rows=[]
    for f in sorted((DATA/folder).rglob('*.json')):
        value=json.loads(f.read_text())
        if isinstance(value,dict) and 'outcome' in value:rows.append(value)
    groups={}
    for r in rows:
        group=Path(r.get('map_file','')).parent.name if 'map_file' in r else Path(r['policy']).stem
        groups.setdefault(group,[]).append(r)
    return {name:dict(trials=len(rr),completed=sum(r['outcome']=='complete' for r in rr),
        outcomes={k:sum(r['outcome']==k for r in rr) for k in sorted({r['outcome'] for r in rr})}) for name,rr in groups.items()}


def runbook():
    return '''모델24 코너 탈출 제어 시험 사용법 / 2026-12-07

이 파일의 명령은 새 별도 버전을 실행한다. 모델24의 신경망 가중치는 그대로다.
기존35% 조향 감쇠 실험과 구분하여 drive_model24_exit_* 이름으로 기록한다.
실차에서의 흔들림 감소와 랩타임 향상은 아직 확인되지 않았다.

1. GitHub를 통한 업데이트

노트북에서 커밋·푸시한 새 정책·설정·검사 파일을 젯슨에서 받는다.
모델 파일도 Git에 포함되어 있으므로 별도 파일 전송과 압축 해제는 필요하지 않다.
젯슨의 기존 차량 launch와 수동 key_teleop을 먼저 종료한다.

Jetson SSH 터미널:
cd /home/team2/Autonomous-Driving-2026-team2
git status --short --branch
git pull --ff-only origin main
git log -1 --oneline

main 브랜치에서 실행한다. 이번 업데이트는 기존 vesc.yaml을 수정하지 않는다.
pull이 로컬 변경 충돌로 중단되면 출력 내용을 확인하며, reset/clean으로 변경을 지우지 않는다.

2. Jetson SSH 터미널: 모델 검사

cd /home/team2/Autonomous-Driving-2026-team2
bash tools/model24_exit_test.sh check 6

현재 모델24를 실행했던 환경을 사용한다. 새 ROS 노드 코드는 없고 모델·설정 경로를
직접 지정하므로 이번 업데이트만을 위한 colcon 재빌드는 필요하지 않다.
check는 모터 명령을 발행하지 않는다. Jetson의 실제 CUDA 추론 시간도 검사한다.
검사에서 보여주는 캘리브레이션은3350.0 /0.0 /1.0 /0.512이어야 한다.
각각 ERPM gain /ERPM offset /servo gain /servo offset이다.

3. Jetson SSH 터미널3개를 사용

기존 차량 launch와 key_teleop을 종료한 상태에서 시작한다.

터미널A — 차량·라이다·모델 실행
cd /home/team2/Autonomous-Driving-2026-team2
bash tools/model24_exit_test.sh drive 6

Policy ready 및 Waiting for keyboard 메시지가 나올 때까지 기다린다.

터미널B — 실제 설정과 로스백 기록
cd /home/team2/Autonomous-Driving-2026-team2
bash tools/model24_exit_test.sh record 6

출력되는 ROS bag 경로를 확인하고, 기록이 시작된 다음에 출발한다.

터미널C — 시작·정지
cd /home/team2/Autonomous-Driving-2026-team2
bash tools/model24_exit_test.sh keyboard

l: 출발 / s: 정지. 키보드 heartbeat가 끊기면 기존 정지 기능이 동작한다.
종료할 때는 s로 정지하고, B에서 Ctrl+C로 기록을 마친 다음 A를 Ctrl+C로 종료한다.

4. 상한8 시험

이번32개 응답 조건 검증은 상한6·8을 모두 포함한다. 실차 최고속도를 검증한 것은 아니다.
상한8로 재실행하려면 A의 drive6과 B의 record6을 각각 아래 명령으로 바꾼다.
기존 launch와 기록을 먼저 종료하고 새 이름으로 기록한다.

bash tools/model24_exit_test.sh drive 8
bash tools/model24_exit_test.sh record 8

5. 기록 구분

~/drive_model24_exit_limit6_날짜시각/          : 실제 ROS bag
~/drive_model24_exit_limit6_날짜시각_settings/ : 정책 해시, 설정, 실행 중 파라미터, 발행 노드 정보

최근 bag 경로 확인:
ls -dt ~/drive_model24_exit_limit6_* | grep -v '_settings$'

평가할 사항은 긴 직선 초입의 큰 좌우 조향 반전, 같은 구간의 속도 회복,
J턴의 벽 여유, 한 바퀴 전체의 시간이다. 게인3350은 고정해 비교한다.

6. 원래35% 버전 비교

새 launch를 종료하고 기존 명령을 쓰면 이전 비교 버전을 실행할 수 있다.
bash tools/model24_straight35_test.sh drive 6

7. 자주 겪었던 실행 문제

- /dev/sensors/vesc가 없으면 모델 로딩과 별개로 VESC 연결부터 복구해야 한다.
  ls -l /dev/sensors/vesc /dev/ttyACM*
  lsusb
  sudo modprobe cdc_acm
  ls -l /dev/sensors/vesc /dev/ttyACM*
- 키보드는 수동 화살표 key_teleop이 아니라 위 agent_keyboard용 명령을 쓴다.
- 이미 차량 노드가 실행 중이면 새 drive 실행은 중복 launch를 거부한다.
- 추론 오류로 disarm되면 오류 원인을 확인한 뒤 새 l 입력이 필요하다.

구조

입력: 최근4개1080빔 라이다. CNN의1080빔·270빔 두 갈래 구조를 유지한다.
이전 선택 명령16개와 dt로 조향·속도 응답을 근사한다. 실제 측정된 바퀴각/속도는 아니다.
양쪽 벽과 예측 경로가 직선 통로에 부합하면 그 방향으로 조향을 정리한다.
일반 구간의 명령 가속은3, 정렬된 통로에서는 최대6m/s²로 빠르게 목표속도에 도달한다.
명령 감속6m/s²와 조향 변화율3.5rad/s를 유지한다. 차량의 실제 가속6을 뜻하지 않는다.
이 수치는 정책 파일 내부에 들어 있다. 이 프로파일은 ROS 노드의 외부 speed limiter를
끄고 사용하므로, launch의 max_acceleration 숫자만 바꿔 내부 동작을 조정할 수는 없다.
새 외부 지도·전문가·IMU·GPS·실시간ICP가 차량에서 실행되지는 않는다.
'''


def main():
    DOC.mkdir(parents=True,exist_ok=True)
    summary=json.loads((DATA/'release_final/summary.json').read_text())
    baseline='driving_policy_decel6_straight35';candidate='original_release'
    groups={}
    for name in [baseline,candidate]:
        for world in ['old','current','old_stress','current_stress']:
            for cap in [6,8]:groups[f'{name}/{world}/cap{cap}']=load_rows(DATA/f'release_final/{name}/{world}/cap{cap}')
    selected=[r for k,rows in groups.items() if k.startswith(candidate+'/') for r in rows]
    assert len(selected)==32 and all(r['outcome']=='complete' for r in selected)
    for world in ['old','current','old_stress','current_stress']:
        for cap in [6,8]:
            for a,b in zip(groups[f'{baseline}/{world}/cap{cap}'],groups[f'{candidate}/{world}/cap{cap}']):
                assert a['initial_pose']==b['initial_pose'] and a['parameters']==b['parameters']
    replay=json.loads((DATA/'replay_release.json').read_text())
    before=sum(e['baseline']['variation_rad'] for e in replay['straight_entries'])
    after=sum(e['candidate']['variation_rad'] for e in replay['straight_entries'])
    proto=json.loads((DATA/'heldout/summary.json').read_text())
    report=dict(created_at=datetime.now().astimezone().isoformat(),selected_variant='Model24 corridor exit release',
        neural_weights_unchanged=True,retrained_selected_variant=False,
        selection_reason='Controller-only variant passed all32 independent ten-lap response trials; faster retrained candidates had response/sensor failures.',
        final_source_directory='reports/data/model24_exit_20261207/release_final',core_results=summary,
        selected_trials=32,selected_completed=32,continuous_laps_per_trial=10,selected_successful_simulated_laps=320,
        criteria='Any native TTC/collision, full-body overlap, progress jump or timeout fails the episode.',
        full_body_dimensions_m=[.57,.29],collision_check_hz=40,map_resolution_m=.05,
        calibration_changed=False,physical_vehicle_validated=False,
        fixed_real_input_replay=dict(variation_reduction_percent=100*(1-after/before),
            significant_reversals_before=sum(e['baseline']['reversals'] for e in replay['straight_entries']),
            significant_reversals_after=sum(e['candidate']['reversals'] for e in replay['straight_entries']),
            entries=replay['straight_entries'],scope=replay['scope']),
        sensor_audit=optional_audit('release_sensor'),wall_audit=optional_audit('release_wall'),
        discarded_retrained_prototype={k:v for k,v in proto.items() if k.startswith('fast40_acc6/')},
        attempts=dict(additional_full_cnn_bc=dict(optimization_steps=4500,collection_episodes=42,
            method='privileged recovery queries with safe global rehearsal; not crashing real commands as labels',selected=False),
            recurrent_residual=dict(optimization_steps=6000,selected=False,reason='closed-loop development failures'),
            temporal_return_repair=dict(history_frames=12,selected=False,reason='sensor stress failures and additional complexity'),
            live_scan_alignment=dict(selected=False,reason='worse agreement with offline LiDAR yaw reference and worse lap results'),
            uniform_early_braking=dict(selected=False,reason='passed sampled cases but made current-response laps slower')),
        limitations=['Simulation does not reproduce all of the observed real oscillation.',
            'Fixed observation replay is not a changed driving trajectory; one entry had more sign reversals.',
            'Sensor stress replays missing-return masks at unrelated locations: an adversarial hypothesis, not measured failure probability.',
            'Response fits are approximate and use ERPM speed proxy and LiDAR yaw, not instrumented ground truth.',
            'Current, thermal, battery and tyre effects are not validated.',
            'A finite40Hz/5cm-raster check is not continuous collision certification or a5/10cm-wall guarantee.'])
    entries={name:[e for r in groups[f'{name}/current/cap8'] for e in r['straight_entries']] for name in [baseline,candidate]}
    report['current_cap8_straight_entry']={name:{key:float(np.mean([e[key] for e in ee])) for key in ['mean_speed_mps','max_speed_mps','steering_variation_radps'] if ee and key in ee[0]} for name,ee in entries.items()}
    (ROOT/'reports/model24_exit_implementation_20261207.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    (DOC/'RUNBOOK.txt').write_text(runbook())
    # Exportable engineering figure. No plots confuse fixed-input replay with rollouts.
    fig,ax=plt.subplots(2,2,figsize=(13,9),layout='constrained')
    for offset,name,color in [(-.17,baseline,'#4e82b5'),(.17,candidate,'#e18c36')]:
        values=[summary[f'{name}/current/cap{c}']['mean_lap_s'] for c in [6,8]]
        bars=ax[0,0].bar(np.arange(2)+offset,values,.34,label='previous35%' if name==baseline else 'exit release',color=color)
        for b,v in zip(bars,values):ax[0,0].text(b.get_x()+b.get_width()/2,v+.025,f'{v:.3f}',ha='center',fontsize=9)
    ax[0,0].set_xticks([0,1],['cap6','cap8']);ax[0,0].set_ylim(0,17.);ax[0,0].set_ylabel('seconds / lap');ax[0,0].legend()
    ax[0,0].set_title('Current fitted response | ten-lap mean\nStanding first lap included; paired starts')
    worlds=['old','current','old_stress','current_stress']
    for cap,offset,color in [(6,-.17,'#579b89'),(8,.17,'#d9a452')]:
        ax[0,1].bar(np.arange(4)+offset,[summary[f'{candidate}/{w}/cap{cap}']['completed'] for w in worlds],.34,label=f'cap{cap}',color=color)
    ax[0,1].set_xticks(range(4),['old','current','old randomized','current randomized'],rotation=12)
    ax[0,1].set_ylim(0,4.8);ax[0,1].set_ylabel('10-lap completions /4');ax[0,1].legend();ax[0,1].set_title('Selected controller |32/32 response trials\nOriginal sensor observations; separate sensor audit below')
    r=np.load(DATA/'replay_release.npz');old=np.load(ROOT.parent/'drive_model24_decel6_straight35_limit8_20261207_135705_analysis/policy_reconstruction.npz')
    mask=(r['t']>=117.5)&(r['t']<=119.3)
    ax[1,0].plot(r['t'][mask],old['reconstructed'][mask,0],label='recorded command',color='#4e82b5')
    ax[1,0].plot(r['t'][mask],r['commands'][mask,0],label='counterfactual command',color='#e18c36')
    ax[1,0].set_xlabel('seconds from real bag start');ax[1,0].set_ylabel('steering radians');ax[1,0].legend()
    ax[1,0].set_title('One real-input replay entry | fixed observations\nThis is NOT a newly driven real trajectory')
    before=[e['baseline']['reversals'] for e in replay['straight_entries']];after=[e['candidate']['reversals'] for e in replay['straight_entries']]
    ax[1,1].bar(np.arange(8)-.17,before,.34,label='recorded35%',color='#4e82b5');ax[1,1].bar(np.arange(8)+.17,after,.34,label='counterfactual',color='#e18c36')
    ax[1,1].set_xticks(range(8),range(1,9));ax[1,1].set_xlabel('real recorded straight entry');ax[1,1].set_ylabel('sign reversals, threshold0.04rad');ax[1,1].legend()
    ax[1,1].set_title('All8 entries shown, including deterioration\nFixed-input diagnostic only')
    for a in ax.ravel():a.grid(axis='y',alpha=.18);a.set_axisbelow(True)
    figure=ROOT/'reports/figures/model24_exit_implementation_20261207.png';fig.savefig(figure,dpi=155);plt.close(fig)
    a=groups[f'{baseline}/current/cap8'][0];b=groups[f'{candidate}/current/cap8'][0]
    def with_start(row):
        p=row['initial_pose']
        return [[0.,p[0],p[1],p[4],p[3],0.,0.,None]]+row['trace']
    playback=json.dumps(dict(baseline=with_start(a),candidate=with_start(b)),separators=(',',':'))
    map_file=ROOT/'src/f1tenth/installation/maps/Qualifying_20261201/Qualifying_20261201_map.png'
    map_image='data:image/png;base64,'+base64.b64encode(map_file.read_bytes()).decode()
    image='data:image/png;base64,'+base64.b64encode(figure.read_bytes()).decode()
    table=''.join('<tr><td>'+html.escape(w)+'</td><td>'+str(c)+'</td><td>'+f"{summary[f'{baseline}/{w}/cap{c}']['mean_lap_s']:.3f}"+'</td><td>'+f"{summary[f'{candidate}/{w}/cap{c}']['mean_lap_s']:.3f}"+'</td><td>4/4 · 각10랩</td></tr>' for w in worlds for c in [6,8])
    audits=html.escape(json.dumps(dict(sensor=report['sensor_audit'],wall=report['wall_audit']),ensure_ascii=False,indent=2))
    page=r'''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>모델24 코너 탈출 제어</title>
<style>body{margin:0;background:#101923;color:#e5edf5;font:17px/1.7 system-ui,sans-serif}main{max-width:1100px;margin:auto;padding:35px 22px}h1{font-size:38px;line-height:1.3}h2{margin-top:42px;color:#85d0bd}p{max-width:940px}.note{border-left:4px solid #e2ac59;padding:14px 20px;background:#222c34}a{color:#99d7ff}.cards{display:flex;gap:16px;flex-wrap:wrap}.card{background:#1b2a37;border-radius:12px;padding:16px;flex:1;min-width:170px}.card b{font-size:28px;display:block}table{border-collapse:collapse;width:100%;font-size:15px}td,th{padding:10px;border-bottom:1px solid #334858;text-align:left}pre{white-space:pre-wrap;background:#1a2936;padding:18px;font-size:13px;overflow-wrap:anywhere}canvas{width:100%;background:#e9e9e9;border-radius:10px}button,select{padding:10px;margin:8px;background:#284453;color:white;border:1px solid #6591a3;border-radius:6px}input{width:62%}.graphic{width:100%;background:white;border-radius:10px}</style><main>
<p>2026-12-07 · 로컬 구현과 검증 보고서</p><h1>모델24, 코너를 빠져나와<br>직선 방향을 정리하는 제어</h1>
<p>선정 버전은 <b>24번 신경망 가중치를 유지</b>한다. 라이다에서 평행한 통로와 진행 경로가 확인되면 차량의 남은 회전 응답을 예측해 조향을 정리하고, 정렬된 통로에서 목표속도를 더 빨리 올린다.</p>
<div class="cards"><div class="card"><b>32 /32</b>응답 조건별10바퀴 완주</div><div class="card"><b>3 → 최대6</b>정렬된 통로의 명령 가속 m/s²</div><div class="card"><b>실차 미검증</b>새 버전의 실제 흔들림·속도</div></div>
<p class="note">시뮬레이션의 기본 관측에서는 기존 버전도 크게 흔들리지 않았다. 따라서 이 결과로 실차 흔들림이 해결됐다고 확정할 수 없다. 센서 스트레스와 벽 변형은 별도 조건이며, 모든 상황을 통과했다는 뜻이 아니다.</p>
<p><a href="RUNBOOK.txt">GitHub 업데이트·젯슨 검사·주행·로스백 전체 명령</a></p>
<h2>적용한 동작</h2><ol><li>현재 라이다의 양쪽 벽을 강건하게 맞춰 통로 방향과 중심을 구한다.</li><li>최근16개 선택 명령과 시간 간격으로 남아 있는 조향·속도 응답을 근사한다. 독립 측정된 실제 상태는 아니다.</li><li>확인된 통로에서는 예측한 짧은 미래 위치를 기준으로 조향한다. 신경망이 큰 수정 조향을 요구한다는 이유만으로 이 모드가 꺼지지는 않는다.</li><li>일반 구간의 명령 가속3을 유지하고, 정렬된 통로에서는 최대6으로 가속한다. 명령 감속6과 조향 변화율3.5를 유지한다.</li></ol>
<p>입력은 최근4개1080빔 라이다와 프로그램 자신의 명령 이력이다. 기존1080빔·270빔 CNN을 사용한다. 차량에서 지도·전문가·실시간ICP·새 GRU를 실행하지 않는다. 새 파일은 기존 실험과 구분되는 별도 정책이다.</p>
<h2>같은 조건의32회 비교</h2><p>현재 비교 기준은 마지막 실차에서 사용한 decel6 + straight35 버전이다. 과거14초대 실험과 직접 비교하지 않는다. 표의 평균은 정지 출발 첫 랩을 포함한10랩 평균이며, 속도 상한은 실제 달성 속도와 다르다.</p>
<table><thead><tr><th>응답 조건</th><th>상한 m/s</th><th>이전 초/랩</th><th>새 버전 초/랩</th><th>새 버전 완주</th></tr></thead><tbody>__TABLE__</tbody></table>
<img class="graphic" src="__FIGURE__" alt="랩타임,32회 완주 및 고정 실차 입력 재생 비교">
<h2>시뮬레이션 궤적 재생</h2><p>동일한 시작점과 현재 응답 조건의 독립 주행 두 개다. 파랑은 이전 버전, 주황은 새 버전이다. 지도와 위치는 시뮬레이션 평가·화면 표시용이며 모델에 입력되지 않는다. 실제 주행 궤적이나 실측 라이다 재생 화면은 아니다.</p>
<canvas id="map" width="1100" height="460"></canvas><div><button id="play">재생</button><input id="time" type="range" min="0" max="155" value="0" step=".025"><select id="rate"><option>1</option><option>2</option><option>4</option></select><span id="clock"></span></div><pre id="hud"></pre>
<h2>실측 입력을 고정한 계산</h2><p>기존 실차의 라이다와 직전 실제 선택 명령을 그대로 넣었을 때,8개 진입 구간의 출력 조향 변동 합은 __TV__% 줄었다. 큰 부호 반전은26회에서23회로 줄었으나, 한 구간에서는3회에서5회로 늘었다. 이 계산은 새 차량 위치나 충돌 여부를 보여주지 않는다.</p>
<h2>추가 학습과 다른 후보의 결과</h2><p>최신 응답과 센서 왜곡을 넣은42개 전문가·혼합 주행 쿼리에서 CNN을4500회 추가 최적화했다. 더 빠른 후보는 현재 기본 응답에서 약14.83초를 냈지만 응답 변화에서 실패했다. GRU 잔차6000회 학습,12프레임 누락 복원, 실시간 스캔 정합 후보도 검증해 최종 선정에서 제외했다. 느리게 만드는 일괄 조기 감속 후보도 선정하지 않았다.</p>
<p>선정된 파일은 가중치가 같은24번에 새 제어를 붙인 버전이다. 새로운 신경망 모델을 만들었다고 기록하지 않는다. 실차에서 안정성이 확보되면 같은 행동을 학습 모델에 다시 통합하는 작업을 별도로 평가할 수 있다.</p>
<h2>별도 스트레스 감사</h2><p>아래는 센서 누락 마스크를 다른 위치에서 재생한 가설적 관측 스트레스와, 기존5/10cm 벽 변형 모음의 결과다. 실제 사고 확률이나 모든 벽 변화에 대한 보장이 아니다. 원래 관측의32회 완주와 합쳐 하나의 성공률로 표시하지 않는다.</p><pre>__AUDITS__</pre>
<h2>실차에서 확인할 것</h2><p>같은 ERPM gain3350, offset0으로 긴 직선 초입의 좌우 큰 재조향과 속도 회복, J턴 여유를 비교한다. 실제 가속·제동 한계, 전류·온도 제한, 미끄러짐은 이번 시뮬레이션으로 검증되지 않았다. 신경망 출력의 매끄러움과 실제 폐루프 완주는 별도로 확인해야 한다.</p><p><a href="RUNBOOK.txt">전송·시작·정지·기록 명령 보기</a></p></main>
<script>const traces=__PLAYBACK__;const pic=new Image();pic.src="__MAP__";const cv=document.getElementById('map'),ctx=cv.getContext('2d'),slider=document.getElementById('time');let playing=false,last=0;slider.max=Math.max(traces.baseline.at(-1)[0],traces.candidate.at(-1)[0]);
function xy(x,y){return[(x+3.275)/.05*1100/465,(193-(y+6.675)/.05)*460/193]}
function sample(rows,t){let i=Math.min(rows.length-1,Math.max(0,Math.floor(t/.1)-1));while(i+1<rows.length&&rows[i+1][0]<t)i++;return rows[i]}
function draw(){ctx.clearRect(0,0,1100,460);if(pic.complete)ctx.drawImage(pic,0,0,1100,460);let lines=[];for(const[name,color]of[['baseline','#397ac3'],['candidate','#dc6f13']]){const rows=traces[name];ctx.beginPath();for(let i=0;i<rows.length;i++){const p=xy(rows[i][1],rows[i][2]);if(!i)ctx.moveTo(...p);else ctx.lineTo(...p)}ctx.strokeStyle=color;ctx.globalAlpha=.45;ctx.lineWidth=2;ctx.stroke();ctx.globalAlpha=1;let r=sample(rows,+slider.value),p=xy(r[1],r[2]);ctx.save();ctx.translate(...p);ctx.rotate(-r[3]);ctx.fillStyle=color;ctx.fillRect(-12,-6,24,12);ctx.beginPath();ctx.moveTo(17,0);ctx.lineTo(6,-6);ctx.lineTo(6,6);ctx.fill();ctx.restore();lines.push((name==='baseline'?'이전':'새 버전')+': 차량 '+r[4].toFixed(2)+'m/s · 명령 '+r[6].toFixed(2)+'m/s · 조향 '+r[5].toFixed(3)+'rad')}document.getElementById('hud').textContent=lines.join('\n');document.getElementById('clock').textContent=(+slider.value).toFixed(1)+'s'}
pic.onload=draw;slider.oninput=draw;document.getElementById('play').onclick=()=>{playing=!playing;document.getElementById('play').textContent=playing?'일시정지':'재생'};function tick(t){if(playing&&last){slider.value=Math.min(+slider.max,+slider.value+(t-last)/1000*+document.getElementById('rate').value);if(+slider.value>=+slider.max){playing=false;document.getElementById('play').textContent='재생'}draw()}last=t;requestAnimationFrame(tick)}requestAnimationFrame(tick);draw();</script></html>'''
    page=page.replace('__TABLE__',table).replace('__FIGURE__',image).replace('__TV__',f"{report['fixed_real_input_replay']['variation_reduction_percent']:.1f}").replace('__AUDITS__',audits).replace('__PLAYBACK__',playback).replace('__MAP__',map_image)
    page=page.replace('<table>','<div style="overflow-x:auto"><table>').replace('</table>','</table></div>')
    sensor=report['sensor_audit'].get('driving_policy_exit_release',{})
    wall=report['wall_audit'];wall_done=sum(v['completed'] for v in wall.values());wall_total=sum(v['trials'] for v in wall.values())
    if sensor and wall:
        message=f"<p class='note'>별도 관측 스트레스에서 새 버전은{sensor['completed']}/{sensor['trials']}회, 벽 변형 모음에서는{wall_done}/{wall_total}회를 완주했다. 실차 사고 확률을 뜻하지 않으며, 넓은 조건의 강건성은 미해결 항목이다.</p>"
        page=page.replace('<p><a href="RUNBOOK.txt">',message+'<p><a href="RUNBOOK.txt">',1)
    speed=report['current_cap8_straight_entry']
    page=page.replace('<h2>실측 입력을 고정한 계산</h2>',
        f"<p>이 시뮬레이션의 직선 초입 평균속도는 이전{speed[baseline]['mean_speed_mps']:.2f}m/s, 새 버전{speed[candidate]['mean_speed_mps']:.2f}m/s였다. 직선 속도의 큰 상승은 이 결과로 입증되지 않았다. 실차의 큰 흔들림을 억제했을 때의 속도 회복은 실차 비교가 필요하다.</p><h2>실측 입력을 고정한 계산</h2>")
    page=page.replace('id="time" type="range"','id="time" aria-label="재생시각(초)" type="range"').replace('id="rate"','id="rate" aria-label="재생속도"')
    page=page.replace('function sample(rows,t){let i=Math.min(rows.length-1,Math.max(0,Math.floor(t/.1)-1));while(i+1<rows.length&&rows[i+1][0]<t)i++;return rows[i]}',
        'function sample(rows,t){let lo=0,hi=rows.length-1;while(lo<hi){let m=Math.ceil((lo+hi)/2);if(rows[m][0]<=t)lo=m;else hi=m-1}return rows[lo]}')
    page=page.replace("ctx.rotate(-r[3]);ctx.fillStyle=color;ctx.fillRect(-12,-6,24,12);ctx.beginPath();ctx.moveTo(17,0);ctx.lineTo(6,-6);ctx.lineTo(6,6);ctx.fill();",
        "ctx.scale(1100/(465*.05),460/(193*.05));ctx.rotate(-r[3]);ctx.fillStyle=color;ctx.fillRect(-.285,-.145,.57,.29);ctx.fillStyle='white';ctx.beginPath();ctx.moveTo(.275,0);ctx.lineTo(.10,-.10);ctx.lineTo(.10,.10);ctx.fill();")
    (DOC/'index.html').write_text(page)
    audit_rows=[]
    for key,rr in groups.items():
        for row in rr:audit_rows.append(dict(group=key,**{k:v for k,v in row.items() if k!='trace'}))
    (ROOT/'reports/model24_exit_validation_episodes_20261207.json').write_text(json.dumps(audit_rows,indent=2)+'\n')
    # Only new variant files are transferred. Existing vehicle calibration and
    # installed ROS code are not included in the deployment bundle.
    files=[MODEL/'driving_policy_exit_release.ts',MODEL/'deployment_exit_release.json',MODEL/'preflight_exit_scans.npz',
        ROOT/'src/f1tenth_ros/f1tenth_stack/config/agent_model24_exit.yaml',ROOT/'tools/model24_exit_test.sh',
        ROOT/'tools/model24_exit_preflight.py',DOC/'RUNBOOK.txt']
    artifacts=ROOT/'artifacts';artifacts.mkdir(exist_ok=True);bundle=artifacts/'model24_exit_20261207.tar.gz'
    with tarfile.open(bundle,'w:gz') as tar:
        for file in files:tar.add(file,arcname=str(file.relative_to(ROOT)),recursive=False)
    bundle.with_name(bundle.name+'.sha256').write_text(sha(bundle)+'  '+bundle.name+'\n')
    (DOC/'bundle_files.json').write_text(json.dumps({str(f.relative_to(ROOT)):sha(f) for f in files},indent=2)+'\n')
    print(json.dumps(dict(report=str(DOC/'index.html'),bundle=str(bundle),bundle_sha256=sha(bundle),policy_sha256=sha(MODEL/'driving_policy_exit_release.ts')),indent=2))


if __name__=='__main__':main()
