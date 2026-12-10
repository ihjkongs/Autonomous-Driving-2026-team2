# 공통 베이스 프로젝트에 Team2 차량 설정 적용하기

작성일: 2026-12-08  
기준: 이 저장소의 `main`, 커밋 `c21aad9`와 현재 저장된 차량 설정

이 문서는 같은 ROS 2 차량 프로젝트를 받은 사람이 **Team2가 사용하는 차량 캘리브레이션 값을 자신의 프로젝트에 적용하고, 실행 중인 노드에도 적용됐는지 확인하는 방법**을 설명한다. 새 값을 찾는 캘리브레이션 실험 방법과는 구분한다.

우리 차량에서 속도와 직진 중심을 맞춘 값은 아래와 같다. 다른 차량에 같은 숫자를 넣으면 소프트웨어 설정은 같아지지만, 모터·기어비·타이어·조향 링크가 다르면 실제 속도와 회전반경까지 같아지는 것은 아니다.

## 1. 가장 먼저 수정할 파일과 네 가지 값

프로젝트 루트에서 다음 파일을 연다.

```text
src/f1tenth_ros/f1tenth_stack/config/vesc.yaml
```

파일 상단의 `/**:` → `ros__parameters:` 아래 네 항목을 맞춘다. 줄 번호는 기준 커밋의 위치이며, 이후 줄이 바뀌면 **파라미터 이름으로 검색**한다.

| 항목 | 파라미터 | Team2 기준값 | 파일 내 위치 | 의미 |
|---|---|---:|---|---|
| 속도 변환 비율 | `speed_to_erpm_gain` | `3350.0` | 5행 | 목표속도 1m/s당 모터 ERPM 변환 비율 |
| 속도 변환 오프셋 | `speed_to_erpm_offset` | `0.0` | 6행 | 변환된 ERPM에 더하는 상수 |
| 조향 변환 비율 | `steering_angle_to_servo_gain` | `1.0` | 9행 | 조향각 명령을 서보 입력으로 바꾸는 비율 |
| 직진 중심 | `steering_angle_to_servo_offset` | `0.512` | 10행 | 조향각 0rad일 때 서보에 보내는 값 |

현재 변환식은 다음과 같다.

```text
모터 목표 ERPM = 3350.0 × 목표속도(m/s) + 0.0
서보 입력 = 1.0 × 목표 조향각(rad) + 0.512
```

예를 들어 목표속도 3m/s는 10,050ERPM, 6m/s는 20,100ERPM이다. 직진 명령 0rad는 서보 입력 0.512가 된다. 이는 명령 변환 예시이며, 그 순간의 실제 차량 속도를 측정한 값은 아니다.

속도와 직진 중심은 실차에서 맞췄다. **회전반경을 측정해서 조향 비율을 맞추는 작업은 완료하지 않았으므로, 조향 gain `1.0`은 현재 사용 중인 설정값으로 이해한다.**

## 2. 프로젝트를 받는 방법

ROS 2와 차량 드라이버의 기본 설치가 완료된 환경을 전제로 한다. 아래 실행 명령은 이 저장소의 `main`에 있는 launch 파일을 기준으로 한다.

### 이 저장소를 아직 받지 않은 경우

젯슨 또는 차량 컴퓨터의 터미널에서 실행한다.

```bash
cd ~
git clone https://github.com/ihjkongs/Autonomous-Driving-2026-team2.git
cd ~/Autonomous-Driving-2026-team2
git log -1 --oneline
```

### 이미 이 저장소를 받은 경우

자신의 작업 폴더에서 현재 브랜치와 변경 사항을 확인한 뒤, `main` 브랜치를 업데이트한다.

```bash
cd ~/Autonomous-Driving-2026-team2
git status --short --branch
git pull --ff-only origin main
git log -1 --oneline
```

`git pull` 명령은 현재 브랜치가 `main`일 때 사용한다. 다른 브랜치에서 작업 중이거나 로컬 변경 때문에 업데이트가 중단되면 해당 작업을 보존한 상태에서 정리한다.

다른 팀의 공통 베이스 저장소를 사용하는 경우에는 이 저장소를 자신의 저장소에 병합할 필요 없이, 다음 절의 같은 경로에 있는 파라미터를 적용하면 된다. 다만 기존 launch의 구성과 지원 인자는 별도로 확인해야 한다.

