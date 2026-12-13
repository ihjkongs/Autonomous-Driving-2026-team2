# K9 Smooth1 — 두 직선 후반의 약한 조향 평활화 실험

**목표: 수동 개입·재출발 없이 5랩 연속 완주를 먼저 확인하고, 완주한 설정 중 5랩 총시간을 비교한다.** 가벼운 접촉은 횟수를 별도로 기록한다. 실차 검증 전 후보이며 예선 기준 원본 K9를 대체하지 않는다.

| 구분 | 원본 K9 | 이번 후보 |
|---|---|---|
| Jetson 폴더 | `~/Autonomous-Driving-k9-trial` | `~/Autonomous-Driving-k9-smooth-trial` |
| Git 브랜치 | `trial/k9-20261213` | `trial/k9-smooth-20261213` |
| 신경망 파일 | `driving_policy_99d_K9_A7_0039m_off.ts` | **동일 파일, 같은 SHA-256** |
| 속도상한·명령 가속·감속 | 8 / 4 / 7 | **8 / 4 / 7 유지** |
| 조향 명령 | 모델 출력 | 판별된 직선 후반에서만 최대 ±0.010rad 수정 |
| 차량 보정값 | ERPM 3350/0, 조향 1.0/0.512 | **동일** |

## 바뀐 동작

원본 모델의 라이다 4프레임 입력, 가중치, 속도 출력과 4/7 가감속 제한은 그대로다. 가감속 제한 뒤에 작은 조향 필터가 추가된다. 모델 원출력은 `/agent/prediction`, 필터 전 명령은 `/agent/nominal_command`, 실제 보낸 명령은 `/drive`에서 비교한다.

단순히 벽 두 개가 평행한지 검사하는 방식은 굽이가 있는 하단 직선 후반을 놓쳤다. 후보는 오늘 상한8 기록 중 **앞쪽 두 개 완전한 랩**에서 얻은 라이다 형상 템플릿을 사용한다. 현재 스캔을 90개 공간 구간으로 요약해 직선 후반 및 다른 구간 예시와 비교한다. **지도 위치나 누적 주행거리를 추정하지 않으며 템플릿이 조향·속도를 출력하지도 않는다.** 학습된 신경망을 다시 학습한 것이 아니다.

템플릿 라벨은 과거 지도에 사후 정합한 위치로 만들었다. 실제 위치의 정답이 아니므로 현재 벽 배치가 달라지면 판별이 실패하거나 잘못 켜질 가능성이 있다. 일치 거리가 너무 크거나 다른 구간 예시와 구분되지 않으면 원본 조향을 통과시킨다.

활성 조건과 보호 범위:

- 템플릿이 상단(1구간) 또는 하단(5구간) 직선 후반에 자신 있게 일치하고, 측방 라이다 거리가 0.25m 이상이어야 한다.
- 명령속도 4.5m/s 이상에서 진입하고, 활성 중 4.0m/s 아래로 내려가면 해제한다. VESC 텔레메트리는 판정에 쓰지 않는다.
- 최초 요구 조향이 0.28rad를 넘으면 켜지지 않는다. 활성 중 0.34rad를 넘거나 한 프레임 변화가 0.20rad보다 크면 즉시 원본 명령을 통과시킨다.
- 조향이 0.20rad를 넘고 같은 방향으로 연속 증가하는 코너 진입 요구가 확인되면 필터를 해제한다. 가까운 전방 장애물에도 해제한다. 전방 판정은 정면 ±12도 거리의 하위 10% 값이며, 진입 시 `max(1.8m, 명령속도×0.25s)`, 유지 시 `max(1.5m, 명령속도×0.25s)`를 사용한다. **이 값은 정지거리 보장이나 충돌 방지 장치가 아니다.**
- 조건이 25ms 이상 이어지면 1차 필터(시간상수 20ms)를 적용한다. 매 프레임 원본 조향과의 차이를 **±0.010rad(약 ±0.57도)** 이내로 제한한다.
- S·heartbeat 손실·scan 오류·timeout에서 필터 이력을 초기화한다. 정지 명령은 필터와 일반 감속 제한을 우회해 0으로 보낸다. L 재출발은 과거 조향을 이어받지 않는다.

## 준비 상태와 검증 범위

오늘 상한8 로스백 고정 입력 2,900개를 재생했을 때 108개에서 필터가 활성화됐다. 지도 정합 추정상 1구간 55개, 5구간 53개였으며 다른 구간에서는 켜지지 않았다. 템플릿에 사용하지 않은 뒤쪽 두 랩에서도 1구간 22개, 5구간 19개가 활성화됐다. 독립된 팀원 12/8 기록에서는 1구간 107개, 5구간 105개였다.

