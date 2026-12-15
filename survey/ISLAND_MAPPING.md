# 아일랜드·지름길 지도 수집 — 동시 방향키 조종

2026-12-15. 지름길을 매 랩 자유롭게 사용할 수 있는 새 본선 코스의 **전체 벽과 두 경로를 기록**한다. 지도 수집·재구성은 이 세션에서 진행하고, 본선 학습은 연구실 WSL에서 별도로 수행한다.

브라우저가 실제 `keydown`/`keyup`을 받아 ↑+← 같은 동시 입력을 전달한다. SSH 터미널의 일반 키 입력만으로는 키 해제를 정확히 알 수 없으므로, **노트북 브라우저의 조종 영역에서** 조작한다. Jetson에는 추가 pip 패키지나 GUI 설치가 필요 없다.

## 조작

| 입력 | 동작 |
|---|---|
| ↑ | 저속 전진, 기본 최대 0.5m/s |
| ↓ | 저속 후진, 최대 0.3m/s |
| ↑+← / ↑+→ | 전진하며 좌회전 / 우회전 |
| ↓+← / ↓+→ | 앞바퀴를 해당 방향으로 꺾어 후진; 차 뒷부분의 이동 방향은 전진 때와 다름 |
| ← / → | 누르는 동안 조향각 증가, 최대 ±0.45rad |
| 좌우 키 해제 | 조향을 서서히 중앙으로 복귀 |
| 앞뒤 키 해제 | 속도 명령을 즉시 0으로 변경 |
| S 또는 Space | 정지. 누른 키를 놓은 뒤 새로 눌러야 재출발 |
| L | 혼합 모드에서만 Model5 자율주행으로 전환 |

수동 전환 시 Model5에 정지를 보내고 최소 0.6초 기다린다. 전후진 전환은 바퀴 환산 속도 0.15m/s 이하가 0.5초 지속되는 것도 확인한다. **키를 놓았다고 자율주행이 자동 재개되지 않는다.** 정지한 뒤 L로 명시적으로 복귀한다.

입력 연결이 0.3초 넘게 끊기거나 조종 영역 포커스가 빠지면 정지한다. 라이다·VESC 상태가 오래되거나 VESC fault, 중복 제어기가 확인돼도 정지한다. 이 수치는 소프트웨어 명령 정지 조건이며 실제 차체가 즉시 정지한다는 뜻은 아니다. 수동 조종에는 자동 장애물 회피 기능이 없다.

## 1. Jetson: 업데이트

기존 주행·녹화·키보드 프로그램을 정상 종료한 상태에서 실행한다. 기존 설치를 사용하고 새 코드는 `survey/` 아래에만 있으므로 이번 업데이트만을 위한 colcon 재빌드는 필요 없다.

```bash
cd ~/Autonomous-Driving-map-survey
git pull --ff-only origin trial/model5-map-survey-20261214
export ROS_DOMAIN_ID=2
```

## 2. Jetson 터미널 A: 수집용 차량·센서 실행

새 코스 전체를 직접 훑으려면 다음 **수동 전용** 모드가 단순하다. Model5·PyTorch·GPU 추론을 실행하지 않는다. 기존 VESC·서보·LiDAR·TF·mux 설정을 사용한다.

```bash
cd ~/Autonomous-Driving-map-survey
export ROS_DOMAIN_ID=2
bash survey/run.sh manual-drive
```

**Model5와 수동 조종을 섞으려면** 위 명령 대신 아래를 사용한다. Model5의 기존 설정은 상한 1.5, 가속1, 감속3, 최초 좌회전 보정 활성화다. 새 코스에서 보정의 경로 선택은 검증되지 않았다. 두 런치를 함께 켜지 않는다.

```bash
cd ~/Autonomous-Driving-map-survey
export ROS_DOMAIN_ID=2
bash survey/run.sh check && bash survey/run.sh drive
```

## 3. Jetson 터미널 B: 녹화

수동 전용 런치를 골랐으면:

```bash
cd ~/Autonomous-Driving-map-survey
export ROS_DOMAIN_ID=2
bash survey/run.sh record-manual
```

Model5 혼합 런치를 골랐으면 `record-manual` 대신 `record-island`를 사용한다. 녹화가 시작되어 `Recording:`과 파일 경로가 나온 후 다음 단계로 간다. 기존 `agent_keyboard`는 열지 않는다.