## 3. 자신의 프로젝트에 설정 복사하기

이후 명령에서 사용할 프로젝트 위치를 지정한다. 폴더 이름이 다르면 첫 줄만 자신의 경로로 바꾼다. 계정 이름이 `team2`일 필요는 없다.

```bash
export VEHICLE_WS="$HOME/Autonomous-Driving-2026-team2"
cd "$VEHICLE_WS"

cp src/f1tenth_ros/f1tenth_stack/config/vesc.yaml \
  "$HOME/vesc_before_team2_$(date +%Y%m%d_%H%M%S).yaml"

nano src/f1tenth_ros/f1tenth_stack/config/vesc.yaml
```

`nano`에서는 수정 후 `Ctrl+O` → `Enter`로 저장하고 `Ctrl+X`로 종료한다. VS Code를 사용해 같은 파일을 수정해도 된다.

GitHub에서 이 저장소의 최신 파일을 받았다면 이미 아래 값이 들어 있을 수 있다. 그 경우 값이 맞는지만 확인하면 된다.

### 3-1. 공통 변환값과 ROS 드라이버 범위

`/**:` → `ros__parameters:`의 기존 항목을 아래 값으로 맞춘다. 기존 프로젝트에 추가한 다른 항목은 보존한다.

```yaml
/**:
  ros__parameters:
    speed_to_erpm_gain: 3350.0
    speed_to_erpm_offset: 0.0
    steering_angle_to_servo_gain: 1.0
    steering_angle_to_servo_offset: 0.512

    port: /dev/sensors/vesc
    duty_cycle_min: 0.0
    duty_cycle_max: 0.0
    current_min: 0.0
    current_max: 100.0
    brake_min: -20000.0
    brake_max: 20000.0
    speed_min: -30000.0
    speed_max: 30000.0
    position_min: 0.0
    position_max: 0.0
    servo_min: 0.0
    servo_max: 1.0
```

핵심 캘리브레이션은 맨 위 네 항목이다. 나머지는 같은 파일에 저장된 ROS 드라이버의 연결 경로와 명령 제한 범위다. 특히 `current_max: 100.0`은 ROS 드라이버의 전류 명령 제한이며, **VESC Tool의 모터 최대 전류가 100A로 설정된다는 뜻은 아니다.**

실수형 숫자는 `3350.0`, `0.0`, `1.0`처럼 소수점을 포함해 적는다. 이 프로젝트의 C++ 노드는 이 값을 `double`로 읽으므로, `0` 같은 정수나 `"3350.0"` 같은 문자열을 넣으면 시작할 때 파라미터 타입 오류가 발생할 수 있다.

### 3-2. 위치 추정 관련 설정

같은 `vesc.yaml`의 `vesc_to_odom_node:` 블록은 아래와 같다. 기준 파일의 30행에서 시작한다.

```yaml
vesc_to_odom_node:
  ros__parameters:
    odom_frame: odom
    base_frame: base_link
    publish_tf: true
    use_servo_cmd_to_calc_angular_velocity: false
    wheelbase: 0.35
```

`wheelbase`는 앞·뒤 차축 사이의 거리이며 단위는 m다. 현재 저장값은 0.35m다. 기존 파일에는 약 25cm라는 주석도 남아 있지만, 실제 숫자 설정은 35cm이므로 주석을 실측 근거로 사용하지 않는다.

현재는 `use_servo_cmd_to_calc_angular_velocity: false`여서 이 노드가 조향 명령과 축간거리로 회전 속도를 계산하지 않는다. **`wheelbase`만 바꾼다고 실제 서보의 조향량이 바뀌지는 않는다.**

### 3-3. 파일에 남아 있는 평활화 설정

같은 파일의 `throttle_interpolator:` 블록은 다음 값이다. 기준 파일의 44행에서 시작한다.

```yaml
throttle_interpolator:
  ros__parameters:
    rpm_input_topic: commands/motor/unsmoothed_speed
    rpm_output_topic: commands/motor/speed
    servo_input_topic: commands/servo/unsmoothed_position
    servo_output_topic: commands/servo/position
    max_acceleration: 2.5
    throttle_smoother_rate: 75.0
    max_servo_speed: 3.2
    servo_smoother_rate: 75.0
```

