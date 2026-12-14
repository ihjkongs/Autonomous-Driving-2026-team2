# car_lidar_1214 별도 실차 시험 — Team2

2026-12-14. 브랜치 `trial/car-lidar-20261214`, 프로젝트 `~/Autonomous-Driving-car-lidar-trial`.
기존 main, 원본 K9, 외부 v10b 및 연구실 본선 학습과 다른 worktree다.
이 문서의 명령은 새 프로젝트 안에서 실행한다. 기존 프로젝트에 ZIP을 덮어쓰지 않는다.

## 무엇을 시험하는가

`car_lidar_1214.zip`은 지도·위치추정 없이 동작하는 LiDAR 정책의 실차 배포 코드다.
기본 단독 정책 `it0650`부터 시험한다. 입력177차원은 현재1080빔을10개씩 최소 풀링한108개,
4스텝 전 스캔의54개 최소 풀링, 바퀴 속도1개, 직전 행동2개, 과거 행동8개와 과거 속도4개다.
조향은±0.48rad, 전진 목표는1~8.5m/s 범위에서 생성되며 사용자가 지정한 상한으로 제한한다.
상한3부터 준비했다. L 출발, S 정지는 별도의 키보드 감시기가 담당한다.

| 선택 | 파일과 용도 |
|---|---|
| `it0650` | 단독 기본, `res_mpc_w/ckpt/it0650/policy.npz` |
| `it0850` | 단독 대안, `res_rl_w_ns/ckpt/it0850/policy.npz` |
| gate `off` | 첫 단독 시험 기본 |
| gate `c0` | 움직이는 앞차가 감지될 때 `res2_0850/it2100` 정책 사용 |
| gate `b` / `r` | 상대차 게이트용 자기대국 후보. C0 검증 뒤 별도 시험 |

원본에서 자격 탈락으로 명시한 A는 원자료 보존만 하고 선택기에 노출하지 않았다.
원본 README의 기존 car_v10_1212 설치 의존성 중, LiDAR 경로에서도 import하는 `loc_filter.py`는
이전에 받은 외부 프로젝트 커밋 `d2cc27a`에서 별도로 보충했다. **지도·위치추정 객체는 만들지 않는다.**
원본21파일과 지원 모듈1파일은 바이트를 바꾸지 않았고 `provenance.json`에 해시를 기록했다.
원본 ROS `race_node.py`를 직접 실행하지 않고 별도 `car_lidar_field` 어댑터를 사용한다.

## 우리 차량에 적용한 설정

| 항목 | 값 |
|---|---:|
| ROS speed_to_erpm_gain | 3350.0 |
| speed_to_erpm_offset | 0.0 |
| steering_angle_to_servo_gain | 1.0 |
| steering_angle_to_servo_offset | 0.512 |
| 실제 속도 환산 erpm_per_mps | **3350.0** |
| VESC | `/dev/sensors/vesc` |
| LiDAR | `192.168.0.10:10940`, ±2.355rad |

원본은 실제 속도 환산에2950을 사용한다. 우리 차량에서 확인한3350을 두 곳에 같이 사용하므로
`관측 속도=실측ERPM/3350`, `ROS 속도명령=모델 목표속도`다. 상한3이면 최대10050ERPM을 명령한다.
이 변경은 모델 가중치 수정이 아니라 차량 어댑터의 명시적인 캘리브레이션이다.

이 시험에는 **K9의 명령 가속4/감속7 제한을 추가하지 않았다.** 원본 CarDriver의 조향·속도와
기록된 선택 행동을 유지한다. 운영자 정지와 통신 오류에서는0을 명령한다.
1m/s 최저속도는 정상 정책의 출력 범위이며 S 정지에는 적용하지 않는다.
우리 차의 조향 gain1.0은 현재 설정이며, 회전반경 실측 캘리브레이션 완료를 의미하지 않는다.

## 노트북에서 완료한 검사와 남은 확인

