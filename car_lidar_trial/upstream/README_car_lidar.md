# 실차 배포 묶음: LiDAR 전용 정책 + 상대 차 게이트 + 12/14 자기대국 정책 (2026-12-14)

**이 묶음 하나로 설치가 끝난다.** car_v10_1212가 설치된 차 위에 덮어쓰면 된다(`loc_filter` 등은 그 묶음에 있다).
car_lidar_1213(게이트 P1 포함)과 비교하면 바뀐 것은 둘이다:
1. **`racing/car_driver.py` 한 줄 버그 수정.**
   - 문제: P1에서 게이트를 넣으면서 `else:`가 `if gate_policy:`에 붙었다. 그래서 **게이트를 끈 LiDAR 경로**(예선 기본 설정)가
     지도·레이싱 라인·벽을 불러오려 했다. 지도 경로가 없으면 바로 오류가 났다.
     - 아래 2번의 `python3 -m racing.lidar_bench`(게이트 없이): `._raceline.csv not found`로 멈춤.
     - `race_node`로 달릴 때는 기본 지도 경로를 넘겨서 쓸데없이 지도를 읽었을 뿐, 주행은 같았다.
   - 수정: `if obs_mode != 'lidar':`로 바꿔 12/13(게이트 이전)과 같은 분기로 돌렸다.
   - 확인: 실차 스캔 2,396개에서 행동 차이 0.
     - 게이트 끔(it0650, it0850): 12/13 파일과 같다.
     - 게이트 켬(r850_2100, B): 고치기 전 파일과 같다.
     - 지도 모드: 같은 지도와 라인을 불러온다.
   - 고치기 전 파일: `rollback/car_driver_p1_1213.py`.
2. 정책 파일 3개 추가(맨 아래 "12/14 추가").

| 정책 | 경로 (`src/f1tenth/` 기준) | 쓰임 |
|---|---|---|
| it0650 | `runs/bc_QUAL1201_lidar/res_mpc_w/ckpt/it0650/policy.npz` | 혼자 주행 기본(예선), `race_lidar.yaml`의 `policy` 기본값 |
| it0850 | `runs/bc_QUAL1201_lidar/res_rl_w_ns/ckpt/it0850/policy.npz` | 혼자 주행 대안 |
| r850_2100 | `runs/h2h/res2_0850/ckpt/it2100/policy.npz` | 게이트 정책 = **C0** (두 차 경주 권장) |
| 12/14 B | `runs/h2h/selfplay/stage1b/ab/ckpt/it2600/B/policy.npz` | 게이트 정책 후보, 자격 통과 |
| 12/14 R | `runs/h2h/selfplay/stage1b/r/ckpt/it2700/A/policy.npz` | 게이트 정책 후보(대조군), 자격 통과 |
| 12/14 A | `runs/h2h/selfplay/stage1b/ab/ckpt/it2000/A/policy.npz` | 게이트 정책 후보, **자격 탈락**(시뮬 자기 사고가 C0보다 많음). 비교용 |

`race_lidar.yaml`은 바꾸지 않았다. 기본값은 it0650, 게이트 꺼짐이다.

설치는 아래 "1. 설치"를 따르되, 파일 이름만 바꾼다:
```bash
cd ~/ros2_ws
tar czf ~/backup_before_lidar_1214.tgz src/f1tenth_ros/f1tenth_stack src/f1tenth/racing
unzip -o ~/car_lidar_1214.zip -d .
colcon build --packages-select f1tenth_stack
source install/setup.bash
```

---


# (이하 12/13 묶음 설명, 그대로)
지금까지 차에서 돌던 경로는 지도와 위치추정이 필요한 정책만 돌릴 수 있었다(`make_obs`).
LiDAR 전용 정책(it0650, it0850, r850_2100)은 차에서 실행할 경로가 없었다. 이 묶음이 그 경로를 더한다.
**car_v10_1212 묶음이 설치된 차 위에 덮어쓴다.**

## 무엇이 바뀌었나
- `car_driver.py`:
  - `obs_mode='lidar'`를 추가했다. 지도·위치추정·레이싱 라인을 쓰지 않는다.
  - 스캔마다 스캔 + 바퀴 속도 + 직전 행동들로 `LidarObs`를 만들어 정책에 넣는다. 순서는 시뮬(`racing/env.py`)과 같다.
  - 기존 `pose` 경로는 그대로다. bag 800스캔에서 출력 차이 0.
