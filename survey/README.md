# 현재 트랙 재측정: 최초 Model5 + 좌회전 보정 재현

2026-12-14. 목적은 **현재 벽 배치를 먼저 기록한 뒤 12월1일 원본 지도와 비교하여 물리적으로 복구할 위치를 찾는 것**이다. 이 브랜치는 K9와 별도 폴더에서 사용한다.

## 실제 원본을 확인한 조건

| 항목 | 재현 설정 | 근거 |
|---|---|---|
| 모델 | Model5 `5_bc_cnn_6mps_dagger_avgpool4_270pts` | 당시 모델 파일·학습 정책 보존 |
| 조향 보정 | 12월1일 **최초 v1** `55f7d09` | 현재 v2/v3와 다름. 제어 관련 소스 원본 그대로 |
| 실행 장치 | `cuda:0` | 원본 `/rosout` 시작 로그 |
| 속도 상한 | **1.5m/s** | 원본 시작 로그·명령 |
| 가속 / 감속 제한 | **1.0 / 3.0m/s²**, 활성화 | 원본 시작 로그 |
| 보정 조향 / 보정 중 속도 상한 | **좌 +0.45rad / 0.8m/s** | 원본 시작 로그·실제 명령 |
| 보정 진입 조건 | 정면 10도 구간의 25% 분위 거리 ≥1.5m, 75% 분위 거리 ≤2.6m; 좌측85~95도 구간25% 분위 거리 ≥3m; 모델 조향 ≤0.2rad; 3프레임 연속 | 당시 Git 기본값. 원본 전체 보정 재생으로 실제 조향 일치 확인 |
| ERPM 변환 | **3350.0 / offset0** | 원본 명령22,697쌍과 정확히 일치 |
| 서보 변환 | **gain1.0 / offset0.512** | 원본 명령22,695쌍 대조. 1쌍은 수신 순서 차이 가능 |
| 라이다 | IP192.168.0.10, 40Hz, 1081점, ±135도, frame `laser` | 원본 센서·TF 기록 |
| 차량→라이다 TF | x0.13m, y0, z0.153m, 회전0 | 원본 TF |
| 횟수 | **완전한 기준선 사이 14바퀴** | 원본 SLAM 궤적에서 동일 방향 기준선15회 통과 |

원본 bag: `qualifying_mapping_model5_leftassist_20261201_214851`.
전체 기록604.37초, 주행 구간 약56.05~592.03초, 라이다23,256프레임.
당시 사용자의 “약10바퀴”는 눈으로 센 추정이었다. 이번 감사에서는 아래쪽 직선 기준선을 동일 방향으로15회 통과한 **14개의 완전한 주기**를 확인했다. 바퀴별36.29~39.46초이며, 시작·종료의 부분 주행은 이 숫자에서 제외했다. 이번 목표도 시작선을 정한 뒤 **14바퀴**다.

- [원본 기록·해시·기준선 통과 시각](reference/original_session.json)
- [원본 전체 좌회전 보정 재생 검증](reference/historical_assist_replay.json): 21,408개 예측과 스캔을 재사용했으며, 조향 최대 오차 약1.2e-8rad.
- [기준선 위치 그림](reference/start_gate.png): 초록 선을 처음 통과한 시점을0으로 두고 같은 방향으로 다시 통과할 때마다1랩을 센다.

완전한 원본 파라미터 덤프는 당시 녹화되지 않았다. 속도·가감속·실행 장치·보정 조향과 속도는 로그에서 확인했고, 나머지 보정 임계값은 당시 커밋과 전체 보정 명령 재생으로 확인했다. CPU/GPU 클록이나 배터리 상태까지 당시와 같다고 주장하지 않는다.

## Jetson에 별도 폴더로 받기

기존 K9, 외부 모델, 단독 라이다 및 키보드 터미널은 먼저 종료한다. 한 대의 센서를 두 런치에서 동시에 사용하지 않는다.

```bash
cd ~/Autonomous-Driving-k9-trial &&
git fetch origin trial/model5-map-survey-20261214 &&
git worktree add -b trial/model5-map-survey-20261214 \
  ~/Autonomous-Driving-map-survey \
  origin/trial/model5-map-survey-20261214 &&
cd ~/Autonomous-Driving-map-survey &&
export ROS_DOMAIN_ID=2 &&
bash survey/run.sh build &&
bash survey/run.sh check
```

이미 이 폴더가 있다면 새로 생성하지 말고 다음 명령을 사용한다.

```bash
cd ~/Autonomous-Driving-map-survey &&
git pull --ff-only origin trial/model5-map-survey-20261214 &&
export ROS_DOMAIN_ID=2 &&
bash survey/run.sh build &&
bash survey/run.sh check
```

`check`는 원본 파일 해시와 실제 Jetson의 고정 라이다 입력 처리시간을 확인한다. `passed:true`가 필요하다. 시험 주행 성공을 뜻하는 검사는 아니다. 전력 모드·클록은 자동 변경하지 않으며, 기존에 성공했던 상태를 유지한다.

## SSH 터미널 A: 런치

```bash
cd ~/Autonomous-Driving-map-survey &&
export ROS_DOMAIN_ID=2 &&
bash survey/run.sh drive
```

모델 로딩 완료와 `speed_limit=1.50`, `acceleration=1.00`, `deceleration=3.00`, `Left-turn assist enabled`를 확인한다. 아직 출발 키는 누르지 않는다.

