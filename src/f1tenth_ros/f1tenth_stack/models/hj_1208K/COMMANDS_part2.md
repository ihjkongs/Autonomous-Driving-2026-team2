# 12/8 실차 — 추가 K 모델 6개 (K1·K5·K10·K12·K6·K4), 터미널별

앞 문서(`COMMANDS.md`)와 같은 폴더(`models/hj_1208K`), 같은 터미널 이름(T1 PC, T2 준비·확인, T3 launch, T4 키보드, T5 bag, T6 주기 확인)을 쓴다. 추가 뒤 폴더 안 파일은 10개다. 지금 돌고 있는 K0 launch는 파일 추가에 영향을 받지 않는다.

> ⚠️ **안전 경고 — 이 문서의 모든 주행은 노드 제한값을 올린다.**
> - 상한 7·8 m/s, 가속 3·4, 감속 4·5는 **실차에서 한 번도 안 써 본 값**이다. 시뮬 차량 모델도 2/3 데이터로만 맞췄다.
> - 할지 말지는 **사용자가 직접 결정**한다. K0 상한 6이 10랩을 통과한 뒤에만 한다.
> - `vesc.yaml`(32000 rpm 상한, speed_max 30000, 전류·브레이크)은 절대 바꾸지 않는다. 8 m/s = 26,800 ERPM.
>
> 참고: K0에 `LIM=8.0`을 줘도 K1이 아니다. K0 파일의 출력 상한이 6이라 상한 6과 똑같이 달린다.

## 권장 순서 — 한 번에 한 가지만 바꾼다 (기준: K0 6/2/3)
| 모델 | 상한 / 가속 / 감속 | K0 대비 바꾸는 것 | 시뮬 랩 (예선 맵) | 실차 예상 (×1.09) |
|---|---|---|---|---|
| K1 | 8 / 2 / 3 | 상한만 6 위로 (가속·감속은 K0와 같음) | 13.55 s | 약 14.8 s |
| K5 | 8 / 2 / 4 | 감속만 +1 | 13.3 s | 약 14.5 s |
| K10 | 8 / 3 / 3 | 가속만 +1 | 13.23 s | 약 14.4 s |
| K12 | 8 / 2 / 5 | 감속만 +2 | 13.28 s | 약 14.5 s |
| K6 | 8 / 3 / 5 | 가속 +1, 감속 +2 | 12.57 s | 약 13.7 s |
| K4 | 7 / 4 / 5 | 가속 +2, 감속 +2 (파일 출력 상한 7) | 12.35 s | 약 13.5 s |

- 이미 받아 둔 K2(6/3/4), K3(8/3/4), K9(8/4/4)는 앞 문서 6–15단계다.

## 진행표
한 주행: **T3 붙이기 → T5 붙이고 5초 → T4 `l` → 주행 → T4 `s` → T5 `Ctrl-C`**.
다음 단계로: **T3 `Ctrl-C` → T2 `ros2 node list`**(agent_keyboard만 남아야 함) **→ 다음 T3 블록**.
닿으면 그 단계에서 멈추고 직전 통과 단계로 돌아간다. 새 모델은 항상 바퀴 띄움(DRY=true)부터 한다.

