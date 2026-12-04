# 지도 · 라이다 · 차량 위치 모니터 사용 안내

작성일: 2026-12-04, 한국 시간. 패키지: `f1tenth_monitor`.

이 프로그램은 기존 지도 위에 차량의 **추정 위치·방향**, 라이다 점, 지나온 궤적을 표시한다.
속도 명령, 원본 모델 출력, ERPM 환산 속도, 모터 전류, 배터리 전압도 함께 볼 수 있다.
기본 화면은 브라우저이고, RViz2 설정도 제공한다. 노트북에는 ROS가 없어도 된다.

위치는 GPS 실측값이 아니다. AMCL이 라이다와 기존 지도를 비교해 추정한다.
현재 `/odom`의 회전은 조향 명령에서 계산될 수 있으므로, 이를 독립적인 실측 방향으로 취급하지 않는다.
이 패키지는 주행 모델·VESC 보정값을 수정하지 않으며, 모터·서보·`/drive` 명령을 발행하지 않는다.
화면의 ‘시작 위치 지정’은 위치 추정의 초기값만 보낸다. 차량의 출발은 기존 키보드 창의 `l`, 정지는 `s`다.

## 1. 세 가지 실행 모드

| 모드 | 실행 장소 | 위치의 출처 | 용도 |
|---|---|---|---|
| ROS 없는 미리보기 | 노트북 | 지도 제작 당시 계산한 SLAM 궤적 | 지금 바로 화면·사용법 확인 |
| 실시간 | 젯슨 + 노트북 브라우저 | 현재 라이다·TF를 이용한 AMCL | 실차 위치와 주행 상태 관찰 |
| 로스백 재생 | ROS가 있는 젯슨 등 + 브라우저 | 저장된 센서로 AMCL을 다시 실행 | 과거 주행의 지도상 위치 분석 |

미리보기의 과거 SLAM 궤적을 새 주행의 AMCL 결과로 혼동하지 않도록 화면에 출처를 표시한다.
기본 지도는 `maps/qualifying_20261201/map.yaml`이다. 원래 ROS용 지도를 사용하며,
unknown 영역을 벽으로 바꾼 시뮬레이터용 `map_sim.yaml`은 기본으로 사용하지 않는다.

## 2. 노트북에서 지금 화면 확인하기

노트북의 **로컬 터미널**에서 실행한다.

```bash
cd /home/jiwon/projects/Autonomous-Driving-2026-team2
source /home/jiwon/venv/torch210/bin/activate
bash tools/track_monitor.sh preview
```

브라우저에서 **http://127.0.0.1:8765** 를 연다.
포함된 60초 기록은 12월 1일 지도 제작 주행의 실제 라이다와 최적화된 SLAM 궤적이다.
속도·전류는 같은 시각의 기록이며, ERPM 환산 계수는 3350/offset0이다.
이 모드에서는 실차나 ROS에 연결하지 않고, 위치 초기화 버튼도 비활성화된다.

`Address already in use`가 나오면 이미 실행 중인 화면을 열거나 다른 포트를 지정한다.

```bash
bash tools/track_monitor.sh preview --port 8768
```

이때 주소는 http://127.0.0.1:8768 이다. 종료는 실행 터미널에서 `Ctrl+C`.
지도만 확인하려면 `bash tools/track_monitor.sh map-only`를 사용한다.

다른 노트북에서는 Python3.8 이상 환경에 아래 의존성을 설치한다.

```bash
python -m pip install -r src/f1tenth_ros/f1tenth_monitor/requirements-preview.txt
```

## 3. 젯슨 준비: 처음 한 번

아래는 모두 **젯슨 SSH 터미널**에서 실행한다. 현재 사용 중인 ROS 환경을 먼저 읽는다.

```bash
cd ~/Autonomous-Driving-2026-team2
git pull --ff-only origin main
source install/setup.bash
echo "$ROS_DISTRO"
```