- `race_node.py`:
  - `obs_mode` 파라미터를 추가했다(기본 `pose`).
  - `lidar`일 때는 위치추정 프로세스를 끄고 `race/pose`를 내지 않는다.
- `config/race_lidar.yaml`: 새 파일. `race.yaml`과 `race_jetson.yaml`은 그대로다.
- `numpy_policy.py`: 두 번째 잔차(`res2_*`)를 계산한다. r850_2100에 필요하다.
- `obs.py`: `LidarObs`를 추가했다.
- 정책 3개:
  - it0650: 혼자 주행 기본 (예선, `race_lidar.yaml` 기본값)
  - it0850
  - r850_2100: 상대 차 대응 잔차

## PC에서 확인한 것
- **시뮬과 일치:** 시뮬 18에피소드(정책 3개 × 6, 절반은 상대 차 있음), 약 10,800스텝에서 같은 스캔·속도를 차 경로에 넣었다.
  관측과 행동 차이는 최대 7.5e-7이다 (`runs/h2h/p0/parity.py`).
- **실차 스캔 재생 (12/07, 열린 루프):** 당시 실제 주행 조향과의 상관은 it0650 0.81~0.84, it0850 0.89~0.90이다. 위치추정 정책의 같은 시험은 0.92였다.
- **계산 시간 (PC):** 스캔당 p99 0.07 ms (r850_2100은 0.20 ms). 위치추정 경로는 2.3~4.5 ms다.
- **ROS 노드:** 가짜 ROS 모듈로 노드를 띄워 bag 메시지를 넣었다. `/drive` 정상, 정지 명령 정상.
  - 실제 ROS(Foxy)와 colcon build는 PC에서 시험하지 못했다.
- 시뮬은 1080빔/269.3°, 차는 1081빔/270°다. 앞 1080빔을 쓰면 각도 차이는 최대 0.36°다. 기존 경로와 같은 처리다.

## 1. 설치
```bash
cd ~/ros2_ws
tar czf ~/backup_before_lidar.tgz src/f1tenth_ros/f1tenth_stack src/f1tenth/racing
unzip -o ~/car_lidar_1213.zip -d .
colcon build --packages-select f1tenth_stack     # race_lidar.yaml, race_node.py 를 install 쪽에 반영
source install/setup.bash
```

## 2. 차에서 먼저 측정 (ROS 없이, 1분)
```bash
cd ~/ros2_ws/src/f1tenth
python3 -m racing.lidar_bench                                                          # it0650
python3 -m racing.lidar_bench --policy runs/h2h/res2_0850/ckpt/it2100/policy.npz       # r850_2100
```
- `whole act() p99`가 5 ms 아래면 충분하다. 스캔 간격은 25 ms다.
- `non-finite commands: 0`이어야 한다.
- 결과를 보내 주세요.

## 3. 주행 (처음엔 느리게)
```bash
ros2 launch f1tenth_stack race_launch.py race_config:=$(ros2 pkg prefix f1tenth_stack)/share/f1tenth_stack/config/race_lidar.yaml
ros2 topic pub --once /race_enable std_msgs/Bool "{data: true}"
```
- 시작 로그에 `LiDAR-only policy ... (no map, no localizer)`가 보여야 한다.
- 출발 위치 지정이 필요 없다. 위치추정이 없으므로 기다릴 필요도 없다.
- 5초마다 로그가 나온다: `lidar, v ... compute mean/max, scan->cmd max, skipped scans`
- 첫 주행은 `race_lidar.yaml`의 `v_limit`을 4로 한다. 그다음 6, 8로 올린다.
  - yaml을 고친 뒤에는 colcon build를 다시 하거나, `race_config:=`에 src 쪽 yaml 경로를 준다.
- 정책은 `race_lidar.yaml`의 `policy`에서 바꾼다. it0850과 r850_2100 경로가 주석에 있다.

## 4. 되돌리기
- 위치추정 경로: `race_config` 없이 실행하거나 `race_jetson.yaml`로 실행한다. 그 경로는 바뀌지 않았다.
- 파일째 되돌리기: `rollback/car_driver_v10j.py`, `rollback/race_node_v10j.py`
  - 각각 `src/f1tenth/racing/car_driver.py`, `src/f1tenth_ros/f1tenth_stack/f1tenth_stack/race_node.py`에 덮어쓴다.
  - 또는 `~/backup_before_lidar.tgz`를 푼다.

