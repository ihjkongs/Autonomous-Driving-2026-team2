이 검사는 모델24+기존 보정의 ROS 입력→명령 지연을 조사한다. 잘 주행했던 코드
`502b628`과 현재 비교 코드 `7f5ce87`을 구→신→신→구 순서로 실행한다.
두 버전 모두 같은 원본 정책 파일과 같은 로스백 입력을 사용한다.
정책이나 제어식을 수정하는 작업, 실차 주행 시험, 주행 허가 검사는 아니다.

**현재까지 확인한 사실**

- Jetson에서 두 버전의 정책 실행기만 비교하면 중앙값 약19.2~19.6ms,
  동일 입력에 대한 출력 차이는0이었다.
- 이후10W로 복구한 전후 사전검사에서 중앙값19.28→15.25ms,
  p9519.96→15.87ms가 관찰되었다. 이 결과는 실제 ROS 입출력 지연의 해소를
  보증하지 않는다. 실제 충돌 주행 기록에서는 스캔 수신→예측 중앙값이 약136ms였다.
- 전력 모드는 마지막 확인 상태인MODE_10W_DESKTOP, ID5를 유지한다.

**무엇을 실행하는가**

1. Git에서 두 시점의 agent_node, standalone_policy 및 관련 도우미 코드를 읽는다.
   체크아웃이나 설치 파일 교체를 하지 않는다.
2. 오늘 충돌 로스백의 시작4.3초부터12초 분량을 원래 기록 수신 간격으로 재생한다.
   `/scan`만 읽고, 센서 메시지의 과거 시각은 현재 ROS 시각으로 옮긴다.
   같은 입력을 재생하는 검사이므로 실제 차량 위치나 주행 결과를 재현하는 것은 아니다.
3. 재생기/관측기와 모델 실행기를 별도 프로세스로 실행한다.
   ROS_DOMAIN_ID=87, `/runtime_audit/` 토픽을 사용한다.
4. dry_run=true, keyboard_control=false를 강제하고, `/drive`, `/ackermann_cmd`,
   `/commands/*` 등 허용 목록 밖의 명령 발행 시도는 차단한다.
   VESC, 라이다 드라이버, mux, odometry 노드를 실행하지 않는다.
5. 두 버전을 각각2회씩 실행하고, 각 회차의 처음8개 입력은 통계에서 제외한다.
   원시 시각과 명령은 제외한 입력까지 모두 남긴다.

**Jetson에서 실행**

기존 주행 런치와 rosbag 기록을 종료한 상태에서 아래를 실행한다.
기존 main 및 다른 브랜치의 미커밋 변경이 있어도 진단 파일만 별도로 읽는다.
colcon 빌드는 필요하지 않다. 정책 상한6은 계산 피드백 조건이며 차량이 출발하지 않는다.

```bash
cd ~/Autonomous-Driving-2026-team2
source /opt/ros/foxy/setup.bash
source install/setup.bash
source ~/venv/torch210/bin/activate

sudo nvpmodel -q

git -c credential.helper= -c core.askPass= fetch \
  https://github.com/ihjkongs/Autonomous-Driving-2026-team2.git \
  diagnostics/model24-ros-latency-20261211

AUDIT_TOOL=$(mktemp /tmp/model24_ros_latency.XXXXXX.py)
git show FETCH_HEAD:tools/audit_model24_ros_latency.py > "$AUDIT_TOOL"

test -s "$AUDIT_TOOL" && /home/team2/venv/torch210/bin/python "$AUDIT_TOOL" \
  --project-root "$PWD" \
  --bag "$HOME/drive_model24_exit_limit6_20261211_121839" \
  --device cuda:0 --cap 6 \
  --output "$HOME/model24_ros_ab_$(date +%Y%m%d_%H%M%S)"
```

`nvpmodel -q`가ID5인지 확인한다. 다른 값이면 이 비교 전에 확인한10W 조건과
다르므로 결과와 함께 그 사실을 알려야 한다. 이 도구는 전력 모드를 변경하지 않는다.
Git fetch가 실패했다면 진단 파일을 꺼내는 단계로 진행하지 않는다.
GitHub의 진단 브랜치를 main에 병합하거나 그 브랜치로 전환할 필요는 없다.