- 원본 파일 해시, 정책177차원 입력, 모든 허용 정책 조합의 유한 출력·상한 확인.
- 키보드 정지·연결 끊김·오래된 scan/core·VESC fault·잘못된 출력의 정지 검사.
- ROS Foxy의 읽기 전용 `Node.clients`와 호환되는 감시 노드 초기화·상태 출력 검사.
- 실제 기록2396스캔의 열린 루프 NumPy 재생. `reports/laptop_it0650_limit3.json` 참조.
  노트북 unpaced 계산시간이며 Jetson 지연이나 새 주행의 성공을 증명하지 않는다.
- **실제 ROS Foxy 빌드, Jetson40Hz 계산시간, 통신·실차 주행은 현장에서 확인해야 한다.**

모든 도구는 독립된 환경으로 /opt/ros/foxy와 이 worktree의 install만 사용한다.
PyTorch 가상환경이나 새 Python venv가 필요하지 않다. 기존 전력모드·GPU클록은 변경하지 않는다.
ROS_DOMAIN_ID는 모든 명령에서2로 통일한다. 다른 도메인의 기존 차량 드라이버도 프로세스로 확인한다.

## 1. Jetson에서 GitHub 코드 받기

기존 차량 launch와 키보드, 단독 urg_node를 해당 터미널에서 종료한 뒤 실행한다.

```bash
cd ~/Autonomous-Driving-2026-team2 &&
git fetch origin trial/car-lidar-20261214 &&
git worktree add -b trial/car-lidar-20261214 \
  ~/Autonomous-Driving-car-lidar-trial \
  origin/trial/car-lidar-20261214 &&
cd ~/Autonomous-Driving-car-lidar-trial &&
bash car_lidar_trial/run.sh build &&
bash car_lidar_trial/run.sh check 3
```

이미 이 새 worktree가 있다면 위 명령을 반복하지 말고 새 폴더에서 `git status --short --branch`를
확인한 후 `git pull --ff-only origin trial/car-lidar-20261214`로 갱신하고 build/check한다.
처음 빌드는 차량 패키지를 함께 빌드하므로 몇 분 걸릴 수 있다.
의존성 오류가 나면 출력부터 확인한다. 시스템 numpy/scipy/yaml/rclpy를 사용한다.

`check`는 모터 명령을 보내지 않는다. 기록2396개를40Hz로 재생하므로 약1분 걸린다.
현재 Jetson·부팅·모델·게이트·상한·코드에 묶인 통과 기록을 남긴다.
통과 조건은 처리시간 p95≤25ms 및 최대≤100ms, 유한 출력·명령 범위·비활성0이다.
실패하면 기준을 우회하지 않고 출력 결과로 원인을 확인한다.
코드를 고치거나 재부팅하거나 상한·정책을 바꾸면 check를 다시 한다. 기록 유효기간은6시간이다.

## 2. 연결 상태 확인

```bash
ls -l /dev/sensors/vesc /dev/ttyACM*
ping -c 3 -W 1 192.168.0.10
```

VESC 경로가 없으면 USB·전원·드라이버를 확인한 뒤 진행한다.
이전 bringup의 VESC USB 재연결 문제는 정책 교체로 해결되는 문제가 아니다.

## 3. 처음은 상한3, it0650, 상대차 게이트 끔

### 터미널 A — 차량과 정책

```bash
cd ~/Autonomous-Driving-car-lidar-trial &&
bash car_lidar_trial/run.sh drive 3
```

시작 로그에 `LiDAR-only it0650; gate=off`가 나와야 한다.
지도상의 START 위치를 맞출 필요는 없다. 정상 도로에서 원하는 주행 방향을 향하게 둔다.
실행 직후에는0을 출력하고, 입력·차량 파라미터·정지 상태를 확인한 뒤 L을 기다린다.

### 터미널 B — rosbag과 실제 설정 저장