## 아직 없는 것
- 상대 차 게이트와 속도 상한(F3)은 아직 넣지 않았다. 다음 단계(P1)다.
  - 지금은 정책 하나만 고정으로 돈다.

---

# P1: 상대 차 게이트 (2026-12-14 추가)

`gate_policy`를 주면 켜진다. 기본값 `''`은 꺼짐이다. 꺼져 있으면 위 LiDAR 경로와 같다.

## 무엇을 하나 (`racing/opp_gate.py`)
1. **감지:**
   - 앞 ±30°, 6 m 안에서 폭 0.08~0.75 m, 양옆보다 0.35 m 이상 가까운 구간을 찾는다.
   - 0.3 m보다 가까운 것은 무시한다.
2. **인정:**
   - 3스캔 연속으로 보여야 한다.
   - 스스로 앞으로 1 m/s 넘게 움직여야 한다. 멈춘 물체와 벽 모서리는 차로 보지 않는다.
3. **정책 전환:** 차가 보이는 동안과 그 뒤 1초 동안 `gate_policy`(r850_2100)가 운전한다.
4. **속도 상한과 정지:**
   - 상한은 `sqrt(2·3·(거리−1))`이다. 보이지 않게 된 뒤 0.5초는 기억한 거리로 유지한다.
   - 상한은 현재 속도보다 8 m/s² 넘게 급제동을 요구하지 않는다.
   - **지금 보이는 차가 1.2 m 안이면 0 m/s를 명령한다.** 기억한 거리만으로는 정지하지 않는다.

## PC에서 확인한 것
- **시뮬 기준 구현과 일치:** 15경주, 약 2만 1천 스텝에서 행동 차이 0, 정책 선택·정지 불일치 0.
- **실차 bag 32개, 21만 스캔:**
  - 배포 코드 그대로 넣으면 주행 중 차 인정은 18프레임(5건)이다. 정지는 5프레임으로, 0.33 m의 붙은 물체를 1.3 m/s에서 본 한 건이다.
  - 비활성 상태에서는 0이 아닌 `/drive`가 0개다.
  - 처음 구현은 기억한 거리만으로 3.5 m/s에서 정지했다. 그래서 위 규칙으로 고쳤다.
- **시뮬 경주 192판 (상대 k 0.4~1.2):**

  | 구성 | 학습 맵 | 새 시드·L 맵 |
  |---|---|---|
  | 게이트 | 157승 | 132승 |
  | r850_2100 단독 | 123 | 110 |
  | it0850 단독 (it0650 단독은 같은 판으로 재지 않음) | 73 | 65 |

  - 혼자 주행은 it0650과 같다. 게이트는 켜지지 않는다.
- **계산 시간 (PC):** 게이트 포함 스캔당 p99 0.3 ms.
- **못 하는 것:** 처음부터 서 있는 차는 감지하지 않는다(48판 중 39판 충돌; it0850 단독은 41판). 달리다 멈춘 차는 계속 추적한다.

## 실차 시험 순서 (통과 기준은 미리 정한 것)
게이트를 켜려면 `race_lidar.yaml`에서 `gate_policy: runs/h2h/res2_0850/ckpt/it2100/policy.npz`로 바꾸고 colcon build를 다시 한다(또는 src 쪽 yaml을 `race_config:=`로 준다).
**항상 teleop 데드맨을 잡고 시험한다.**

1. **계산:** `python3 -m racing.lidar_bench --gate`에서 p99 < 25 ms면 통과다. 5 ms 아래가 예상값이다.
2. **혼자 주행, 게이트 켬:**
   - `v_limit` 4 → 6 → 8 순서로 올린다.
   - 5초 로그의 `gate: car seen N, h2h policy N, stop N`이 거의 0이어야 한다.
   - `ros2 bag record /scan /sensors/core /drive /race/gate_d /race/gate_use`로 기록해서 보내 주세요.
   - **통과 기준:** 정지 0, 랩 시간이 게이트 끈 것과 같음.