`foxy` 등 ROS 배포판 이름이 나와야 한다. 비어 있으면 `ls /opt/ros`로 설치된 이름을 확인하고,
예를 들어 실제로 `foxy`가 있을 때 `source /opt/ros/foxy/setup.bash`를 실행한다.
프로젝트가 수정되어 pull이 거부되면 변경 내용을 보존하고 원인을 확인한다. `git reset --hard`로 지우지 않는다.

AMCL·지도 서버·생명주기 관리자를 설치한다. 주행 경로 계획기나 Nav2 차량 제어기는 실행하지 않는다.

```bash
sudo apt update
sudo apt install \
  "ros-${ROS_DISTRO}-nav2-amcl" \
  "ros-${ROS_DISTRO}-nav2-map-server" \
  "ros-${ROS_DISTRO}-nav2-lifecycle-manager" \
  python3-venv
```

모니터용 Python 환경을 따로 만들어 기존 PyTorch 환경과 분리한다.

```bash
python3 -m venv --system-site-packages ~/venv/track-monitor
~/venv/track-monitor/bin/python -m pip install \
  -r src/f1tenth_ros/f1tenth_monitor/requirements-preview.txt

colcon build --symlink-install --packages-select f1tenth_monitor
source install/setup.bash

ros2 pkg prefix nav2_amcl
ros2 pkg prefix f1tenth_monitor
```

각각 경로가 출력되면 패키지가 발견된 것이다. 이 노트북에는 ROS가 없어 로컬에서 실제 colcon/AMCL 실행은 검증하지 못했다.
처음 젯슨에 설치했을 때는 아래 순서로 정지 상태의 지도 정렬부터 확인한다.

## 4. 실시간 실행

### 4-1. 차량의 센서·드라이버 실행

**이미 기존 주행 런치가 켜져 있다면 다시 실행하지 않는다.** 기존 `/scan`, `/odom`, TF를 그대로 사용한다.
화면만 먼저 확인하고 싶으면 별도 젯슨 SSH 창에서 다음처럼 모델 없이 센서·차량 스택을 실행할 수 있다.

```bash
cd ~/Autonomous-Driving-2026-team2
source install/setup.bash
ros2 launch f1tenth_stack bringup_launch.py \
  enable_agent:=false \
  vesc_config:=/home/team2/Autonomous-Driving-2026-team2/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml
```

정상 상태에는 `/scan`, `/odom`, `odom → base_link`, `base_link → laser`가 있어야 한다.
VESC USB가 없으면 `/odom`도 준비되지 않을 수 있다.

```bash
ls -l /dev/sensors/vesc /dev/ttyACM*
ros2 topic hz /scan
```

`topic hz` 확인은 `Ctrl+C`로 종료한다.

### 4-2. 모니터·위치 추정 실행

새 **젯슨 SSH 창**에서:

```bash
cd ~/Autonomous-Driving-2026-team2
source install/setup.bash

ros2 launch f1tenth_monitor monitor_launch.py \
  project_root:=/home/team2/Autonomous-Driving-2026-team2 \
  monitor_python:=/home/team2/venv/track-monitor/bin/python
```

다음 네 프로세스가 실행된다.

| 프로세스 | 역할 |
|---|---|
| `track_map_server` | 예선 지도를 ROS 토픽으로 제공 |
| `track_amcl` | 라이다와 지도를 비교해 `map → odom` 추정 |
| `track_lifecycle_manager` | 지도 서버와 AMCL의 활성화 관리 |
| `track_monitor` | 화면용 데이터·궤적·상태, 브라우저 서버 |

모니터가 시작됐다고 차량이 출발하지는 않는다.

### 4-3. 노트북에서 화면 연결

노트북 **로컬 터미널**에서 SSH 터널을 연다.

```bash
ssh -N \
  -o ExitOnForwardFailure=yes \
  -o ServerAliveInterval=30 \
  -L 8766:127.0.0.1:8765 \
  team2@10.106.0.206
```

