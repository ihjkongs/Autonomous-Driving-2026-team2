# K9 대회 당일: 주행2창, 시험 녹화는 선택

**K9 원본 / CPU / 상한8 / 가속4 / 감속7 / ERPM3350 / servo offset0.512 / ROS_DOMAIN_ID=2.**
모델·차량 보정·전력 모드는 변경하지 않는다. 재빌드·venv 활성화·source·export는 필요 없다.

## 속도·가속·감속 직접 지정

현재 시험은 **상한8 / 가속3 / 감속8**이다. 주행·키보드·녹화를 종료한 뒤 다음과 같이 실행한다.

```bash
cd ~/Autonomous-Driving-k9-trial && bash k9_trial/race.sh start --speed 8 --accel 3 --decel 8
```

| 옵션 | 의미 | 생략 시 기본값 |
|---|---|---:|
| `--speed` | 속도 명령 상한 m/s. 기존 지원 범위1.1~8 |8|
| `--accel` | 가속 명령 변화율 제한 m/s². 0보다 큰 유한한 값 |4|
| `--decel` | 감속 명령 변화율 제한 m/s². 0보다 큰 유한한 값 |7|

**생략한 값은 매번 기본값8/4/7로 돌아간다. 이전 시험값을 이어받지 않는다.** 비교할 때 세 값을 모두 적으면 조건을 확실히 남길 수 있다. 소수도 지원한다. 예: `start --speed 6 --accel 2.5 --decel 6.5`. 숫자 유효성 검사는 실제 차량이 그 가감속을 달성한다는 보장은 아니다.

READY에 요청한 세 값이 표시되고 실제 노드 값과 일치해야 키보드를 열 수 있다. `record`와 `key`에는 옵션을 반복해서 넣지 않는다. `record`는 현재 실행 중인 세 값을 읽어 `drive_k9_limit8_a3_d8_cpu_...`처럼 기록명과 설정 스냅샷에 반영한다. 기본 모델·CPU·게인3350·조향 보정은 동일하다.

## 감속8 비교 시험

감속만7→8로 바꾸려면 주행 창 명령을 아래로 바꾼다. 기존 주행·키보드·녹화를 종료한 뒤 실행한다.

```bash
cd ~/Autonomous-Driving-k9-trial && bash k9_trial/race.sh start-d8
```

READY에서 **상한8/가속4/감속8**을 확인한다. CPU·모델·게인3350·조향 설정은 기준과 동일하다. 기존 `start`는 감속7을 유지한다. 이는 학습 변경 없이 실차 속도 명령의 감속 제한만 바꾼 비교 시험이며 개선 여부는 아직 검증하지 않았다.

녹화는 아래의 동일한 `record` 명령을 사용한다. 실제 실행 중인 감속값을 읽어 **`drive_k9_limit8_a4_d8_cpu_...`**와 `_settings`에 저장한다. `key`도 기존 명령 그대로다.

## 업데이트

기존 start·키보드·녹화 창을 Ctrl+C로 종료한 뒤 실행한다. Ctrl+Z로 일시정지한 기존 프로그램은 장치를 계속 점유할 수 있다.

```bash
cd ~/Autonomous-Driving-k9-trial && git pull --ff-only origin trial/k9-20261213
```

## 창1: 주행 준비만

```bash
cd ~/Autonomous-Driving-k9-trial && bash k9_trial/race.sh start
```

`[READY] ... L 입력 대기`를 기다린다. **자동 녹화는 하지 않는다.** 모델 로딩·warmup 후 실제 라이다·VESC·정지 명령 수신 및 핵심 설정4개 노드를 확인한다.

원본 K9는 **L 전과 S 후에 `/agent/prediction`을 발행하지 않는 것이 정상**이다. 따라서 준비 확인은 예측 대신 `/drive`의 정지 명령으로 한다. 예측을 기다리며 키보드를 막는 이전 도구의 순환 대기를 수정했다. 모델·차량 제어 코드·설정은 바꾸지 않았다.

