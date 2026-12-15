# 준비 작업 검증 — 2026-12-14

- 기준 커밋 `609ef2a`는 최초 좌회전 보정 커밋 `55f7d09`에 원본 지도 자료만 추가한 커밋이다. `src/`와 `maps/`는 기준 커밋과 내용이 같다.
- 원본 `qualifying_mapping_model5_leftassist_20261201_214851`의 스캔과 기록된 모델 출력을 최초 보정 코드로 재처리했다. 대응 예측21,408개, 보정 진입14회, 실제 조향 명령과 최대 차이1.2e-8rad. 새 궤적 시뮬레이션이나 학습은 수행하지 않았다.
- 원본 mux 명령과 모터 출력22,697쌍에서 `ERPM=3350×speed`가 일치했다. 서보 명령22,695쌍에서는99.9956%가 `servo=steer+0.512`와 일치했다. 나머지1쌍은 시간 근접 대응의 한계가 있어 전체 일치로 표기하지 않았다.
- 역사적 보정·속도 제한·스캔 전처리·TorchScript·launch 파라미터·속도 명령 테스트와 신규 실제 DB 녹화 증가 확인 테스트: **62개 통과**.
- 원본 Model5를 실제 역사적 런타임으로 CPU에서 로드하고 고정 실측 스캔을 처리했다. 메타데이터4프레임 입력이 유효하며 유한한 조향·속도가 나왔다. Jetson CUDA의 처리시간은 이 로컬 결과로 대신하지 않는다.
- shell 문법, Git 공백 검사 및 원본 파일 해시 대조 통과.
- 새 ROS 직접 조회·현장 녹화 도구는 이 노트북에 ROS2 Foxy와 실제 장치가 없어 통합 실행하지 못했다. Jetson에서 `check` 후 실제 파라미터와 live 메시지를 검사하고, 녹화 DB 증가까지 확인하도록 구성했다.
- 실제 현재 트랙 주행, 신규 지도 생성 및 원본 대비 전체 트랙 오버레이는 새 rosbag 수집 후 수행한다.

테스트 명령:

```bash
PYTHONPATH="$PWD/src/f1tenth_ros/f1tenth_stack" \
  /home/jiwon/venv/torch210/bin/python -m pytest -q \
  survey/tests/test_recording.py \
  src/f1tenth_ros/f1tenth_stack/test/test_left_turn_assist.py \
  src/f1tenth_ros/f1tenth_stack/test/test_speed_limiter.py \
  src/f1tenth_ros/f1tenth_stack/test/test_policy_input.py \
  src/f1tenth_ros/f1tenth_stack/test/test_standalone_policy.py \
  src/f1tenth_ros/f1tenth_stack/test/test_agent_launch_parameters.py \
  src/f1tenth_ros/f1tenth_stack/test/test_agent_speed_commands.py
```

## 녹화 준비 대기 보완

센서는 스트리밍하지만 agent의 정책 로딩이 진행 중일 때, 최초5초 파라미터 응답 대기가 만료될 수 있었다. 녹화 도구가 `/drive` 발행자 생성까지 최대90초 대기하고, 일시정지된 agent(`T`/`t`)와 중복 발행자를 별도로 표시하도록 수정했다. 파라미터 응답 대기는10초로 조정했다. 주행 코드·모델·센서 설정·주행 중 timeout과 속도 제한은 변경하지 않았다.

수집 도구 테스트8개 통과. 실제 Foxy 서비스와 Jetson 통합 동작은 현장 확인 대상이다.

## 2026-12-15: 아일랜드 지도용 동시 방향키 조종