현재 `bringup_launch.py`에는 해당 노드의 정의만 있고, 실행 목록에 추가하는 코드가 없다. 따라서 **현재 launch로 실행하면 이 블록의 `max_acceleration: 2.5`는 차량 명령에 적용되지 않는다.** 다른 베이스에서 이 노드를 별도로 실행한다면 동작이 달라지므로 실행 노드 목록도 확인한다.

## 4. 기기마다 확인해야 하는 연결 설정

| 항목 | 수정 파일과 위치 | Team2의 현재 설정 | 다른 차량에서 확인할 내용 |
|---|---|---|---|
| VESC 연결 장치 | `config/vesc.yaml`의 `port`, 기준 12행 | `/dev/sensors/vesc` | 해당 장치 경로가 실제로 존재하고 연결되는지 |
| 라이다 IP | `config/sensors.yaml`의 `ip_address`, 기준 5행 | `192.168.0.10` | 자신의 라이다 IP와 일치하는지 |
| 라이다 각도 범위 | `config/sensors.yaml`의 `angle_min` / `angle_max` | `-2.355` / `2.355`rad | 같은 센서 범위로 설정돼 있는지 |
| 차체→라이다 좌표변환 | `launch/bringup_launch.py`의 `static_tf_node`, 기준 202행 | 위치 `(0.13, 0.0, 0.153)`m, 회전 `(0, 0, 0)` | 자신의 실제 장착 위치와 일치하는지 |

위 표의 `config/`와 `launch/`는 모두 `src/f1tenth_ros/f1tenth_stack/` 아래 경로다. 포트와 IP는 각자의 기기에 맞춰야 하며, 캘리브레이션 네 숫자와는 별개다.

VESC 장치 경로는 다음 명령으로 확인할 수 있다.

```bash
ls -l /dev/sensors/vesc /dev/ttyACM* /dev/ttyUSB*
```

없는 장치에 대한 오류가 일부 나올 수 있다. `port`에 설정한 장치가 실제 존재하는지 확인한다. Team2는 `/dev/sensors/vesc`가 `/dev/ttyACM0`를 가리키는 환경에서 사용했다.

## 5. 빌드하고 적용하기

설정을 읽는 차량 launch가 실행 중이면 먼저 해당 터미널에서 `Ctrl+C`로 종료한다. 파일을 저장하는 것만으로 이미 실행 중인 노드의 파라미터가 바뀌지는 않는다.

ROS 2 환경이 준비된 터미널에서 실행한다.

```bash
export VEHICLE_WS="$HOME/Autonomous-Driving-2026-team2"
cd "$VEHICLE_WS"

colcon build --symlink-install --packages-up-to f1tenth_stack
source install/setup.bash
```

`--packages-up-to`는 저장소 안의 `f1tenth_stack` 의존 패키지도 빌드 대상으로 포함한다. 새로 받은 프로젝트라면 ROS 의존 패키지가 먼저 설치돼 있어야 한다. 이미 같은 코드가 빌드돼 있고 아래처럼 원본 YAML 경로를 직접 지정한다면, YAML 숫자 변경만을 위해 다시 빌드할 필요는 없다.

설정 확인용으로 학습 모델을 켜지 않고 차량 드라이버를 실행한다.

```bash
ros2 launch f1tenth_stack bringup_launch.py \
  enable_agent:=false \
  vesc_config:="$VEHICLE_WS/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml" \
  sensors_config:="$VEHICLE_WS/src/f1tenth_ros/f1tenth_stack/config/sensors.yaml"
```

이 명령은 차량 드라이버와 센서 등을 실행한다. 수동 주행 키보드 프로그램은 별도로 실행해야 한다. 여기서는 파라미터가 제대로 전달됐는지 확인하는 데 사용한다.

## 6. 실행 중인 노드에 적용됐는지 확인하기

위 launch를 유지하고 **새 터미널**에서 실행한다. 새로운 터미널이므로 프로젝트 경로와 ROS 작업공간을 다시 지정한다.

