# 12/8 실차 — K0부터 속도 올리기 (터미널별)

이 폴더의 파일은 모두 시뮬만 통과했고 **실차에서는 처음 돌린다**. main 브랜치와 코드는 바꾸지 않는다(파일은 `hj/deploy-88e` 브랜치로만 올린다). 응답 보정은 끈다.

> ⚠️ 바꾸지 않는 것: `vesc.yaml`(32000 rpm 상한, speed_max, 전류, 브레이크), bringup·mux·agent_node 코드, 키보드 `s` 정지.
> **K0는 예선 맵 전용**이다. 트랙 벽이 12/1 지도와 다르거나 주행 방향이 반대면 바로 박는다. 출발 위치·방향은 12/3과 같게 둔다.

## 진행표 — 단계마다 어느 터미널에 무엇을 붙이나
| 단계 | T3 launch | T5 bag | T4 키보드 | 통과 기준 |
|---|---|---|---|---|
| 1 K0 바퀴 띄움 | T3-1 | (안 켬) | — (T6 확인) | 로그 오류 없음, 약 40 Hz |
| 2 K0 상한 3, 2랩 | T3-2 | T5-2 | `l` … `s` | 무접촉, 약 20 s. **닿으면 K 전부 중단** |
| 3 K0 상한 4, 3랩 | T3-3 | T5-3 | `l` … `s` | 무접촉, 17–18 s |
| 4 K0 상한 5, 3랩 | T3-4 | T5-4 | `l` … `s` | 무접촉, 약 15.3 s |
| 5 K0 상한 6, 10랩 | T3-5 | T5-5 | `l` … `s` | 10랩 무접촉, 약 15 s → 예선 후보 |
| 6 ⚠️ K2 바퀴 띄움 | T3-6 | (안 켬) | — | 로그 오류 없음 |
| 7 ⚠️ K2 상한 5, 2랩 | T3-7 | T5-7 | `l` … `s` | 무접촉 |
| 8 ⚠️ K2 상한 6, 10랩 | T3-8 | T5-8 | `l` … `s` | 무접촉, 약 14.2 s |
| 9 ⚠️ K3 바퀴 띄움 | T3-9 | (안 켬) | — | 로그 오류 없음 |
| 10 ⚠️ K3 상한 6, 3랩 | T3-10 | T5-10 | `l` … `s` | 무접촉 |
| 11 ⚠️ K3 상한 7, 3랩 | T3-11 | T5-11 | `l` … `s` | 무접촉 |
| 12 ⚠️ K3 상한 8, 10랩 | T3-12 | T5-12 | `l` … `s` | 무접촉, 약 13.8 s |
| 13 ⚠️ K9 바퀴 띄움 | T3-13 | (안 켬) | — | 로그 오류 없음 |
| 14 ⚠️ K9 상한 6, 3랩 | T3-14 | T5-14 | `l` … `s` | 무접촉 |
| 15 ⚠️ K9 상한 8, 10랩 | T3-15 | T5-15 | `l` … `s` | 무접촉, 약 13.3 s |

한 주행: **T3 붙이기 → T5 붙이고 5초 → T4 `l` → 주행 → T4 `s` → T5 `Ctrl-C`**.
다음 단계로: **T3 `Ctrl-C` → T2 `ros2 node list`(agent_keyboard만 남아야 함) → 다음 T3 블록**.
닿으면 그 단계에서 멈추고 직전 통과 단계로 돌아간다.

> ⚠️ **6단계부터는 노드 가속·감속 제한값과 속도 상한을 올린다.** 가속 3·4, 감속 4, 상한 7·8 m/s는 실차에서 한 번도 안 써 본 값이고, 시뮬 차량 모델도 2/3 데이터로만 맞췄다. **할지 말지는 사용자가 직접 결정**한다. `vesc.yaml`(32000 rpm 상한)은 절대 바꾸지 않는다. 6단계는 K0 상한 6이 10랩 통과한 뒤에만 한다.

---