수동 전용 이름은 `survey_island_manual_YYYYMMDD_HHMMSS`, 혼합은 `survey_island_model5_YYYYMMDD_HHMMSS`다. `_settings`가 함께 저장된다. `/teleop`, `/survey/keyboard_status`, `/agent/control`을 기록하므로 수동·자율 구간과 명령을 나중에 구분할 수 있다.

## 4. 노트북 로컬 터미널 C: 조종 연결

아래는 **Jetson SSH 안이 아니라 노트북 로컬 터미널**에서 실행한다. 이 명령 하나가 SSH 포트 전달과 Jetson 조종 프로그램을 함께 실행한다. IP가 바뀌었으면 실제 Jetson 주소로 바꾼다.

```bash
ssh -t -o ExitOnForwardFailure=yes -L 8765:127.0.0.1:8765 team2@10.106.0.206 'cd ~/Autonomous-Driving-map-survey && export ROS_DOMAIN_ID=2 && bash survey/run.sh control'
```

노트북 브라우저에서 **http://127.0.0.1:8765** 를 열고 조종 영역을 클릭한다. 처음에는 바퀴를 띄운 상태로 방향·후진·키 해제·S 정지를 확인한다. 실제 차량에서의 후진 작동과 정지 거리는 이번 로컬 검사로 검증한 것이 아니다.

그 다음 지상에서 방향키로 저속 수집한다. 수동 전용이면 L 버튼은 비활성화된다. 혼합 모드이면 L로 Model5를 시작할 수 있고, 방향키를 누르면 수동으로 전환한다. 기존 SSH의 `keyboard` 명령과 새 `control`을 동시에 켜지 않는다.

속도를 조정하려면 정지한 뒤 C를 Ctrl+C로 종료하고, 같은 SSH 명령 끝의 `control`에 `--speed 0.3` 또는 `--speed 0.8`을 붙인다. 수동 전진 최대 1.0m/s, 후진 최대 0.3m/s다. 이 옵션은 Model5 자율주행 상한을 바꾸지 않는다.

## 5. 실제 수집 경로와 종료

1. 전체 외곽을 따라 일반 경로를 한 번 연결한다.
2. 공통 구간을 겹치면서 지름길을 통과하는 경로도 연결한다.
3. 아일랜드 양쪽 면·분기·합류부를 반복 관측한다. 필요하면 방향을 바꿔 가려진 벽을 본다.
4. 이번에는 과거의 14랩을 목표로 삼지 않는다. 두 경로와 가려진 벽을 모두 관측하는 것이 목표다.
5. 차를 들어 옮기거나 벽을 움직였으면 시점을 기록한다. 가능하면 바퀴로 이어서 이동해 같은 지도에 연결한다.
6. 조종창에서 S로 정지하고 약 5초 더 녹화한다. B에서 Ctrl+C로 녹화를 마친 뒤 C와 A도 Ctrl+C로 종료한다. Ctrl+Z는 사용하지 않는다.

Jetson에서 정확한 파일 이름을 확인한다.

```bash
cd ~/Autonomous-Driving-map-survey
bash survey/run.sh list
```

노트북에서는 해당 bag과 `_settings`를 함께 가져온다. 아래 이름은 실제 출력으로 바꾼다.

```bash
scp -r 'team2@10.106.0.206:/home/team2/survey_island_manual_YYYYMMDD_HHMMSS*' /home/jiwon/projects/
```

새 본선 지도는 새 출력 폴더에 만든다. 예선 K9·기존 기준 지도 `exports/qualifying_20261214_211912`는 덮어쓰지 않는다. 전체 관측 여부와 정합 상태를 확인한 후 필요한 부분만 추가 수집한다.

## 범위와 검증

- 기존 Model5·좌회전 보정·차량/센서 보정 파일과 K9 작업 폴더는 변경하지 않았다.
- 브라우저 입력·HTTP·명령 상태 전환은 노트북에서 검사한다. 차량 궤적 시뮬레이션이나 학습이 아니다.
- 실제 ROS2 Foxy 통합, Jetson 실행, VESC 후진과 실차 지도 수집은 현장 확인 대상이다.
- 수동 입력이 포함된 bag은 지도 작성 자료이며 자율주행 완주 성능의 증거로 세지 않는다.