비밀번호를 넣은 뒤 출력 없이 대기하는 것이 정상이다. 이 창은 열어 둔다.
노트북 브라우저에서 **http://127.0.0.1:8766** 을 연다.
로컬 미리보기의 8765와 겹치지 않도록 터널의 노트북 쪽 포트를 8766으로 정했다.
젯슨 IP가 바뀌면 주소를 바꾼다. 젯슨 SSH 창의 `echo "$SSH_CONNECTION"`에서 세 번째 값이 접속 중인 젯슨 주소다.

### 4-4. 시작 위치와 방향 지정

1. 차량을 정지 상태로 둔다.
2. 화면의 **시작 위치 지정**을 누른다.
3. 지도에서 차량 중심 위치를 누른 채, **차량 앞쪽 방향으로 드래그**한다.
4. 보라색 차량·화살표가 실제 배치와 맞는지 확인하고 **위치 추정 시작**을 누른다.
5. 빨간 라이다 점이 지도 벽과 겹치고, 상태가 **추적 중**인지 확인한다.

검은색은 벽, 흰색은 관측된 빈 공간, 회색은 미관측 영역이다.
벽·미관측 영역 바깥에 초기 위치를 보내면 거부한다.
초기 위치를 잘못 지정하면 다시 지정한다. 대칭적인 구간에서는 다른 위치로 잘못 맞을 수 있으므로
녹색 상태 표시만 믿지 말고, 차량이 있는 구간과 벽 모양도 비교한다.
좌표축 +Y는 화면 위쪽이다. 지도에 지리적 북쪽을 측정한 것은 아니다.

### 4-5. 기존 방식으로 주행

기존 모델 런치를 사용하고, 키보드 창에서 `l`로 출발한다.
모니터는 주행 모델에 위치·지도를 입력하지 않는다. 지금 모델 8의 라이다 입력 방식은 그대로다.
현재 속도 보정과 가감속 설정도 바꾸지 않는다.

### 4-6. 종료

차량이 주행 중이면 **먼저 기존 키보드 창에서 `s`로 정지**한다.
그다음 기록·모니터·차량 런치·SSH 터널을 필요한 순서로 `Ctrl+C` 종료한다.
브라우저를 닫거나 모니터를 종료하는 것은 차량 정지 명령이 아니다.

## 5. 화면 읽는 법과 조작

| 항목 | 의미 |
|---|---|
| 파란 차량·화살표 | 지도상 `base_link` 추정 위치·방향 |
| 빨간 점 | 같은 시각의 `map → laser` 변환으로 그린 라이다 |
| 초록 선 | 위치 추정이 유효했던 구간의 최근 궤적 |
| 점선 타원 | AMCL 위치 공분산의 약2표준편차 범위. 절대 오차 보장은 아님 |
| 위치 불확실 | AMCL 분산이 크거나 지도·라이다 일치가 부족함 |
| 데이터 지연·회색 차량 | 오래된 마지막 위치. 현재 위치처럼 갱신하지 않음 |
| 지도·라이다 일치도 | 지도 벽 20cm 이내의 센서 점 비율. 정확도·완주 보장 아님 |
| 차량 속도 | 설정 파일의 계수로 계산한 `(ERPM-offset)/gain` |
| 최종 속도 명령 | `/drive`에 발행된 값. 실제 속도와 다름 |
| 모델 원본 속도 | 제한·응답 보정 전 `/agent/prediction` |

기본 추적 판정은 센서 점40개 이상, 벽20cm 이내 비율55% 이상,
AMCL 위치 표준편차0.5m 미만·방향25도 미만을 요구한다.
이 기준은 상태 표시용이며 차량의 주행·정지를 제어하지 않는다.
지도는 라이다로 만든 SLAM 추정이고, 동적 물체·지도 변경·스캔 왜곡·대칭 때문에 판정이 틀릴 수 있다.
빠른 주행에서는 1회 스캔을 얻는 동안 차량이 움직이므로 센서 점이 완벽하게 벽에 붙지는 않는다.

