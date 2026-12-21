"""Freeze the evidence and proposed fix order; no model/configuration writes."""
import hashlib
import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT.parent


def main():
    dirs={6:BASE/'drive_model24_decel6_straight35_limit6_20261207_134354_analysis',
          8:BASE/'drive_model24_decel6_straight35_limit8_20261207_135705_analysis'}
    diagnostic={cap:json.loads((path/'exit_diagnosis.json').read_text()) for cap,path in dirs.items()}
    response=json.loads((dirs[8]/'new_response_diagnostic.json').read_text())
    old=response['old_vs_fit_40hz']['old_primary']['heldout']
    new=response['old_vs_fit_40hz']['fit_cap6']['heldout']
    plan=[
      dict(order=1,task='Validate a current-data ResponseSim before choosing corrections',
           completed_analysis='Fit effective response on cap6 only; assess cap8 without parameter optimization; replay identical commands at40Hz.',
           remaining='Reproduce the J-turn/straight oscillation under closed-loop rollouts, including nonzero exit yaw and command history. Test old and new response families.'),
      dict(order=2,task='A bounded, state-aware corner-exit steering candidate',
           design='Use LiDAR corridor/path direction and estimated motion, a recent-turn state, hysteresis and confidence. Do not disable damping solely because the CNN requests a large correction. Preserve large steering for genuine corners.',
           delay_handling='Predict short-horizon response from the recent selected command queue and an approximate actuator model. Do not use command-derived odometry yaw as independent feedback.',
           execution='Any live ICP/state estimator must be asynchronous and freshness/quality checked; do not block keyboard/watchdog callbacks.',
           status='Design only; no deployed controller or safety guarantee.'),
      dict(order=3,task='Exit-only acceleration coordination',
           design='Only when a geometrically straight exit is confirmed but heading/yaw has not settled, temporarily limit positive acceleration. Release when aligned; keep the long-straight cap and braking authority.',
           isolation='Compare steering-only, exit-acceleration-only and combined candidates against the current baseline, with ERPM gain3350 and offset0 fixed.',
           status='A candidate to evaluate, not proof that acceleration alone caused the oscillation.'),
      dict(order=4,task='Teach the stabilized behavior inside a new policy',
           design='Use8/12frame or multi-rate history and recent selected commands/dt; generate delay-aware recovery expert data from perturbed J-turn exits; retain LiDAR plus internal history at inference.',
           training='Existing DAgger was already used. Add the observed failure-state distribution and a better response/sensor model; do not relabel the crashing real commands as successful expert actions.',
           status='No new model trained in this analysis.')]
    sources=[
      dict(url='https://github.com/ros2/common_interfaces/blob/humble/sensor_msgs/msg/LaserScan.msg',
           supports='LaserScan timestamps/time_increment and exclusion of ranges outside metadata limits.'),
      dict(url='https://autowarefoundation.github.io/autoware_universe/main/control/autoware_mpc_lateral_controller/',
           supports='Explicit steering input delay, actuator time constant and steering-rate treatment; vehicle-specific defaults must not be copied.'),
      dict(url='https://proceedings.mlr.press/v15/ross11a.html',
           supports='Imitation learning changes the observation distribution through the learner actions; iterative learner-state data aggregation.'),
      dict(url='https://arxiv.org/abs/1710.06537',
           supports='Dynamics randomization as a sim-to-real strategy; it does not validate the chosen uncertainty bounds for this car.')]
    checks=dict(required_continuous_laps=10,command_caps_mps=[6,8],
        completion='No contact as well as continuous completion; current contact-containing runs are not passes.',
        metrics=['J-turn minimum body clearance','straight-entry heading/yaw settling',
                 'significant steering reversals','straight speed recovery','all-case and paired lap times',
                 'inference/state-estimator timing','failure count including all seeds'],
        stress=['Paired seeds and starts; separate development and heldout conditions',
                'Current response fit plus previous families and explicit speed-dependent uncertainty',
                'Nonzero exit yaw, lateral/heading deviations, recent saturated command history',
                'Rolling-scan time, structured missing-return patterns and timing jitter',
                '5cm/10cm wall perturbations with vehicle-body collision checks'],
        suggested_development_goals={'straight_entry_reversals':'Reduce the current roughly3-6 significant command reversals, without weakening required turns.',
                                    'initial_heading_settling_goal':'Settle in about0.5s where feasible; tune only in simulation and verify physical results.',
                                    'lap_time':'Avoid buying smoothness with a slower whole run; no improvement claimed without paired results.'},
        warning='These are proposed acceptance criteria, not completed validation or quantified physical safety bounds.')
    report=dict(date='2026-12-07',scope='Analysis and proposed fix design only',
        conclusion='A closed-loop corner-exit/straight recovery issue is the leading explanation. Full steering request alone is not established as the cause; increasing attenuation alone leaves the gating failure intact.',
        straight_entry_diagnostics=diagnostic,response_diagnostic=response,
        response_heldout_40hz_improvement_percent={k:100*(1-new[k]/old[k]) for k in old},
        current_neural_contract=dict(frames=4,typical_oldest_to_latest_s=.0785,
            neural_target_inputs='LiDAR history only; selected command history is used by output bounds, not the frozen CNN target method.',
            hidden='Export ABI has controller state; it is not a trained GRU/LSTM memory.',
            caveat='History shorter than fitted response lag is a diagnostic design concern, not a mathematical proof of insufficiency.'),
        implementation_plan=plan,acceptance=checks,sources=sources,
        limitations=['Yaw is estimated by local LiDAR ICP, not an independent IMU/wheel-angle measurement.',
                     'Fits use closed-loop data with user-reported contacts and approximate speed; coefficients are not hardware calibration values.',
                     'New deceleration fit reaches the fitting bound; no physical braking limit is inferred.',
                     'Open-loop response improvement does not establish closed-loop lap validity.',
                     'Fixed-input target smoothness is not a counterfactual driving result.',
                     'The original free-space and wall topology are estimated, not surveyed ground truth.'])
    paths=['tools/export_model24_straight.py','tools/diagnose_model24_exit.py',
           'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/standalone_policy.py',
           'src/f1tenth/utils/response_learning.py','src/f1tenth/evaluate_independent_real_response.py']
    report['source_sha256']={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in paths}
    rp=ROOT/'reports/model24_jturn_straight_solution_20261207.json'
    rp.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    # Engineering plot: input ablations remain explicitly distinct from rollouts.
    fig,axes=plt.subplots(1,3,figsize=(15,4.4))
    names=['original input','repair <=8 rays','repair <=64 rays','median7']
    keys=['recorded_input','missing_interp8','missing_interp64','spatial_median7']
    x=np.arange(4);width=.34
    for offset,cap,color in [(-width/2,6,'#6d8cb4'),(width/2,8,'#218f7a')]:
        d=diagnostic[cap]['fixed_input_target_metrics'];reference=d['recorded_input']['mean_variation_radps']
        axes[0].bar(x+offset,[d[k]['mean_variation_radps']/reference for k in keys],width,label=f'cap{cap}',color=color)
    axes[0].axhline(1.,c='gray',lw=.8);axes[0].set_xticks(x,names,rotation=18,ha='right');axes[0].set_ylabel('Target variation / original');axes[0].set_title('Fixed recorded inputs only\nSimple scan repair is not a consistent fix');axes[0].legend()
    for ax,key,title in [(axes[1],'speed_rmse_mps','Speed proxy RMSE (m/s)'),(axes[2],'yaw_rmse_radps','LiDAR yaw RMSE (rad/s)')]:
        values=[old[key],new[key]];bars=ax.bar(['Old primary response','Fit on cap6'],values,color=['#6d8cb4','#218f7a'])
        for bar,value in zip(bars,values):ax.text(bar.get_x()+bar.get_width()/2,value+.004,f'{value:.3f}',ha='center')
        ax.set_ylim(0,max(values)*1.3);ax.set_title('Heldout cap8 | same commands at40Hz\n'+title)
    for ax in axes:ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
    fig.suptitle('Model24 J-turn/straight diagnosis | no changed-policy trajectory or physical trial in this analysis')
    fig.tight_layout();fig.savefig(ROOT/'reports/figures/model24_jturn_straight_solution_20261207.png',dpi=150);plt.close(fig)
    d6,d8=diagnostic[6],diagnostic[8]
    text=f'''Model24 J턴 탈출·직선 흔들림: 해결 방안 분석 보고서
2026-12-07 / 기존 로스백 분석 / 실차·모델 설정에 적용하기 전 단계

결론

최대 조향각을 일괄적으로 줄이거나35% 감쇠를 더 높이는 방법보다,
현재 차량 응답을 반영하고 '코너 탈출 뒤 자세 회복'을 제어하는 방법을 우선한다.
J턴의 최대 조향 자체가 단독 원인이라고 확정할 증거는 없다.
지금 관찰된 것은 큰 좌우 재조향, 남아 있는 회전, 재가속이 얽힌 폐루프 불안정이다.

1. 이번에 더 확인한 증거

상한6과8의 각8회, 총16회 직선 진입 구간을 비교했다.
신경망 목표부터 좌우 반전이 나타났고 실제 발행 명령에서도 반복됐다.
단일 접촉 직후의 현상만으로 설명하기는 어렵다.

현재 직선35% 보정이 꺼져 있던 표본 비율:
- 상한6: {d6['combined_gate_off_fraction']*100:.1f}%
- 상한8: {d8['combined_gate_off_fraction']*100:.1f}%

꺼지는 조건에는 목표/이전 조향이0.22rad 이상인 경우와 정면 최솟값이2m 이하인
경우 등이 있다. 차가 흔들리며 옆 벽을 정면으로 보거나 큰 수정 조향을 요구하면,
오히려 이 보정이 적용되지 않는 구조다. 조건들은 겹치므로 비율을 더하면 안 된다.

기록된 센서 도착부터 예측 발행까지 중앙 시간은 약14ms였다.
이번 활성 주행에서 추론 타임아웃이나 명령 경로의 수치 불일치는 발견하지 못했다.
기록된 VESC 오류도0이지만, 이것으로 일반 전류 제한이나 기계적 원인을 배제할 수는 없다.

라이다에서 범위30m를 넘는 반환값도 확인했다. 현재 입력 변환에서는30m로 자른다.
빈 구간을8빔/64빔까지 보간하거나7빔 중앙값 필터를 적용한 입력 비교를 실행했지만,
목표 조향 변동이 두 주행 모두에서 일관되게 줄지 않았다.
따라서 센서 처리는 점검 항목이지만, 단순 필터를 첫 해결책으로 삼을 근거는 약하다.
이 비교는 원래 라이다 기록을 고정한 계산이며 개선된 실제 궤적을 뜻하지 않는다.

현재 스캔4개를 같은 최신 스캔으로 바꾸는 진단도 했으나, 목표 조향 자체가 평균
약0.25rad 바뀌었다. 이를 안정화 방법으로 배포하면 안 된다. 정상적으로 학습한
시간 정보를 제거하는 것이며, 변동량 감소만으로 올바른 경로를 따라간다고 볼 수 없다.

2. 실차형 시뮬레이터의 현재 응답 재확인

상한6 기록만으로 유효 차량 응답을 맞추고, 상한8 기록은 파라미터를 맞추지 않은 채
검증했다. 실제 ResponseSim과 같은40Hz 응답 갱신식에 똑같은 명령을 재생했다.

상한8 검증 기록 오차:
                         기존 응답        새 응답 가설
속도 RMSE                {old['speed_rmse_mps']:.3f} m/s       {new['speed_rmse_mps']:.3f} m/s
라이다 회전 RMSE         {old['yaw_rmse_radps']:.3f} rad/s     {new['yaw_rmse_radps']:.3f} rad/s

새 가설은 두 오차를 줄였다. 하지만 이는 같은 명령의 응답 비교이며,
새 정책으로10바퀴를 주행한 검증은 아니다. 두 로스백 모두 접촉이 보고됐고,
속도는ERPM 환산, 회전은국소ICP 추정이다. 감속 파라미터는 탐색 상한에 닿았다.
따라서 이 값들을 VESC 설정이나 '실제 조향각' 보정값으로 옮기면 안 된다.

기존 모델은 최근4개 스캔의 변화로 신경망 목표를 만든다. 실제 가장 오래된 스캔과
최신 스캔의 간격 중앙값은 약78ms다. 보낸 명령은 출력 제한에만 반영되고,
신경망 목표 계산에 명령 이력이 직접 들어가지는 않는다. 형식상 recurrent ABI라도
모델24의 내부 상태는 학습된GRU/LSTM 기억이 아니다.
이 구조만으로 문제를 증명할 수는 없지만, 아직 남아 있는 조향 응답을 추론하기에는
관측·명령 이력이 부족할 가능성을 검토할 이유가 있다.

3. 추천 수정 순서

첫째, 현재 응답 가설과 기존 응답 가설을 함께 사용하는 시뮬레이션에서,
지금 모델24의 J턴 탈출 흔들림을 재현한다. 정지 상태나 중심선 위에서 시작하는
검증만 하지 말고, 이미 차가 돌고 있고 과거 명령이 남아 있는 상태를 넣는다.
기존 실차형 시뮬레이터를 쓴다는 사실만으로 이번 고속 실차 반응까지 검증된 것은 아니다.

둘째, 직선 판정을 '신경망이 작은 조향을 요구하느냐'에 의존하지 않도록 바꾼다.
라이다에서 보이는 통로 방향/경로 곡률과 최근 코너 이력을 함께 사용한다.
코너 탈출 상태를 잠깐 유지하는 히스테리시스를 두어 조건 경계에서 켜졌다 꺼지는
현상을 줄인다. 정면이 열렸다는 조건 하나만으로 직선이라고 판정해서도 안 된다.

이 상태에서 최근 명령과 회전 추정으로 짧은 미래의 차량 반응을 예측하고,
통로 방향을 지나치기 전에 조향을 원복하도록 하는 제한된 보정을 시험한다.
실제 J턴에서 필요한 큰 조향은 유지한다. 무조건 조향을0으로 만들거나,
최대각을 전역적으로 줄이거나, 일정 시간 뒤 강제로 풀어버리는 방식은 쓰지 않는다.
회전 추정에/odom의 조향 명령 기반 계산값을 독립 실측처럼 사용하면 안 된다.
라이다ICP를 실시간으로 쓸 경우 별도 실행 경로와 품질·신선도 확인이 필요하다.
키보드·정지 감시 콜백을 막지 않는 구조여야 한다.

셋째, 방향이 정리되지 않은 짧은 탈출 구간에서만 양의 가속을 조절하는 후보를 비교한다.
차량이 통로 방향에 맞춰지면 원래 가속과 속도 상한을 곧바로 사용한다.
주행 전체의 가속 한도나 최고속도를 내려서 느리게 만드는 것이 목적은 아니다.
조향 보정만 / 탈출 가속 조정만 / 둘 다 적용한 후보를 분리해 비교한다.
모든 비교에서 보정된ERPM gain3350과offset0은 고정한다.

넷째, 효과가 확인된 행동을 다음 학습 모델 안에 넣는다.
8/12프레임 또는 빠른·느린 시간 간격을 섞은 관측과 최근 명령 이력을 후보로 삼는다.
최근 명령은 프로그램 자신이 보낸 값이므로 센서를 추가하는 것은 아니다.
라이다만으로 외부 환경을 인식한다는 목표를 유지할 수 있다.

이미DAgger를 사용했으므로 단순히DAgger를 다시 한다는 설명으로 끝내면 안 된다.
비뚤어진 J턴 탈출 자세, 남은 회전, 시간 지연, 센서 반환 누락을 반영한 상태에서
회복에 성공하는 전문가 데이터를 추가해야 한다. 충돌했던 실제 명령을 그대로
정답 행동으로 학습시키면 이번 문제를 재학습할 수 있다.
교사는 학습 때 지도를 써도 되지만, 최종 모델의 주행 입력에 지도를 넣을 필요는 없다.

4. 검증 기준

- 속도 상한6/8 각각10바퀴 연속, 접촉 없이 완주.
- J턴을 도는 능력과 차체 벽 여유를 유지하면서 직선 초입의 큰 재조향을 줄임.
- 지금의 약3~6회 수준 큰 명령 반전을 줄이고 자세 회복 시간을 비교.
- 조향을 부드럽게 만든 대가로 전체 랩타임이 악화되는지 함께 확인.
- 동일 시작 조건·시드로 비교하고, 선택에 쓰지 않은 조건에서도 검증.
- 벽5cm/10cm 변동, 센서 시간/반환 누락, 실제에 가까운 조향·속도 응답을 스트레스 조건으로 사용.
- 모든 실패를 기록하고, 성공한 주행의 평균 랩타임만으로 후보를 고르지 않음.

위 기준은 앞으로 확인할 항목이다. 아직 새 보정이나 새 학습 모델의 통과 결과는 없다.
이번 작업에서는 분석과 수정 설계만 했으며 모델·실차 설정에 적용하지 않았다.

5. 관련 코드와 근거

tools/export_model24_straight.py
  현재 조향 보정과 활성 조건.
src/f1tenth_ros/f1tenth_stack/f1tenth_stack/standalone_policy.py
  입력 이력과 직전 명령 기록.
src/f1tenth/algorithm/imitation/multiscale_trajectory_policy.py
  스캔4개와 시간 차분으로 목표를 계산하는 신경망.
src/f1tenth/utils/response_learning.py
  조향 지연·시정수, 속도 응답 식과 식별 코드.
tools/diagnose_model24_exit.py
  읽기 전용 입력 변경 진단. 실차 적용 코드가 아님.
reports/model24_jturn_straight_solution_20261207.json
  파라미터·전체 수치·분석 한계·수정 순서.
reports/figures/model24_jturn_straight_solution_20261207.png
  입력 진단과 별도 기록의 응답 오차 비교.

외부 근거는 원 논문·공식 문서를 확인했다. 타 차량의 기본 파라미터를 복사하는 제안이 아니다.
'''
    text+='\n'.join(s['url']+'\n  '+s['supports'] for s in sources)+'\n'
    (ROOT/'docs/model24_drive_replay_20261207/SOLUTION_REPORT.txt').write_text(text)
    print(json.dumps(dict(report=str(rp),speed_improvement=report['response_heldout_40hz_improvement_percent'],
                         gate_off6=d6['combined_gate_off_fraction'],gate_off8=d8['combined_gate_off_fraction']),indent=2))


if __name__=='__main__':
    main()
