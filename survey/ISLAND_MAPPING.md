# 아일랜드·지름길 지도 수집 — SSH 방향키 조종

2026-12-15. **조종도 Jetson SSH 터미널 안에서 한다.** `survey/run.sh control`은 브라우저나 포트 전달 없이 터미널 방향키를 읽는다. 이전 브라우저 안내는 이 문서로 대체한다.

## 조작 방식

앞뒤 속도와 좌우 조향을 독립적으로 유지한다. **↑로 전진한 상태에서 ←를 추가하면 전진 속도를 유지하며 좌회전**한다. 반대로 ←로 조향을 먼저 정하고 ↑로 전진해도 된다.

| 입력 | 동작 |
|---|---|
| ↑ | 전진 목표 설정, 기본 최대 0.5m/s. 조향 목표 유지 |
| ↓ | 후진 목표 설정, 최대 0.3m/s. 조향 목표 유지 |
| ← / → | 조향 목표를 0.04rad(약2.3도)씩 좌/우 조절. 속도 유지 |
| C | 조향 목표를 중앙으로. 속도 유지 |
| S / Space | 정지하고 조향 중앙. 키를 놓은 뒤 새로 조작 |
| L | 혼합 모드에서 정지 후 Model5 자율주행으로 전환 |
| Q / Ctrl+C | 정지 후 조종 프로그램 종료 |

**일반 SSH 방향키는 키 해제 정보를 보내지 않는다.** 따라서 키를 뗀 즉시 조향 복귀/정지를 하는 방식이 아니다. 좌우 키를 놓아도 조향 목표가 남으므로 C로 중앙을 맞춘다. 수동 방향키/C 입력이 **0.8초 없으면 정지·중앙 복귀**한다. 전진 중에는 ↑를 누르고 있다가 ←/→로 조절하고, 직진으로 돌아오면 C를 누른 뒤 ↑를 다시 누른다. OS 키 반복은 마지막에 누른 키만 반복할 수 있다.

- Model5에서 수동으로 전환할 때 정지를 보내고 최소0.6초 기다린다. 수동에서 손을 떼어도 Model5가 자동 재개되지 않는다.
- 전후진 전환은 정지 명령과 바퀴 환산 속도0.15m/s 이하가0.5초 지속되는 것을 확인한다. 실제 차체 정지·슬립을 보장하는 지면 속도 센서는 아니다.
- 자율주행은 방향키 무입력0.8초로 멈추지 않는다. 기존 L/S 방식처럼 동작하며 S로 멈춘다.
- SSH 터미널 상태 질의 응답이1초 이상 없으면 두 모드 모두 정지한다. 지원되는 터미널의 포커스 이탈 보고도 정지로 처리한다. 재연결/포커스 복귀만으로 출발하지 않는다.
- 라이다·VESC 메시지 끊김, VESC fault, 중복 제어기도 정지 조건이다. 수동 모드는 자동 장애물 회피를 하지 않는다.

## 1. Jetson SSH 창 A — 업데이트와 런치

기존 주행·녹화·조종 프로그램은 정상 종료한 상태로 시작한다. Model5와 수동 조종을 함께 사용하려면:

```bash
cd ~/Autonomous-Driving-map-survey && git pull --ff-only origin trial/model5-map-survey-20261214 && export ROS_DOMAIN_ID=2 && bash survey/run.sh check && bash survey/run.sh drive
```

기존 설치를 사용하므로 이번 업데이트를 위한 colcon 재빌드는 필요 없다. Model5는 기존 상한1.5 / 가속1 / 감속3 / 최초 좌회전 보정을 유지한다. 새 코스에서 보정의 경로 선택은 미검증이다.

**전부 수동으로 수집하려면** 위 명령 끝의 `check && bash survey/run.sh drive` 대신 `manual-drive`를 사용한다. 이 모드는 Model5·GPU 추론을 실행하지 않는다.

```bash
cd ~/Autonomous-Driving-map-survey && git pull --ff-only origin trial/model5-map-survey-20261214 && export ROS_DOMAIN_ID=2 && bash survey/run.sh manual-drive
```