| 조작 | 동작 |
|---|---|
| 휠 / ＋ / − | 지도 확대·축소 |
| 지도 드래그 | 지도 이동 |
| ⊡ 또는 Home | 지도 전체 보기 |
| 차량 추적 또는 F | 차량을 화면 가운데로 따라가기 |
| Escape | 시작 위치 지정 취소 |
| 라이다·주행 궤적·위치 불확실성 | 레이어 표시 전환 |
| 궤적 지우기 | 화면용 궤적만 초기화 |

브라우저는 약5Hz, AMCL용 스캔과 지도 위치 표시는 기본10Hz다.
주행용 원본 `/scan`을 변경하거나 느리게 하지 않는다.
브라우저 궤적은 최근4000점, RViz 경로는 최근1200점·현재 연결 구간으로 제한한다.
크게 위치가 바뀌면 이전 위치와 가짜 직선을 잇지 않고 구간을 나눈다.

## 6. 기존 로스백으로 AMCL을 다시 실행

이 기능은 미리보기와 다르다. **기록된 센서와 TF로 AMCL을 새로 실행**한다.
현재 노트북에는 ROS가 없으므로, ROS가 설치된 젯슨 등에서 실행한다.

별도 젯슨 SSH 창을 열고, 실차와 구분되는 ROS 도메인42를 사용한다.

```bash
cd ~/Autonomous-Driving-2026-team2
source install/setup.bash
export ROS_DOMAIN_ID=42

ros2 launch f1tenth_monitor monitor_launch.py \
  project_root:=/home/team2/Autonomous-Driving-2026-team2 \
  monitor_python:=/home/team2/venv/track-monitor/bin/python \
  use_sim_time:=true \
  port:=8770 \
  replay_bag:=/home/team2/drive_model8_response_active_limit6_20261203_171510 \
  replay_rate:=1.0
```

노트북의 새 로컬 터미널에서:

```bash
ssh -N -o ExitOnForwardFailure=yes \
  -L 8770:127.0.0.1:8770 team2@10.106.0.206
```

http://127.0.0.1:8770 에서 화면을 열고 일시정지한 뒤 초기 위치를 지정하고 재생한다.
AMCL이 위치를 수렴시키려면 스캔 처리가 필요하므로 초기 위치를 보낸 뒤 재생을 진행해야 한다.
위치가 맞으면 과거 라이다와 차량 궤적이 표시된다.

플레이어는 `/scan`, `/odom`, 필요한 TF, `/sensors/core`만 원래 이름으로 재생하고,
`/drive`와 예측은 `/track_monitor/recorded_drive`, `/track_monitor/recorded_prediction`으로 바꾼다.
`/commands/*`, 과거 `map → odom`, 과거 초기 위치 등은 재생하지 않는다.
원본 `/scan`이 실차 모델에 들어가지 않도록 **도메인42 분리도 유지**한다.
재생 창의 일시정지는 기록만 멈추며 실제 차량 정지 기능이 아니다.
중간 위치 탐색·시작으로 되감기는 ROS 시간·TF 상태 초기화가 필요하므로 이 버전의 ROS 재생에는 제공하지 않는다.
처음부터 보려면 런치를 종료하고 다시 실행한다. SQLite3 rosbag2와 분할 DB를 지원한다.

## 7. RViz2 사용

브라우저만 사용할 때는 RViz 설치가 필요 없다.
젯슨에 화면·키보드를 직접 연결했거나 ROS가 있는 별도 시각화 환경이라면:

```bash
sudo apt install "ros-${ROS_DISTRO}-rviz2"
ros2 launch f1tenth_monitor monitor_launch.py \
  project_root:=/home/team2/Autonomous-Driving-2026-team2 \
  monitor_python:=/home/team2/venv/track-monitor/bin/python \
  rviz:=true
```

동일한 모니터를 중복 실행하지 않고 기존 런치를 종료한 뒤 옵션을 추가한다.
제공 설정은 지도·스캔·추정 위치·궤적을 표시한다. Fixed Frame은 `map`이다.
`2D Pose Estimate`는 `/track_monitor/initialpose`에 보내도록 설정되어 있다.
SSH만 연결한 환경에서 GUI가 뜨지 않는 것은 별개 문제이므로 브라우저 방식을 기본으로 권장한다.