```bash
cd ~/Autonomous-Driving-car-lidar-trial &&
bash car_lidar_trial/run.sh record 3
```

`Recording:` 경로와 rosbag의 토픽 구독 시작 출력을 확인한다.
scan, VESC core, 정책 예측, 실제 drive/ackermann/motor/servo 명령, 게이트·정지 이유를 기록한다.
옆 `_settings` 폴더에 실시간 상태·캘리브레이션·모델 해시·코드 커밋·계산시간과
조회 가능한 전력모드/클록 상태를 저장한다. 조회 실패는 파일에 남기며 설정을 바꾸지 않는다.

### 터미널 C — 키보드

```bash
cd ~/Autonomous-Driving-car-lidar-trial &&
bash car_lidar_trial/run.sh keyboard
```

이 터미널에 포커스를 두고 **L 출발 / S 정지**한다. 계속 누를 필요는 없다.
키보드 heartbeat가0.5초 넘게 끊기면 정지하고, 연결이 복구돼도 새 L 없이는 재출발하지 않는다.
출발이 거절되면 A의 이유를 확인한다. 처음 약2초는40Hz 입력·계산시간을 모으는 대기 구간이다.
S와 heartbeat 감시는 정책과 별도 프로세스에서50Hz로 동작한다.

현재 상태 조회:

```bash
cd ~/Autonomous-Driving-car-lidar-trial &&
bash car_lidar_trial/run.sh status
```

`ready`는 새 출발을 허용할 조건이다. 주행 중에는 움직이기 때문에 false일 수 있으며
실제 주행 상태는 `armed`, `live`, `reason`으로 확인한다.

## 4. 정지·기록 마무리·다음 상한

S로 정지 → 차량이 멈춘 것 확인 → A launch Ctrl+C → B recorder Ctrl+C → C keyboard 종료.
정지 시0명령은 물리적 즉시 정지를 보장하는 제동거리 측정값은 아니다.

```bash
cd ~/Autonomous-Driving-car-lidar-trial &&
bash car_lidar_trial/run.sh list
```

파일명 예:
`~/drive_car_lidar_it0650_gateoff_limit3_YYYYMMDD_HHMMSS`
및 같은 이름의 `_settings` 폴더. 두 폴더를 함께 보존한다.

상한을6으로 바꾸는 다음 시험은 모든 주행 터미널을 종료하고 `check 6` → `drive 6` →
`record 6` → `keyboard` 순으로 한다.8도 같은 방식이다. 실행 중 상한을 바꾸지 않는다.
단독 대안은 각 명령의 세 번째 인자로 `it0850`을 지정한다.

## 5. 상대차 게이트 시험은 별도 단계

단독 주행 확인 뒤 필요할 때 `check 3 it0650 c0`, `drive 3 it0650 c0`,
`record 3 it0650 c0`를 같은 조합으로 사용한다. 키보드 명령은 같다.
정책 B/R은 네 번째 인자를 각각 `b`/`r`로 바꾼다.

원본 문서상 **처음부터 서 있는 차는 게이트가 감지하지 못하는 경우가 많다**.
정지 장애물 회피·무충돌 추월을 보장하는 기능으로 사용하지 않는다.
원본의 시뮬 성적을 우리 차량의 실측 성능으로 표시하지 않는다.
이 묶음의 원본 설명은 `upstream/README_car_lidar.md`에 보존했다.

## 6. 원본 K9로 복귀

이 시험의 launch·키보드를 종료한 뒤 기존 `~/Autonomous-Driving-k9-trial`에서
기존 `k9_trial/run.sh`를 사용한다. 원본 K9 코드·모델·설정은 바꾸지 않았다.
두 launch를 동시에 실행하지 않는다.

노트북으로 기록을 옮길 때는 실제 파일명을 `list`로 확인하고 bag과 `_settings`를 함께 전송한다.
학습 데이터가 아닌 실차 진단 기록이며 Git에 대용량 rosbag을 추가하지 않는다.