두 런치를 동시에 켜지 않는다.

## 2. Jetson SSH 창 B — 녹화

혼합 런치이면:

```bash
cd ~/Autonomous-Driving-map-survey && export ROS_DOMAIN_ID=2 && bash survey/run.sh record-island
```

수동 전용 런치이면 `record-island` 대신 `record-manual`을 쓴다. `Recording:`과 저장 경로가 나온 후 다음으로 간다.

- 혼합: `survey_island_model5_YYYYMMDD_HHMMSS`
- 수동 전용: `survey_island_manual_YYYYMMDD_HHMMSS`
- `_settings`, `/teleop`, `/survey/keyboard_status`, `/agent/control`을 함께 보존한다. 상태의 `source=survey_ssh_keyboard`로 SSH 조종임을 구분한다.

## 3. Jetson SSH 창 C — 조종

```bash
cd ~/Autonomous-Driving-map-survey && export ROS_DOMAIN_ID=2 && bash survey/run.sh control
```

바로 **이 SSH 창에서** 방향키와 L/S/C를 누른다. 기존 `keyboard`나 다른 조종기를 동시에 켜지 않는다. 수동 전용 녹화에서는 L이 비활성화된다. 터미널 상태가 계속 `SSH 터미널 응답 대기`라면 출발하지 않으며 해당 출력을 확인한다.

첫 실행은 바퀴를 띄워 ↑ 후 ←에서 전진과 조향이 함께 적용되는지, C·S·후진·무입력 정지가 맞는지 확인한다. 실제 VESC 후진과 지상 정지 거리는 로컬 테스트로 검증한 것이 아니다.

수동 속도를 바꾸려면 정지 후 C창을 Ctrl+C로 종료하고 다시 실행한다. 예:

```bash
cd ~/Autonomous-Driving-map-survey && export ROS_DOMAIN_ID=2 && bash survey/run.sh control --speed 0.8
```

수동 전진 최대1.0m/s, 후진 최대0.3m/s다. Model5의 자율 상한은 이 옵션으로 바뀌지 않는다.

## 4. 수집과 종료

1. 일반 경로로 전체 외곽을 연결하고, 공통 구간을 겹치면서 지름길도 통과한다.
2. 아일랜드 양면·분기·합류부를 반복 관측한다. 과거14랩 재현 대신 전체 경로와 벽 관측이 목표다.
3. 가능하면 차를 들어 옮기지 않고 경로를 연결한다. 들거나 벽을 움직였다면 시점을 남긴다.
4. C창에서 S → 약5초 더 녹화 → B창 Ctrl+C로 녹화 종료 → C와 A도 Ctrl+C로 종료한다. Ctrl+Z로 일시정지하지 않는다.
5. 정확한 파일 이름을 확인해 bag과 `_settings`를 노트북으로 함께 가져온다.

```bash
cd ~/Autonomous-Driving-map-survey && bash survey/run.sh list
```

새 본선 지도는 별도 출력에 만든다. 예선 K9와 기존 기준 지도 `exports/qualifying_20261214_211912`는 보존한다. 지도 수집·재구성은 이 세션, 학습은 연구실 WSL에서 진행한다.

## 검증 범위

SSH 바이트/부분 escape sequence/붙여넣기 차단, 속도·조향 독립 유지, 자동/수동 전환, 무입력·터미널 응답 끊김 정지를 로컬에서 검사한다. PTY 검사는 실제 터미널 입력 루프를 사용하되 ROS 발행을 stub으로 대체하며 모터 명령·차량 동역학 시뮬레이션을 수행하지 않는다. Jetson ROS2 Foxy 통합과 실차 작동은 현장 확인 대상이다.

터미널 응답은 [xterm의 DSR·focus/paste 규약](https://invisible-island.net/xterm/ctlseqs/ctlseqs.html)을 사용한다. 기존 브라우저 도구 파일은 이전 구현 기록으로 보존하지만 `run.sh control`에서는 실행하지 않는다.