| 단계 | T3 launch | T5 bag | 랩 |
|---|---|---|---|
| 16 K1 바퀴 띄움 | T3-16 | (안 켬) | — |
| 17 K1 상한 6 | T3-17 | T5-17 | 3랩 |
| 18 K1 상한 7 | T3-18 | T5-18 | 3랩 |
| 19 K1 상한 8 | T3-19 | T5-19 | 10랩 |
| 20 K5 바퀴 띄움 | T3-20 | (안 켬) | — |
| 21 K5 상한 6 | T3-21 | T5-21 | 3랩 |
| 22 K5 상한 8 | T3-22 | T5-22 | 10랩 |
| 23 K10 바퀴 띄움 | T3-23 | (안 켬) | — |
| 24 K10 상한 6 | T3-24 | T5-24 | 3랩 |
| 25 K10 상한 8 | T3-25 | T5-25 | 10랩 |
| 26 K12 바퀴 띄움 | T3-26 | (안 켬) | — |
| 27 K12 상한 6 | T3-27 | T5-27 | 3랩 |
| 28 K12 상한 8 | T3-28 | T5-28 | 10랩 |
| 29 K6 바퀴 띄움 | T3-29 | (안 켬) | — |
| 30 K6 상한 6 | T3-30 | T5-30 | 3랩 |
| 31 K6 상한 8 | T3-31 | T5-31 | 10랩 |
| 32 K4 바퀴 띄움 | T3-32 | (안 켬) | — |
| 33 K4 상한 6 | T3-33 | T5-33 | 3랩 |
| 34 K4 상한 7 | T3-34 | T5-34 | 10랩 |

---

## T1 — PC (추가 파일 올리기)
**T1-4** (새 터미널이면 먼저. 붙여 넣은 뒤 passphrase 입력):
```
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519_ihjkongs
```
**T1-5** (첫 줄에 `hj/deploy-88e`가 나와야 한다):
```
cd ~/workspace/2026-2-rccar/Autonomous-Driving-2026-team2/.local/hj/worktrees/deploy-88e && git branch --show-current && git status --short
cp ../../261208/deploy_1208K/* src/f1tenth_ros/f1tenth_stack/models/hj_1208K/
git add src/f1tenth_ros/f1tenth_stack/models/hj_1208K && git commit -m "Add remaining qualifying-map K policies (K1, K4, K5, K6, K10, K12)"
git push
```

## T2 — Jetson (추가 파일 받기, K0가 도는 중에도 됨)
**T2-5** (`git fetch`가 비밀번호를 물을 수 있어서 맨 끝에 둔다):
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
cd ~/Autonomous-Driving-2026-team2 && git fetch origin hj/deploy-88e
```
**T2-6**:
```
cd ~/Autonomous-Driving-2026-team2
git checkout origin/hj/deploy-88e -- src/f1tenth_ros/f1tenth_stack/models/hj_1208K && git reset -q -- src/f1tenth_ros/f1tenth_stack/models/hj_1208K
cd src/f1tenth_ros/f1tenth_stack/models/hj_1208K && sha256sum -c SHA256SUMS && ls *.ts | wc -l && cd ~/Autonomous-Driving-2026-team2
```
- `OK` 10줄, 마지막 숫자 `10`.

**T2-3** (단계 사이마다, T3를 끈 뒤):
```
ros2 node list
```

## T4 — 키보드 (앞 문서 그대로 켜 둔다)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 run f1tenth_stack agent_keyboard
```