## 8. 다음 분석을 위한 기록

별도 젯슨 창에서 같은 ROS 도메인·환경을 사용한다.

```bash
source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -o "$HOME/drive_with_map_$(date +%Y%m%d_%H%M%S)" \
  /scan /odom /tf /tf_static /sensors/core \
  /drive /agent/prediction /agent/nominal_command /agent/compensated_candidate \
  /track_monitor/amcl_pose /track_monitor/pose /track_monitor/status
```

지도 파일과 사용한 Git 커밋도 함께 보존한다. 추정 위치는 독립적인 정답 궤적이 아니지만,
같은 지도에서 어느 위치에 어떤 명령이 나갔는지 비교할 수 있다.

## 9. 문제 해결

| 증상 | 확인할 것 |
|---|---|
| 화면에 접속 불가 | 모니터 터미널, SSH 터널, 노트북8766↔젯슨8765 구분 |
| 포트 사용 중 | 기존 프로세스 종료 또는 `port:=8769`와 터널 목적지 포트 함께 변경 |
| `Package f1tenth_monitor not found` | 빌드 성공 후 같은 창에서 `source install/setup.bash` |
| `No module named numpy/PIL/scipy` | `monitor_python`이 전용 venv 경로인지, requirements 설치 여부 |
| `No module named rclpy` | ROS 환경 source, 전용 venv의 `--system-site-packages`, Python3.8/ROS 조합 확인 |
| 위치 초기화 전송 실패 | `track_amcl`이 구성·활성화됐는지, 초기 위치 subscriber 여부 |
| 라이다 수신 대기 | 센서 런치, `/scan`, 같은 ROS 도메인 |
| 좌표 변환 대기 | 아래 TF 명령, VESC odom, 기존 static transform, 중복 TF 노드 |
| 위치가 다른 통로에 표시 | 정지 상태에서 정확한 위치·방향을 다시 지정, 대칭·지도 변화 확인 |
| 차량 위치가 회색으로 멈춤 | 라이다·TF·SSH가 오래됐는지 확인. 마지막 위치를 현재로 간주하지 않기 |
| 일치도는 높지만 위치가 잘못됨 | 대칭 통로에서도 일치도가 높을 수 있음. 실제 구간과 방향 확인 |
| 0번이 아닌 VESC 오류 | 모니터 문제가 아니라 차량 측 오류일 수 있으므로 주행 정지 후 기존 절차로 확인 |

```bash
ros2 node list
ros2 lifecycle get /track_map_server
ros2 lifecycle get /track_amcl
ros2 topic info /track_monitor/initialpose
ros2 topic hz /track_monitor/localization_scan
ros2 run tf2_ros tf2_echo odom base_link
ros2 run tf2_ros tf2_echo base_link laser
ros2 run tf2_ros tf2_echo map base_link
```

모니터가 사용하는 변환은 **map → odom → base_link → laser**다.
기존 bringup의 `base_link → laser`는 x=0.13m이다. 별도 `tf_publisher.py`의 다른 고정값을 중복 실행하지 않는다.
`map → odom` 고정 변환을 임의로 만들어 위치를 맞춘 것처럼 보이게 하지 않는다.
재생 확인 명령도 `ROS_DOMAIN_ID=42`인 창에서 실행해야 같은 노드가 보인다.

## 10. 개발·검증과 한계

- ROS 독립 핵심 코드, HTTP, 재생·토픽 제한, 런치 설정은 로컬 pytest로 검사한다.
- 실제 지도 제작 기록의 60초·599 프레임을 재생해 지도·센서 정렬과 화면 조작을 확인한다.
- Chrome에서 데스크톱·모바일 화면, 확대·레이어·재생·오류 상태를 확인한다.
- 실제 AMCL의 수렴·정확도·젯슨 CPU 부하는 **젯슨에서 확인해야 한다**. 이 노트북에는 ROS가 없다.
- 화면의 점검용 일치도와 공분산은 위치의 절대 정확도를 보증하지 않는다.
- 모니터는 위치 추정 실패 시 차량을 자동으로 멈추지 않는다. 주행 제어와 분리된 표시 프로그램이다.