- 새 `survey/tools/keyboard_control.py`는 키별 누름 상태를 독립적으로 처리한다. ↑+← 동시 전진·조향, 키 해제 시 속도0/조향 복귀, 전후진 전환 시 정지 대기, S·포커스 이탈·통신 지연·센서 오류의 정지 및 재시작 조건을 검사했다.
- 기존 Model5/보정/입력 처리/명령 검사와 수집 도구를 포함한 **자동 테스트 94개 통과**. `bash -n`, Python 컴파일 및 `git diff --check` 통과.
- 실제 headless Chrome의 키 누름·해제 이벤트 → HTTP → 명령 상태를 연결해 검사했다. 전진 좌회전, 좌키만 해제, 전진키 해제, L 자율 전환, 후진 우회전, 포커스 이탈, S 정지, 버튼 전환, 수동 전용 모드의 L 비활성화를 확인했다. headless 테스트는 브라우저 포커스 에뮬레이션을 사용한다.
- 브라우저 검사는 ROS를 import하지 않고 차량 명령을 발행하지 않는다. 키 이벤트를 명령 값으로 바꾸는 검사이며 차량 동역학 시뮬레이션·정책 학습이 아니다. [검사 JSON](reports/island_keyboard_browser_20261215.json), [화면](reports/island_keyboard_ui_20261215.png).
- `original_session.json`에 고정한 원본 파일 **14개 해시가 모두 일치**했다. `src/`의 Model5·보정·전처리·런치·VESC·센서 설정과 K9 작업 폴더는 변경하지 않았다.
- `manual-drive/record-manual/control`은 정책 노드 없이 수동으로 수집한다. `drive/record-island/control`은 기존 Model5에 L/S와 수동 조종을 결합한다. 녹화 모드를 읽어 수동 전용일 때 자율 출발을 막고, `/teleop`과 `/survey/keyboard_status`를 함께 기록한다.
- **Jetson ROS2 Foxy 통합·VESC 실제 후진·현장 정지 거리·신규 지도 완성도는 미검증**이다. 첫 현장 실행은 바퀴를 띄워 키 조합·방향·정지를 확인한 후 저속 수집한다.

브라우저 검사 재실행(노트북, Google Chrome 설치 환경):

```bash
/home/jiwon/venv/torch210/bin/python survey/tests/browser_check.py
```

## 2026-12-15: 사용자 요청으로 SSH 터미널 직접 조종으로 변경

- **현재 `survey/run.sh control`은 `control_ssh.py`를 실행한다.** 브라우저·HTTP 서버·포트 전달 없이 SSH 터미널에서 조종한다. 앞 절의 브라우저 구현과 검사는 이전 구현 기록이다.
- SSH는 일반 방향키의 key-up을 전달하지 않으므로 속도·조향 목표를 독립 유지한다. ↑ 이후 ←는 전진 속도를 유지하며 조향 목표만0.04rad 증가한다. C는 속도를 유지하며 중앙 복귀, S/Space는 정지다. **키 해제 즉시 정지가 아니라 수동 입력0.8초 없음으로 정지**한다.
- 기존 검사와 SSH parser/전환/입력 lease/터미널 응답 끊김/analog target 범위 검사를 포함해 **127개 테스트 통과**했다.
- PTY에서 실제 `control_ssh.py`의 raw 입력 루프를 실행했다. 터미널 상태 응답, 전진 후 미세 조향, C 중앙 복귀, L 출발, 터미널 응답 중단 시 정지, 재연결 시 정지 유지, bracketed paste 출발 차단, Ctrl+C 종료와 termios 원상복구를 확인했다. 이 검사는 ROS 발행만 stub으로 대체했으며 실제 ROS/모터/차량 시뮬레이션을 실행하지 않았다.
- 원본 런타임14개 파일 해시 일치. 기존 Model5·좌회전 보정·보정값·K9·연구실 학습 코드는 변경하지 않았다. [검증 JSON](reports/island_ssh_validation_20261215.json).
- 센서·ROS 배선은 새 `control_ros.py`로 공유하고 SSH에 터미널 응답 watchdog을 추가했다. 실제 SSH 클라이언트 호환성과 Jetson Foxy/실차 작동은 현장 확인 대상이다.
