# Autonomous Driving Student
- Code for Autonomous Driving(M3621.000500) class
- 별표(*) 표시된 폴더에 학생들이 채워야 할 코드가 있음.

## Team2 결과와 브랜치 (2026-12 종료)

수업 기본 코드 위에 Team2가 2026년 11–12월에 만든 LiDAR 주행 모델과 실차 도구를 담은 저장소다. main에는 수업 기본 코드와 초기 작업이 있고, 이후 작업은 아래 브랜치에 나뉘어 있다.

**공식 결과**: 예선 1위(K9 모델, 설정 847), 본선 4위(R19s 모델, 설정 647·838). 설정 XYZ는 속도 상한 X m/s, 가속 Y, 감속 Z다(예: 847 = 상한 8, 가속 4, 감속 7).

| 브랜치 | 내용 |
|---|---|
| [`research/final-k9map-20261215`](https://github.com/ihjkongs/Autonomous-Driving-2026-team2/tree/research/final-k9map-20261215/final_k9map) | 본선 지도 학습·배포(최종). 본선에서는 R19s를 647(상한 6, 가속 4, 감속 7, `final_k9map/deploy/RACE.md`)과 838 설정으로 썼다. 실차 분석은 `final_k9map/review/field_20261216/` |
| [`research/final-recovery-lab-20261214`](https://github.com/ihjkongs/Autonomous-Driving-2026-team2/tree/research/final-recovery-lab-20261214/final_training) | 연구실 학습 기록(`final_training/`) |
| [`trial/k9-20261213`](https://github.com/ihjkongs/Autonomous-Driving-2026-team2/tree/trial/k9-20261213/k9_trial) | 예선 K9 모델 실차 실행 도구(`k9_trial/`) |
| `trial/k9-smooth-20261213` | K9 smooth 변형 실험(채택 안 함) |
| `trial/car-lidar-20261214` | 외부 car_lidar 정책 분리 시험 |
| `trial/external-racing-20261211` | 외부 v10b(지도 위치추정 + 잔차 PPO) 분리 시험 |
| `trial/model5-map-survey-20261214` | model5로 본선 트랙 지도 수집(`survey/`) |
| `diagnostics/model24-ros-latency-20261211` | 12/11 LiDAR 제어 지연 진단 |
| `archive/main-laptop-wip-20261221` | main 작업 폴더에만 있던 model5–26 시기 코드·문서·그림 보관 |
| [`archive/hj-final-20261231`](https://github.com/ihjkongs/Autonomous-Driving-2026-team2/tree/archive/hj-final-20261231/hj_final) | IHJ 최종 정리: 실차에서 배운 것(`LESSONS.md`), 예선 K9 방법, 결선 F 모델 파이프라인(본선 미사용), 대표 실차 bag 64 MB |

주행 녹화(rosbag), 학습 가중치, 대용량 결과 파일은 용량 때문에 저장소에 넣지 않았다.

## 실시간 지도 모니터

지도 위 차량 추정 위치·라이다·궤적을 브라우저 또는 RViz2로 확인할 수 있다.
[설치 및 전체 사용 안내](docs/TRACK_MONITOR_GUIDE.md) · [모니터 패키지](src/f1tenth_ros/f1tenth_monitor/README.md)

```bash
 ros2_ws
    ├── build
    ├── install
    ├── log
    ├── src
        ├── f1tenth
        │    ├── * algorithm
        │    ├── configs
        │    ├── installation
        │    ├── leaderboard.py
        │    ├── main_il.py
        │    ├── main_rl.py
        │    ├── README.md
        │    ├── requirements.txt
        │    ├── * utils
        │    └── visualize.py
        └── f1tenth_ros
             ├── ackermann_mux
             ├── * f1tenth_stack
             ├── LICENSE
             ├── README.md
             ├── scripts
             ├── teleop_tools
             └── vesc

```

## Installation
0. colcon build 이전 ```pip install setuptools==58.2.0 empy==3.3.4 lark```
1. ```cd ros2_ws```
2. 위와 같은 구조로 폴더 형성 **( 다운받은 Repository를 src 로 변경!!! )**
    - Ros2 구조이기 때문
3. ```colcon build --symlink-install```
    - 코드가 채워져 있지 않아도 빌드에는 문제 없음.
4. ```cd src/f1tenth/installation && pip install -e .```