```bash
python -m pytest -q src/f1tenth_ros/f1tenth_monitor/test
```

브라우저 자동 검사는 개발용 Playwright와 설치된 Chrome/Chromium이 있을 때 실행할 수 있다.
Playwright는 일반 사용자 실행에 필요한 의존성이 아니다.

```bash
python -m pip install playwright==1.48.0
python src/f1tenth_ros/f1tenth_monitor/test/browser_smoke.py --output /tmp/monitor-browser-check
```

실제 지도·SLAM 기록으로 화면과 재생을 검사하고, 별도의 테스트 서버에서 초기 위치 전송·연결 끊김을 검사한다.
이 검사도 실제 ROS/AMCL 위치 추정을 실행하는 것은 아니다.
검증 기록은 [구현 검증 보고서](../reports/track_monitor_implementation_20261204.json),
화면은 [데스크톱](../reports/track_monitor_20261204_artifacts/desktop.png)과
[모바일](../reports/track_monitor_20261204_artifacts/mobile.png)에 있다.

전체 지도 제작 기록으로 미리보기 파일을 다시 만들려면:

```bash
PYTHONPATH=src/f1tenth_ros/f1tenth_monitor python -m f1tenth_monitor.prepare_replay \
  --bag /home/jiwon/projects/qualifying_mapping_model5_leftassist_20261201_214851 \
  --trajectory maps/qualifying_20261201/trajectory.csv \
  --map maps/qualifying_20261201/map.yaml \
  --duration 60 \
  --output reports/data/monitor_demo_20261204.json.gz
```

지도 제작 원본과 궤적 출처·타임스탬프가 맞지 않으면 거부한다.
모델8 등 새로운 주행에 기존 궤적을 억지로 붙이는 기능이 아니다.

## 11. 코드 위치와 참고 자료

| 경로 | 역할 |
|---|---|
| `src/f1tenth_ros/f1tenth_monitor/launch/monitor_launch.py` | 지도 서버·AMCL·모니터·선택적 RViz/재생 실행 |
| `config/localization.yaml` | AMCL·모니터 기본 설정 |
| `config/monitor.rviz` | RViz2 표시 설정 |
| `f1tenth_monitor/ros_node.py` | ROS 입력, TF 시각 정렬, 표시·초기 위치 전송 |
| `f1tenth_monitor/core.py` | 좌표 변환·지도·유효성·궤적 관리 |
| `f1tenth_monitor/server.py`, `web/` | 로컬 HTTP 서버와 브라우저 화면 |
| `f1tenth_monitor/bag.py`, `bag_player.py` | 제한된 토픽만 재생하는 ROS 플레이어 |
| `f1tenth_monitor/preview.py`, `prepare_replay.py` | ROS 없는 과거 SLAM 기록 미리보기 |
| `tools/track_monitor.sh` | 노트북 미리보기 실행 도우미 |

공식 구현·설정을 기준으로 ROS2 Foxy와 이후 버전의 모션 모델 이름 차이를 처리한다.

- [AMCL 개념](https://index.ros.org/p/nav2_amcl/)
- [Nav2 Foxy 기본 설정](https://github.com/ros-navigation/navigation2/blob/foxy-devel/nav2_bringup/bringup/params/nav2_params.yaml)
- [Nav2 Foxy 위치 추정 런치](https://github.com/ros-navigation/navigation2/blob/foxy-devel/nav2_bringup/bringup/launch/localization_launch.py)
- [Nav2 Foxy AMCL 구현](https://github.com/ros-navigation/navigation2/blob/foxy-devel/nav2_amcl/src/amcl_node.cpp)
- [Nav2 Foxy RViz 설정](https://github.com/ros-navigation/navigation2/blob/foxy-devel/nav2_bringup/bringup/rviz/nav2_default_view.rviz)
