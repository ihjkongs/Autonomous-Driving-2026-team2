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