첫 모델을 불러올 때 잠시 기다릴 수 있다. 보통 약1~3분을 예상하지만 Jetson의
초기 로딩 상태에 따라 달라진다. 종료하려면Ctrl+C를 누른다. 실행한 자식 프로세스를
정리하며, 완성된 회차 통계와 오류는 출력 폴더에 보존한다.

**결과 읽기**

화면에 나오는4개의 `median/p95` 줄과 마지막 `Report:` 경로를 전달하면 된다.
각 값의 단위는 이름에`ms`가 붙으면 밀리초이며, 앞은 중앙값, 뒤는p95이다.

| 값 | 의미 |
|---|---|
| publish_to_callback_ms | 입력 발행→모델 콜백 진입. DDS 전달과 프로세스 대기를 함께 포함 |
| preprocess_ms | 원본 LaserScan을1080개 모델 입력으로 변환한 시간 |
| predict_ms | 정책 실행 시간. CPU/GPU 전송·출력 회수와 내부 명령 피드백을 포함 |
| observer_scan_to_command_ms | 별도 관측 프로세스의 스캔 수신→계산된 명령 수신. 앞선 rosbag 지표와 유사한 측정 |
| newer_scans_at_command | 명령 발행 완료 시 이미 발행된 더 최신 스캔 수. 개수이며ms가 아님 |

각 폴더의`summary.json`에는 더 자세한 단계별 시간, 누락/거절 수와 재생기 지연이 있다.
`agent.json`, `feed.json`에는 스캔별 시각을, 각`.log`에는 원래 노드의 로그를 보존한다.
루트`summary.json`에는 전체 결과와 전후 CPU/GPU 주파수 범위·온도 조회값을 보존한다.
시스템에서 읽을 수 없는 상태 파일은 생략된다.

**판단 범위와 다음 분기**

- 구버전만 반복적으로 느리다면 실행 코드의 어느 변경에서 차이가 생기는지 좁힌다.
- 계산은 짧고 콜백 진입 전 시간만 길다면 DDS/스케줄링 및 동시 작업을 조사한다.
- 두 버전 모두 짧다면 이 분리된 환경에서는 기존136ms 지연이 재현되지 않은 것이다.
  실제 동시 노드와 기록 부하에서의 확인이 더 필요하다.
- 입력 재생기 자체의p95 지연이5ms를 넘으면 화면에 안내한다. 이 경우 입력 주기가
  밀린 영향도 통계에 포함되므로 런타임 비교를 그대로 확정하지 않는다.
- 키보드 처리, 센서 이더넷 수신, VESC/mux/odometry와 rosbag 기록 부하는 제외된다.
  이 검사 결과만으로 실차 충돌 원인 규명이나 주행 안전성을 선언하지 않는다.
- ROS 콜백은 실제 경과시간을 사용한다. 두 버전의 호출 간격이 조금씩 달라지므로
  이 검사에서 명령 값이 비트 단위로 같아야 하는 것은 아니다. 앞선 고정시각 정책
  비교와 목적이 다르다.

**검증 상태**

노트북에서는SQLite 읽기/입력 선택/통계 결합/발행 차단을 검사하고, 두 Git 버전의
실제 콜백에 계측을 붙였을 때 고정 시각·동일 입력의 명령이 보존되는지 검증했다.
실제 정책을 사용하는 비교도 포함한다. 노트북에는ROS가 없어서 실제 DDS 통신과
Foxy 실행은 아직 검증하지 못했다. Jetson 최초 실행에서 오류가 나면 주행하지 않고
출력 폴더의로그로 진단한다.

사용한API는[Foxy rclpy Node 소스](https://github.com/ros2/rclpy/blob/foxy/rclpy/rclpy/node.py),
[Publisher 소스](https://github.com/ros2/rclpy/blob/foxy/rclpy/rclpy/publisher.py),
[QoS 소스](https://github.com/ros2/rclpy/blob/foxy/rclpy/rclpy/qos.py)와 대조했다.