## T1 — PC (한 번)
**T1-1** (붙여 넣은 뒤 passphrase 입력):
```
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519_ihjkongs
```
**T1-2** (첫 줄에 `hj/deploy-88e`가 나와야 한다):
```
cd ~/workspace/2026-2-rccar/Autonomous-Driving-2026-team2/.local/hj/worktrees/deploy-88e && git branch --show-current && git status --short
mkdir -p src/f1tenth_ros/f1tenth_stack/models/hj_1208K && cp ../../261208/deploy_1208K/* src/f1tenth_ros/f1tenth_stack/models/hj_1208K/
git add src/f1tenth_ros/f1tenth_stack/models/hj_1208K && git commit -m "Add 12/8 qualifying-map K policies (K0, K2, K3, K9)"
git push
```
**T1-3** (끝나고, bag을 노트북 `pull_from_jetson.sh`로 `~/workspace/2026-2-rccar/rc_backup/bags/`에 옮긴 뒤):
```
cd ~/workspace/2026-2-rccar/Autonomous-Driving-2026-team2/.local/hj/261204/runkit && python3 analyze_run.py ~/workspace/2026-2-rccar/rc_backup/bags/hj1208K_* --out out_1208K
```

## T2 — Jetson 준비·확인
**T2-1** (`git fetch`가 비밀번호를 물을 수 있어서 맨 끝에 둔다):
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
cd ~/Autonomous-Driving-2026-team2 && git branch --show-current && git log -1 --oneline && git status --short
git fetch origin hj/deploy-88e
```
**T2-2**:
```
cd ~/Autonomous-Driving-2026-team2
git checkout origin/hj/deploy-88e -- src/f1tenth_ros/f1tenth_stack/models/hj_1208K && git reset -q -- src/f1tenth_ros/f1tenth_stack/models/hj_1208K
cd src/f1tenth_ros/f1tenth_stack/models/hj_1208K && sha256sum -c SHA256SUMS && cd ~/Autonomous-Driving-2026-team2
grep -n -E 'speed_to_erpm_gain|speed_max' src/f1tenth_ros/f1tenth_stack/config/vesc.yaml
ros2 node list
```
- `sha256sum`: 4줄 모두 `OK`.
- `grep`: `3350.0`, `30000.0`. 다르면 멈춘다(6 m/s는 20,100 ERPM, 8 m/s는 26,800 ERPM으로 30,000 아래).
- `ros2 node list`: 비어 있어야 한다.

**T2-3** (단계 사이마다, T3를 끈 뒤):
```
ros2 node list
```
(`agent_keyboard`만 남아 있어야 한다)

**T2-4** (되돌리기, 원할 때만):
```
rm -r ~/Autonomous-Driving-2026-team2/src/f1tenth_ros/f1tenth_stack/models/hj_1208K
```

## T4 — Jetson 키보드 (한 번 켜고 계속 둔다)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 run f1tenth_stack agent_keyboard
```
`l` 시작, `s` 정지.