## SSH 터미널 B: 녹화

```bash
cd ~/Autonomous-Driving-map-survey &&
export ROS_DOMAIN_ID=2 &&
bash survey/run.sh record
```

이 명령은 ROS daemon의 캐시 대신 직접 노드를 만들어 센서 메시지와 실제 파라미터를 확인한다. `/scan`과 `/sensors/core` 발행자가 각각1개인지, 실제 모델·속도·캘리브레이션이 맞는지 확인한 뒤 녹화를 시작한다. 파일명과 설정 폴더를 터미널에 표시한다.

`survey_model5_v1_YYYYMMDD_HHMMSS`와 같은 이름을 사용하므로 다른 주행과 혼동하지 않는다. 오류가 나면 아직 녹화가 시작되지 않았다는 뜻이다. 해당 출력을 먼저 확인한다.

## SSH 터미널 C: 녹화 증가 확인 후 출발

```bash
cd ~/Autonomous-Driving-map-survey &&
export ROS_DOMAIN_ID=2 &&
bash survey/run.sh keyboard
```

이 명령이 실제 SQLite bag에서 `/scan`과 `/sensors/core` 메시지 수가2초 동안 증가함을 확인한 후에만 키보드를 연다. 녹화 직후에는 DB 쓰기가 시작될 때까지 잠시 기다렸다가 실행한다.

1. 차와 주변 사람을 움직이지 않은 상태로 약5초간 시작 기준 데이터를 남긴다.
2. **C 터미널에 포커스를 두고 `l`**을 눌러 출발한다. 같은 기준선을 정해서 **14바퀴**, 약9분을 기록한다. assist 횟수로 자동 정지시키지는 않는다.
3. 이번 기록 도중에는 벽 배치를 바꾸지 않는다. 비교 전 벽을 옮기면 현재 상태를 알 수 없게 된다.
4. 완료하면 **C에서 `s`**를 눌러 정지하고 약5초 더 녹화한다. 충돌·비정상 정지가 생기면 즉시 `s`를 누르고 해당 시점을 별도로 남긴다. 차량을 옮겼다면 그 사실도 기록한다.
5. **B에서 Ctrl+C**로 녹화를 정상 종료하고 마지막 메시지 개수·파일명을 확인한다. 그 뒤 A와 C를 종료한다.

차량 출발·정지는 기존 heartbeat와 scan timeout을 유지한다. `l` 없이 출발하지 않으며, 키보드 연결이 사라지면 정지한다.

## 저장 확인과 노트북으로 전송

Jetson:

```bash
cd ~/Autonomous-Driving-map-survey &&
bash survey/run.sh list
```

표시된 **정확한 시각의 폴더 이름**을 복사한다. 노트북의 일반 터미널에서 bag과 `_settings`를 함께 받는다. 아래 `YYYYMMDD_HHMMSS`는 실제 출력으로 바꾼다.

```bash
scp -r \
  'team2@10.106.0.206:/home/team2/survey_model5_v1_YYYYMMDD_HHMMSS*' \
  /home/jiwon/projects/
```

이 코드는 GitHub로 배포하고, 실제 rosbag은 기존처럼 별도 전송한다. Jetson IP가 바뀌었다면 확인한 주소로 바꾼다.

## 전송 후 지도 비교와 복구 순서

원본 `maps/qualifying_20261201`은 기준으로 보존한다. 새 bag은 별도 분석 폴더에 읽기 전용으로 열고 다음 과정을 수행한다.

1. 실제 정책·보정·가감속·ERPM/서보·센서 TF를 다시 대조한다. 초기 정지, 사람에 의한 이동, 충돌 뒤 미끄러짐은 지도 입력에서 제외한다. VESC 신호가 같은 값으로 재전송되는 경우 중복을 구분한다.
2. 새 스캔끼리 등록하고 새 기록 안의 반복 주행으로 루프를 닫아 **현재 배치 지도를 독립적으로** 만든다. 처음부터 원본 벽에 강제로 맞추면 벽 이동을 지워 버릴 수 있다.
3. 독립적으로 고정돼 있었다고 확인할 수 있는 여러 벽을 기준으로 평행이동·회전만 정렬한다. 길이 배율 변경, 지도 변형, 구간별 강제 맞춤은 하지 않는다. 움직인 벽은 그 벽을 재는 정렬 기준에서 제외한다.
4. 전체 맵에 **원본 검정 / 현재 빨강**으로 중첩하고, J턴을 포함해 바뀐 구간별 확대 그림, 벽까지 법선 거리의 중앙값·분산·관측 횟수를 낸다. 여러 정렬 기준에서 같은 결론이 나오는지 확인한다.
5. 비교 가능한 벽만 이동량·권장 복구 방향을 표시한다. 안 보인 벽이나 위치 추정이 불안정한 구간은 “측정 불충분”으로 남긴다. 오래된 지도 자체가5cm 격자 SLAM 추정이므로 숫자를 실측 정밀도처럼 해석하지 않는다.
6. 복구 후 짧게 한 번 더 기록하여 실제 벽 배치가 가까워졌는지 확인한 뒤, K9를 원래 조건으로 시험한다.

신규 rosbag을 아직 받지 않았으므로 현재 전체 트랙 오버레이 결과는 아직 없다. 이 준비는 원본 모델의 재현과 현장 수집 절차까지이며, 현재 트랙에서14랩 성공했다고 가정하지 않는다.