최초 출력 대조·CPU p95≤25ms 검사는 같은 부팅·코드/모델·12시간 이내 통과 결과를 재사용한다. 코드 업데이트 후 첫 실행은 재검사할 수 있다. USB·실제 센서 데이터 수신 및 기존 키보드 heartbeat·scan timeout 정지는 유지한다. S 후 예측이 없어져도 정상 대기하므로 L로 재출발할 수 있다.

감시 도구는 구독 큐를1개로 유지하며 오래된 샘플은 정상 데이터로 세지 않는다. 오래된 정지 명령 한 개가 세션 전체 오류로 고정되는 동작은 수정했다. 최신 정상 `/scan`·`/drive` 수신이0.2초, VESC 수신이1초 넘게 끊기면 계속 정지한다. 제외한 샘플 수와 마지막 메시지의 시각 차이는 세션 상태 파일에 남긴다. 이 차이는 모델 추론시간과 다르다.

## 시험할 때만: 별도 창에서 녹화

대회에서는 이 창/명령을 생략한다. **지금 시험에서는 창1의 READY를 확인한 뒤 아래를 먼저 실행한다.**

```bash
cd ~/Autonomous-Driving-k9-trial && bash k9_trial/race.sh record
```

`[RECORD]` 경로와 rosbag의 실제 녹화 시작·topic 구독 메시지를 확인한 다음 키보드 창에서 L을 누른다. 실제 실행 설정을 복사하고 기존과 같은 `~/drive_k9_limit8_a4_d7_cpu_YYYYMMDD_HHMMSS`와 `_settings`에 저장한다. 녹화기는 주행과 독립돼 있어 녹화 종료/실패가 주행 프로그램을 종료시키지 않는다.

## 키보드 창: L / S

```bash
cd ~/Autonomous-Driving-k9-trial && bash k9_trial/race.sh key
```

**L 출발 / S 정지**, Enter 불필요. 영문 대소문자 모두 가능하다. 재출발은 같은 창에서 L. S는 주행만 멈추며 선택한 녹화는 계속된다.

종료 순서: **키보드 S → 녹화 창이 있으면 Ctrl+C → 키보드 Ctrl+C → 주행 창 Ctrl+C.** 대회에서는 녹화 창이 없으므로 그 단계만 생략한다.

## VESC 연결 오류 즉시 확인

```bash
cd ~/Autonomous-Driving-k9-trial && bash k9_trial/race.sh vesc
```

| 출력 | 의미 |
|---|---|
| `VESC USB 장치 없음` | `/dev/ttyACM*` 없음. VESC 전원·USB 케이블·커넥터 확인 |
| `USB는 보이지만 ... 경로가 없습니다` | `/dev/sensors/vesc` udev 별칭 없음 |
| `VESC 접근 권한 없음` | 장치 접근 권한 확인 |
| `[OK] VESC USB 경로/권한` | USB 경로 접근 가능. 실제 통신은 start에서 VESC 메시지 수신으로 확인 |

필요할 때만 커널 기록을 확인한다:

```bash
sudo dmesg -T | tail -n 25
```

## 기록 목록

```bash
cd ~/Autonomous-Driving-k9-trial && bash k9_trial/race.sh list
```

최신 기준 K9 기록5개만 표시하고 smooth는 제외한다. 별도 record를 실행하지 않은 대회 주행은 이 목록에 추가되지 않는다. 주행 설정·런치 로그는 `k9_trial/local/sessions/`에만 소량 저장한다.

## 검증 범위

실제 고정 K9의 콜백 코드에서 L 이전·S 이후 추론하지 않는 동작을 확인했다. 예측·녹화가 없는 상태의 준비/정지 대기, 선택 녹화, USB 오류와 프로세스 정리를 로컬에서 검사했다. 새 통합 실행의 Jetson 실차 재확인은 별도로 필요하다. READY는 준비 상태이며 무접촉 완주 인증은 아니다.
