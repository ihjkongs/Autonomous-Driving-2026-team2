# K9 대회 당일 — 두 SSH 창으로 실행

**K9 원본 / CPU / 속도상한8 / 가속4 / 감속7 / ERPM gain3350 / servo offset0.512 / ROS_DOMAIN_ID=2.**
모델·조향·차량 보정·전력 모드를 바꾸지 않는다. G3·smooth 후보가 아닌 기준 K9다.

## 준비: GitHub 업데이트 한 번

다른 주행·지도 수집·키보드 프로그램을 Ctrl+C로 종료한다. Ctrl+Z는 일시정지여서 장치를 계속 점유한다.

```bash
cd ~/Autonomous-Driving-k9-trial
git pull --ff-only origin trial/k9-20261213
```

기존 K9를 빌드한 Jetson은 **재빌드·venv 활성화·source·export가 필요 없다.** 새 운용 도구는 소스에서 직접 실행하며 기존 설치된 노드를 사용한다. 최초 설치에만 `bash k9_trial/run.sh build`가 필요하다.

## 창 1: 주행 준비와 자동 녹화

```bash
cd ~/Autonomous-Driving-k9-trial
bash k9_trial/race.sh start
```

`[READY]`가 나오면 주행 준비와 녹화 연결이 확인된 것이다. L을 누르기 전에는 출발하지 않는다. 기록 경로가 같은 창에 표시된다. 이 창은 계속 열어둔다.

- VESC 장치가 없으면 모델 검사보다 먼저 USB 오류를 표시한다.
- 최초 계산시간·출력 대조는 **같은 부팅·같은 코드/모델/CPU·12시간 이내**의 통과 결과를 재사용한다. 첫 실행은 기존 p95≤25ms 검사를 수행한다. 실패를 무시하거나 기준을 늘리지 않는다.
- 실제 `/scan`, `/sensors/core`, K9 예측과 네 노드의 핵심 파라미터를 직접 확인한다. ROS daemon을 거치는 CLI 조회·대량 파라미터 덤프를 반복하지 않는다.
- 녹화기를 자동으로 먼저 시작한다. 라이다·VESC·예측·drive에 녹화기가 연결되고 DB가 생성돼야 READY가 나온다.
- 준비 중 오류 또는 준비 완료 후 USB·센서/예측 수신 끊김·VESC fault·녹화 종료가 발생하면 정지 요청을 보내고 이 명령이 시작한 런치·녹화를 종료한다. VESC 데이터 타임아웃은1초, 라이다·예측은0.2초다. 기존 노드의 키보드 heartbeat·scan 정지도 유지한다.

## 창 2: L / S

```bash
cd ~/Autonomous-Driving-k9-trial
bash k9_trial/race.sh key
```

**L 출발 / S 정지.** 영문 대소문자 모두 가능하고 Enter는 필요 없다. 입력할 때 이 창을 클릭한다.

S는 주행만 멈추며 **녹화는 계속된다.** 재출발은 같은 창에서 L. 키보드 창을 종료하려면 Ctrl+C를 사용한다.

**완전히 끝낼 때:** 창2에서 S → 창2 Ctrl+C → 창1 Ctrl+C. 창1이 `[SAVED]`를 표시할 때까지 기다린다. 런치와 녹화 모두 자동 정리한다.

## VESC 오류 즉시 확인

```bash
cd ~/Autonomous-Driving-k9-trial
bash k9_trial/race.sh vesc
```

| 출력 | 확인할 것 |
|---|---|
| `VESC USB 장치 없음` | VESC 전원·데이터 USB 케이블·커넥터. `/dev/ttyACM*` 자체가 없는 상태 |
| `USB는 보이지만 ... 경로가 없습니다` | USB는 인식됐지만 `/dev/sensors/vesc` udev 별칭이 없음. 임의의 ttyACM에 연결하지 않기 |
| `VESC 접근 권한 없음` | `id`와 장치 소유권 확인 |
| `[OK] VESC USB 경로/권한` | 직렬 장치가 존재하고 접근 가능. 펌웨어 통신은 start에서 실제 VESC 데이터 수신으로 확인 |

필요할 때만 커널 기록을 확인한다:

```bash
sudo dmesg -T | tail -n 25
```

`start`가 오류로 종료되면 표시된 `_settings/launch.log`, `_settings/recorder.log`에서 드라이버의 원래 오류를 확인한다. 전력 모드·클록·udev·권한은 자동 변경하지 않는다.

## 주행 후 파일 이름 확인

```bash
cd ~/Autonomous-Driving-k9-trial
bash k9_trial/race.sh list
```

최신 기준 K9 기록5개만 수정 시각 순으로 표시한다. smooth는 제외한다. 기록 형식은 기존과 같은 `~/drive_k9_limit8_a4_d7_cpu_YYYYMMDD_HHMMSS`와 바로 옆 `_settings`다. 분석용으로 두 폴더를 함께 가져온다.

## 확인 범위

이 운용 도구의 소프트웨어 검증은 모의 프로세스 정리·장치 오류 분류·검사 캐시·고정 실행 인자를 대상으로 한다. 노트북에는 ROS2 Foxy/실차가 없어 새 통합 실행을 Jetson에서 수행한 상태는 아니다. 오늘은 같은 두 명령으로 먼저 재현하고 로그와 기록이 남는지 확인한다. READY는 준비 상태이며 무접촉 완주 인증은 아니다.