이는 **기존 궤적의 입력을 고정한 재생 검사**다. 필터 적용 후 차의 궤적·완주율·랩타임을 검증한 결과가 아니다. 전체 조향의 2차 차분 RMS는 오늘 기록에서 약 0.09% 증가, 팀원 기록에서는 약 0.30% 감소했다. 첫 후보가 전체 흔들림을 확실히 줄였다는 증거는 없고, 활성 구간도 짧다. 실차 비교의 목적은 이 약한 변경이 유효한지 확인하는 것이다.

세부 수치는 `reports/smooth1_replay_limit8.json`, `reports/smooth1_replay_teammate.json`에 있다. `reference/straight_end_gate.json`에 템플릿 제작 원본 DB 해시와 사용·제외 시간 범위를 기록했다.

## Jetson 최초 받기 — 기존 런치·키보드를 종료한 뒤

기존 작업 폴더에서 브랜치를 전환하지 않고 별도 worktree를 만든다.

```bash
cd ~/Autonomous-Driving-k9-trial &&
git fetch origin trial/k9-smooth-20261213 &&
git worktree add -b trial/k9-smooth-20261213 \
  ~/Autonomous-Driving-k9-smooth-trial origin/trial/k9-smooth-20261213 &&

cd ~/Autonomous-Driving-k9-smooth-trial &&
export ROS_DOMAIN_ID=2 &&
bash k9_trial/run.sh build &&
bash k9_trial/run.sh check 8 cpu
```

이번 기준 주행은 CPU에서 실행됐으므로 비교 후보도 `cpu`로 명시한다. 전력모드·클럭은 변경하지 않는다. 노트북에서 통과한 계산시간 검사는 Jetson 검사를 대체하지 않는다. `check`가 실패하면 그 출력을 확인하고 주행을 시작하지 않는다.

## 실차 시험 — SSH 터미널 세 개

터미널 1: 런치를 켠 뒤 `Policy ready`와 VESC·라이다 연결을 확인한다. L은 아직 누르지 않는다.

```bash
cd ~/Autonomous-Driving-k9-smooth-trial
export ROS_DOMAIN_ID=2
bash k9_trial/run.sh drive 8 cpu
```

터미널 2: 실제 설정과 rosbag을 기록한다. `Recording:` 경로와 rosbag 기록 시작 출력을 확인한다.

```bash
cd ~/Autonomous-Driving-k9-smooth-trial
export ROS_DOMAIN_ID=2
bash k9_trial/run.sh record 8 cpu
```

터미널 3: 키보드를 실행한 뒤 이 터미널에서 소문자 `l`로 출발, `s`로 정지한다.

```bash
cd ~/Autonomous-Driving-k9-smooth-trial
export ROS_DOMAIN_ID=2
bash k9_trial/run.sh keyboard
```

첫 랩에서 코너 진입이 늦거나 벽에 더 붙으면 S로 정지한다. 문제가 없으면 중간 재출발 없이 총 5랩까지 진행하고 S로 정지한다. 접촉·수동 개입·재출발 횟수와 대략의 위치를 적는다. S 이후 터미널 2의 rosbag을 Ctrl-C로 닫고, 터미널 1 런치와 터미널 3 키보드를 종료한다.

```bash
bash k9_trial/run.sh list
```

새 기록명은 `drive_k9_smooth1_limit8_a4_d7_cpu_날짜_시각`이며 같은 이름에 `_settings`가 붙은 폴더도 함께 보관한다. 이전 원본 K9 기록과 구분된다. `/agent/steering_filter_status`에 켜진 구간 태그, 이유, 원본·후보·실제 조향, 수정량, 매칭 거리를 기록한다.

## 결과 판단과 원본 복귀

1. **5랩 연속 완주** 여부를 먼저 비교한다. 중간 S/L 재출발이 있으면 연속 완주로 세지 않는다. 가벼운 접촉은 별도 기록한다.
2. 완주한 경우 같은 랩선을 기준으로 5랩 총시간과 두 직선 후반부터 다음 코너 출구까지의 시간을 비교한다. 비교할 원본 기록도 출발 전부터 기록해야 5개 완전한 랩을 얻을 수 있다.
3. 원본보다 나빠졌거나 차이가 분명하지 않으면 예선에는 원본을 유지한다. 첫 후보에서 보정 강도와 속도 제한을 동시에 바꾸지 않는다.

후보 런치·키보드를 종료하고 다음처럼 기존 폴더를 다시 사용하면 된다. 파일이나 보정값을 복구할 필요가 없다.

```bash
cd ~/Autonomous-Driving-k9-trial
export ROS_DOMAIN_ID=2
bash k9_trial/run.sh check 8 cpu
bash k9_trial/run.sh drive 8 cpu
```

다른 두 터미널의 `record 8 cpu`, `keyboard`도 기존 `~/Autonomous-Driving-k9-trial` 폴더에서 실행한다. 원본 배포 설명은 [BASELINE_README.md](BASELINE_README.md)에 보존했다.