```bash
export VEHICLE_WS="$HOME/Autonomous-Driving-2026-team2"
source "$VEHICLE_WS/install/setup.bash"

ros2 param get /ackermann_to_vesc_node speed_to_erpm_gain
ros2 param get /ackermann_to_vesc_node speed_to_erpm_offset
ros2 param get /ackermann_to_vesc_node steering_angle_to_servo_gain
ros2 param get /ackermann_to_vesc_node steering_angle_to_servo_offset

ros2 param get /vesc_to_odom_node speed_to_erpm_gain
ros2 param get /vesc_to_odom_node speed_to_erpm_offset
```

처음 네 명령의 기대값은 순서대로 **3350.0 / 0.0 / 1.0 / 0.512**다. 이어지는 위치 추정 노드의 두 값은 **3350.0 / 0.0**이다.

`Node not found`가 나오면 노드의 실행 상태를 확인한다. 파일과 다른 값이 나오면 예전 launch가 남아 있는지, 다른 작업공간이나 `install/` 안의 설정을 읽고 있는지 확인한다. 위의 `vesc_config:=` 지정은 읽을 원본 파일을 명확하게 선택하기 위한 것이다.

## 7. 모델24의 코너 탈출 버전도 사용하는 경우

여기까지의 설정 복제에는 학습 모델 수정이 필요하지 않다. 추가로 `tools/model24_exit_test.sh`를 사용하는 사람은 같은 파일의 **69행 부근**도 확인한다.

```python
for k, expected in [
    ('speed_to_erpm_gain', 3350.),
    ('speed_to_erpm_offset', 0.),
    ('steering_angle_to_servo_gain', 1.),
    ('steering_angle_to_servo_offset', .512),
]:
```

이 부분은 실험 조건이 같은지 확인하는 처리이며, 차량 파라미터를 설정하는 처리는 아니다. 이번 네 값을 적용하면 일치한다. 다른 값을 넣으면 `Calibration differs from this experiment`라고 표시되며 실행이 중단된다.

새 실측 결과에 맞춰 다시 캘리브레이션하는 경우에는 모델의 응답 조건도 포함해 새 실험으로 확인하고 검사 기준을 갱신한다. `deployment_exit_release.json`의 `expected_vehicle_calibration`은 배포 당시 조건을 기록한 것이다.

모델24 코너 탈출 버전의 일반 명령 가속3m/s², 정렬된 직선 통로에서 최대6m/s², 명령 감속6m/s²는 내보낸 정책 파일 내부의 설정이다. `vesc.yaml`의 네 항목과 별개이므로 같은 캘리브레이션을 적용해도 사용하는 모델과 제어 설정이 다르면 주행 동작은 달라진다.

## 8. Git의 설정만으로 복제되지 않는 항목

VESC Tool에서 설정하는 모터 전류 상한, 회생 쪽 전류 상한, Speed PID, FOC, 센서리스 기동 설정 등은 VESC 본체에 저장된다. Git에서 `vesc.yaml`을 받아도 이 내부 설정은 복사되지 않는다.

이 문서는 최종 확인된 VESC 내부 설정 백업을 바탕으로 한 수치 목록은 아니다. VESC 본체 조건까지 맞추려면 별도로 해당 실기에서 읽어 낸 Motor 설정·App 설정 백업을 공유해야 한다. 과거 스크린샷이나 시험 중간 수치를 최종값으로 사용하지 않는다.

다른 차량의 실제 속도·직진·선회가 Team2와 일치하는지는 해당 차량의 측정으로 확인한다. 이 안내서로 우선 확인할 수 있는 것은 **설정 파일과 실행 중인 ROS 파라미터를 동일하게 맞추는 것**이다.

## 근거 파일

- [차량 파라미터](../src/f1tenth_ros/f1tenth_stack/config/vesc.yaml)
- [조향각·속도를 모터·서보 명령으로 변환하는 코드](../src/f1tenth_ros/vesc/vesc_ackermann/src/ackermann_to_vesc.cpp#L65)
- [모터 속도를 위치 추정값으로 변환하는 코드](../src/f1tenth_ros/vesc/vesc_ackermann/src/vesc_to_odom.cpp#L91)
- [읽을 설정과 실행 노드를 결정하는 launch](../src/f1tenth_ros/f1tenth_stack/launch/bringup_launch.py)
- [라이다 각도 범위와 접속 대상을 지정하는 설정](../src/f1tenth_ros/f1tenth_stack/config/sensors.yaml)
- [모델24 코너 탈출 버전의 실행·조건 확인 스크립트](../tools/model24_exit_test.sh)
