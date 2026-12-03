# 88e-real (하한 1.1) 실차 시험 묶음 — 2026-12-03

- 파일: `driving_policy_88e_real_c113_f110.ts` (sha256은 `SHA256SUMS`)
  - 88e 앙상블(LiDAR 전용 4320, main `standalone_policy` 계약) + 속도 보정 c1.13(v ≤ 4 m/s에서 v/1.13) + **속도 하한 1.1 m/s**
  - 원본: `src/f1tenth/results/hj/261203/91_floor/driving_policy_c113_f110.ts`
- 확인한 것 [확인]
  - main `standalone_policy.py`로 로드, 메타데이터 4320/4프레임/0.48 rad/속도 1~6 m/s, 출력 최저 1.1(예외 없음)
  - 이 PC 1스레드 추론 p50 0.77 ms, p95 1.13 ms
  - 시뮬 3랩 × 2시드: cap1.5, cap3, sysid_real, lad_s1.13 모두 완주 8/8, 최소 벽 여유 8.2~11.8 cm
- 확인 안 된 것: 10랩 전체 조건 평가, **실차 주행 전부**

## 안전 (매번)
- 32000 rpm, `vesc.yaml`, 속도·가감속 제한, 정지 장치는 바꾸지 않는다. 아래 명령은 main의 limiter(가속 2, 감속 3)를 그대로 거친다.
- 바퀴 띄운 dry_run → 바닥 1.5 → 2.0 → 3.0, 앞 단계 무사고일 때만 올린다.
- `agent_keyboard` 창을 항상 열어 두고 이상하면 `s`. 배터리 셀 전압 확인.

## 1. Jetson으로 옮기기 (GitHub 브랜치 `hj/deploy-88e`)
- 이 PC: origin/main에서 만든 worktree에 이 폴더를 `src/f1tenth_ros/f1tenth_stack/models/hj88e_real/`로 넣고 커밋·push.
- Jetson: main 브랜치는 그대로 두고 `git checkout origin/hj/deploy-88e -- <그 폴더>`로 파일만 꺼낸 뒤 unstage, `sha256sum -c SHA256SUMS`.
- 정책 파일 경로: `/home/team2/Autonomous-Driving-2026-team2/src/f1tenth_ros/f1tenth_stack/models/hj88e_real/driving_policy_88e_real_c113_f110.ts`
- 전체 명령은 `COMMANDS.md`.

## 2. 실행 (Jetson, 한 줄)
dry_run(바퀴 띄움):
```
ros2 launch f1tenth_stack bringup_launch.py project_root:=/home/team2/Autonomous-Driving-2026-team2 agent_python:=/home/team2/venv/torch210/bin/python policy_file:=/home/team2/Autonomous-Driving-2026-team2/src/f1tenth_ros/f1tenth_stack/models/hj88e_real/driving_policy_88e_real_c113_f110.ts vesc_config:=/home/team2/Autonomous-Driving-2026-team2/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml speed_limit:=1.5 max_acceleration:=2.0 max_deceleration:=3.0 dry_run:=true
```
- 확인: `Scan rejected` 없음, scan 카운트 초당 약 40, `/agent/prediction` 조향 방향.
- 바닥 주행: 같은 명령에서 `dry_run:=false`. 단계마다 `speed_limit`만 1.5 → 2.0 → 3.0.

키보드(다른 터미널):
```
cd ~/Autonomous-Driving-2026-team2 && source install/setup.bash && ros2 run f1tenth_stack agent_keyboard
```
`l` 시작, `s` 정지.

bag(주행마다, `l` 누르기 전에 켜고 5초 정지 상태 기록):
```
ros2 bag record -o hj88e_lim1.5_$(date +%m%d_%H%M) /scan /odom /sensors/core /ackermann_cmd /drive /agent/prediction /agent/command_preview /agent/control /tf /tf_static
```

## 3. 볼 곳 (시뮬 호 길이, 출발점 기준)
- s≈17~18 m 좌회전(모델 5·77/79/85b1이 실패한 곳, 실차 최저속 지점)
- s≈26 m S자(12/1 상한 6 충돌 위치), 헤어핀 s≈29.5 / 48.5 m
- 직선에서 1.1 m/s 근처로 떨어질 때 덜그덕거림 여부

bag은 평소처럼 `pull_from_jetson.sh`로 이 PC `rc_backup/bags/`에 옮기면 구간별 속도·지연·위치추정을 바로 분석한다.