## T6 — 예측 주기 확인 (바퀴 띄운 단계에서만, 약 40 Hz면 Ctrl-C)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 topic hz /agent/prediction
```

## T3 — launch (단계마다 `Ctrl-C` 후 다음 블록)
로그에 `Incompatible`, `violates`, `exceeded scan_timeout`이 나오면 멈춘다. 다시 띄운 뒤 `ros2 node list`에 `/vesc_driver_node`가 있는지 본다.

**T3-16** K1 바퀴 띄움 (가속 2 / 감속 3)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_98a_K1_sacK1S1_0060m_off.ts; ACC=2.0; DEC=3.0; LIM=6.0; DRY=true
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-17** K1 상한 6 (가속 2 / 감속 3)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_98a_K1_sacK1S1_0060m_off.ts; ACC=2.0; DEC=3.0; LIM=6.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-18** K1 상한 7 (가속 2 / 감속 3)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_98a_K1_sacK1S1_0060m_off.ts; ACC=2.0; DEC=3.0; LIM=7.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-19** K1 상한 8 (가속 2 / 감속 3)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_98a_K1_sacK1S1_0060m_off.ts; ACC=2.0; DEC=3.0; LIM=8.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-20** K5 바퀴 띄움 (가속 2 / 감속 4)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_99a_K5_sacK5c_0019m_off.ts; ACC=2.0; DEC=4.0; LIM=6.0; DRY=true
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-21** K5 상한 6 (가속 2 / 감속 4)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_99a_K5_sacK5c_0019m_off.ts; ACC=2.0; DEC=4.0; LIM=6.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-22** K5 상한 8 (가속 2 / 감속 4)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_99a_K5_sacK5c_0019m_off.ts; ACC=2.0; DEC=4.0; LIM=8.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-23** K10 바퀴 띄움 (가속 3 / 감속 3)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_99c_K10_S10c_0060m_off.ts; ACC=3.0; DEC=3.0; LIM=6.0; DRY=true
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-24** K10 상한 6 (가속 3 / 감속 3)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_99c_K10_S10c_0060m_off.ts; ACC=3.0; DEC=3.0; LIM=6.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-25** K10 상한 8 (가속 3 / 감속 3)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_99c_K10_S10c_0060m_off.ts; ACC=3.0; DEC=3.0; LIM=8.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-26** K12 바퀴 띄움 (가속 2 / 감속 5)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_99c_K12_S12b_0060m_off.ts; ACC=2.0; DEC=5.0; LIM=6.0; DRY=true
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-27** K12 상한 6 (가속 2 / 감속 5)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_99c_K12_S12b_0060m_off.ts; ACC=2.0; DEC=5.0; LIM=6.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-28** K12 상한 8 (가속 2 / 감속 5)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_99c_K12_S12b_0060m_off.ts; ACC=2.0; DEC=5.0; LIM=8.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-29** K6 바퀴 띄움 (가속 3 / 감속 5)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_99a_K6_sacK6c_0019m_off.ts; ACC=3.0; DEC=5.0; LIM=6.0; DRY=true
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-30** K6 상한 6 (가속 3 / 감속 5)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_99a_K6_sacK6c_0019m_off.ts; ACC=3.0; DEC=5.0; LIM=6.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-31** K6 상한 8 (가속 3 / 감속 5)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_99a_K6_sacK6c_0019m_off.ts; ACC=3.0; DEC=5.0; LIM=8.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-32** K4 바퀴 띄움 (가속 4 / 감속 5)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_98c_K4_S8_0200m_off.ts; ACC=4.0; DEC=5.0; LIM=6.0; DRY=true
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-33** K4 상한 6 (가속 4 / 감속 5)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_98c_K4_S8_0200m_off.ts; ACC=4.0; DEC=5.0; LIM=6.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-34** K4 상한 7 (가속 4 / 감속 5)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_98c_K4_S8_0200m_off.ts; ACC=4.0; DEC=5.0; LIM=7.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```

## T5 — bag (주행마다 새 블록, 끝나면 `Ctrl-C`)

**T5-17** K1 상한 6
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K1_lim6_$(date +%H%M)
```
**T5-18** K1 상한 7
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K1_lim7_$(date +%H%M)
```
**T5-19** K1 상한 8
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K1_lim8_$(date +%H%M)
```
**T5-21** K5 상한 6
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K5_lim6_$(date +%H%M)
```
**T5-22** K5 상한 8
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K5_lim8_$(date +%H%M)
```
**T5-24** K10 상한 6
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K10_lim6_$(date +%H%M)
```
**T5-25** K10 상한 8
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K10_lim8_$(date +%H%M)
```
**T5-27** K12 상한 6
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K12_lim6_$(date +%H%M)
```
**T5-28** K12 상한 8
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K12_lim8_$(date +%H%M)
```
**T5-30** K6 상한 6
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K6_lim6_$(date +%H%M)
```
**T5-31** K6 상한 8
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K6_lim8_$(date +%H%M)
```
**T5-33** K4 상한 6
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K4_lim6_$(date +%H%M)
```
**T5-34** K4 상한 7
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K4_lim7_$(date +%H%M)
```