3. **움직이는 물체 뒤 따라가기:**
   - 다른 차, 또는 사람이 1.5 m/s 이상으로 끌거나 미는 상자(폭 0.2~0.6 m, 높이가 LiDAR에 걸리게)를 앞에 둔다.
   - 우리 차는 `v_limit` 3부터 시작한다.
   - `race/gate_use`가 켜지고 속도가 줄어야 한다.
   - **통과 기준:** 접촉 0.
4. **움직이다 멈추는 물체:**
   - 3번처럼 끌다가 세운다. `v_limit` 2 → 4 순서로 한다.
   - **통과 기준:** 접촉 0. 멈춘 위치의 간격을 알려 주세요.
5. **실패하면:**
   - 1~3번 실패: 게이트를 끈다(`gate_policy: ''`). LiDAR 단독(it0650)으로 달린다.
   - 4번만 실패: `gate_d_stop: 0`으로 정지만 끄고, 속도 상한은 유지한다.
   - 3번 bag을 보내 주시면 PC에서 재생해 감지 거리와 물체 속도 추정을 확인한다.

## 되돌리기
게이트 이전의 LiDAR 경로 파일은 `rollback/car_driver_lidar_nogate.py`, `rollback/race_node_lidar_nogate.py`에 있다. 게이트를 끄기만 하면 동작은 같다.

---

# 12/14 추가: 자기대국 1단계 재학습 정책 (게이트 정책 후보)

## 무엇인가
- r850_2100(C0의 게이트 정책)에서 출발했다. 시뮬에서 두 차 경주로 추가 학습한 두 번째 잔차다.
  - A, B: 두 에이전트를 함께 학습했다.
  - R: 기준 상대와만 학습한 대조군이다.
- 파일 형식은 r850_2100과 같다(it0850 + 잔차 + `res2_*`). it0850 부분은 바이트까지 같다.
- 차에서는 `gate_policy` 자리에만 넣는다. 혼자 주행(`policy`)은 계속 it0650이다.

## 시뮬 결과 (요약, 자세한 것은 `src/f1tenth/runs/h2h/selfplay/README.md` 끝 "1단계 재학습")
개발 세트 4개, 672판. 승 / 접촉 / 자기 사고:

| C0 (r850_2100) | A | B | R |
|---|---|---|---|
| 545 / 38 / 40 | 536 / 37 / 51 | 545 / 40 / 39 | 540 / 39 / 45 |

- 혼자 5바퀴와 멈춘 차 시험은 판마다 C0와 같다. 이 판들에서는 게이트가 켜지지 않는다.
- 깨끗한 추월은 C0와 후보 모두 거의 없다(세트마다 0~1판).
- **권장: 두 차 경주는 C0(r850_2100)로 달린다.** B·R은 C0보다 나쁘지 않지만 나은 점도 없다. 행동도 C0와 거의 같다(평균 차 0.01).

## PC에서 확인한 것
- **계산 (`python3 -m racing.lidar_bench --gate <경로>`, PC):** 세 정책 모두 whole act() p99 0.17~0.20 ms, non-finite 0.
- **실차 경로와 시뮬 게이트 일치 (`runs/h2h/selfplay/stage1b/gate_parity_stage1b.py`):**
  - 정책마다 15판, 약 2만 2천 스텝을 돌렸다.
  - 행동 차이 0, 정책 선택 불일치 0, 정지 불일치 0이다.
  - r850_2100에 했던 P1 시험(`runs/h2h/p1/gate_parity.py`)과 같은 방식이다.
- 실제 ROS와 Jetson에서는 시험하지 못했다.

## 차에서 써 보려면 (선택)
게이트 시험(위 P1 순서)을 r850_2100으로 먼저 통과한 뒤에 한다.
1. `race_lidar.yaml`의 `gate_policy`를 바꾼다.
   - B: `runs/h2h/selfplay/stage1b/ab/ckpt/it2600/B/policy.npz`
   - 바꾼 뒤 colcon build를 다시 하거나, src 쪽 yaml을 `race_config:=`로 준다.
2. 차에서 계산 시간을 잰다: `python3 -m racing.lidar_bench --gate runs/h2h/selfplay/stage1b/ab/ckpt/it2600/B/policy.npz`
3. P1의 2~4번 시험을 같은 기준으로 다시 한다(혼자 주행 정지 0, 따라가기 접촉 0, 멈춘 물체 접촉 0).
4. 되돌리기: `gate_policy`를 r850_2100 경로로 돌려놓는다. 코드는 바뀐 것이 없다.