## T6 — Jetson 예측 주기 확인 (바퀴 띄운 단계 1·6·9·13에서만)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 topic hz /agent/prediction
```
약 40 Hz면 `Ctrl-C`.

## T3 — Jetson launch (단계마다 `Ctrl-C` 후 다음 블록)
로그에 `Incompatible`, `violates`, `exceeded scan_timeout`이 나오면 멈춘다.

**T3-1** K0 바퀴 띄움
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_97s_B9_0140m_off.ts; ACC=2.0; DEC=3.0; LIM=3.0; DRY=true
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-2** K0 상한 3
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_97s_B9_0140m_off.ts; ACC=2.0; DEC=3.0; LIM=3.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-3** K0 상한 4
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_97s_B9_0140m_off.ts; ACC=2.0; DEC=3.0; LIM=4.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-4** K0 상한 5
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_97s_B9_0140m_off.ts; ACC=2.0; DEC=3.0; LIM=5.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-5** K0 상한 6
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_97s_B9_0140m_off.ts; ACC=2.0; DEC=3.0; LIM=6.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-6** ⚠️ K2 바퀴 띄움 (가속 3 / 감속 4)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_98c_K2_S2_0080m_off.ts; ACC=3.0; DEC=4.0; LIM=5.0; DRY=true
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-7** ⚠️ K2 상한 5
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_98c_K2_S2_0080m_off.ts; ACC=3.0; DEC=4.0; LIM=5.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-8** ⚠️ K2 상한 6
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_98c_K2_S2_0080m_off.ts; ACC=3.0; DEC=4.0; LIM=6.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-9** ⚠️ K3 바퀴 띄움 (가속 3 / 감속 4)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_98a_K3_sacS1_0040m_off.ts; ACC=3.0; DEC=4.0; LIM=6.0; DRY=true
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-10** ⚠️ K3 상한 6
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_98a_K3_sacS1_0040m_off.ts; ACC=3.0; DEC=4.0; LIM=6.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-11** ⚠️ K3 상한 7
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_98a_K3_sacS1_0040m_off.ts; ACC=3.0; DEC=4.0; LIM=7.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-12** ⚠️ K3 상한 8
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_98a_K3_sacS1_0040m_off.ts; ACC=3.0; DEC=4.0; LIM=8.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-13** ⚠️ K9 바퀴 띄움 (가속 4 / 감속 4)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_99d_K9_A7_0039m_off.ts; ACC=4.0; DEC=4.0; LIM=6.0; DRY=true
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-14** ⚠️ K9 상한 6
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_99d_K9_A7_0039m_off.ts; ACC=4.0; DEC=4.0; LIM=6.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
**T3-15** ⚠️ K9 상한 8
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
POL=driving_policy_99d_K9_A7_0039m_off.ts; ACC=4.0; DEC=4.0; LIM=8.0; DRY=false
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```

## T5 — Jetson bag (주행마다 새 블록, 끝나면 `Ctrl-C`)
**T5-2** K0 상한 3
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K0_lim3_$(date +%H%M)
```
**T5-3** K0 상한 4
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K0_lim4_$(date +%H%M)
```
**T5-4** K0 상한 5
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K0_lim5_$(date +%H%M)
```
**T5-5** K0 상한 6
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K0_lim6_$(date +%H%M)
```
**T5-7** ⚠️ K2 상한 5
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K2_lim5_$(date +%H%M)
```
**T5-8** ⚠️ K2 상한 6
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K2_lim6_$(date +%H%M)
```
**T5-10** ⚠️ K3 상한 6
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K3_lim6_$(date +%H%M)
```
**T5-11** ⚠️ K3 상한 7
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K3_lim7_$(date +%H%M)
```
**T5-12** ⚠️ K3 상한 8
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K3_lim8_$(date +%H%M)
```
**T5-14** ⚠️ K9 상한 6
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K9_lim6_$(date +%H%M)
```
**T5-15** ⚠️ K9 상한 8
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
ros2 bag record -a -o ~/hj1208K_K9_lim8_$(date +%H%M)
```

---

## 참고: 파일과 시뮬 근거
| 파일 | 조합 | 가속 / 감속 | 시뮬 랩 (예선 맵) |
|---|---|---|---|
| `driving_policy_97s_B9_0140m_off.ts` | K0 | 2 / 3 | 상한 3 → 18.2 s, 3.5 → 16.3, 5 → 14.1, 6 → 13.8 |
| `driving_policy_98c_K2_S2_0080m_off.ts` | K2 | 3 / 4 | 상한 6 → 13.05 |
| `driving_policy_98a_K3_sacS1_0040m_off.ts` | K3 | 3 / 4 | 6 → 13.2, 8 → 12.70 |
| `driving_policy_99d_K9_A7_0039m_off.ts` | K9 | 4 / 4 | 6 → 12.95, 8 → 12.20 |

- 실차 예상 랩은 12/3 88e-real의 실차/시뮬 비율(+9 %)로 어림한 것이다.
- 처음 보는 지도에서는 K 모델이 26판 중 0–3판만 완주했다. 예선 맵 전용이다.
- 주행 뒤에는 접촉 여부·위치, 이상한 소리, 직선 흔들림, 헤어핀 진입 속도를 메모한다. bag만으로는 접촉을 확정할 수 없다.
