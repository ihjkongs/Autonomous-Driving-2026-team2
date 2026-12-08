# 12/8 실차 — K0부터 속도 올리기 (예선 맵 전용 K 모델)

이 폴더의 파일은 모두 시뮬만 통과했고 **실차에서는 처음 돌린다**. 응답 보정은 **끔**(인자를 생략한다).

| 파일 | 조합 | 가속 / 감속 | 시뮬 랩 (예선 맵) | 실차 예상 (×1.09) |
|---|---|---|---|---|
| `driving_policy_97s_B9_0140m_off.ts` | **K0** | 2 / 3 (지금 노드 값) | 상한 3 → 18.2 s, 3.5 → 16.3, 5 → 14.1, 6 → 13.8 | 3 → 약 19.8 s, 5 → 15.3, 6 → 15.0 |
| `driving_policy_98c_K2_S2_0080m_off.ts` | K2 | **3 / 4** | 상한 6 → 13.05 | 약 14.2 |
| `driving_policy_98a_K3_sacS1_0040m_off.ts` | K3 | **3 / 4** | 6 → 13.2, 8 → 12.70 | 8 → 약 13.8 |
| `driving_policy_99d_K9_A7_0039m_off.ts` | K9 | **4 / 4** | 6 → 12.95, 8 → 12.20 | 8 → 약 13.3 |

- 출력 범위(파일 안 계약): 속도 1.0–6 (K0, K2), 1.0–8 (K3, K9). 조향 ±0.48.
- 실차 예상은 12/3 88e-real의 실차/시뮬 비율 +9 %로 어림한 것이다.
- 예선 맵 전용이다. 처음 보는 지도에서는 26판 중 0–3판만 완주했다. **트랙 벽이 12/1 지도와 다르거나 방향이 반대면 바로 박는다.**

> ⚠️ 바꾸지 않는 것: `vesc.yaml`(32000 rpm 상한, speed_max, 전류, 브레이크), bringup·mux·agent_node 코드, 키보드 `s` 정지.
> K2·K3·K9의 가속 > 2, 감속 > 3, 상한 > 6은 **실차에서 한 번도 안 써 본 값**이다. 노드 제한값을 올리는 일이므로 **사용자가 직접 결정**한다.

## A. PC — 배포 브랜치에 올리기
```
eval "$(ssh-agent -s)"
```
```
ssh-add ~/.ssh/id_ed25519_ihjkongs
```
```
cd ~/workspace/2026-2-rccar/Autonomous-Driving-2026-team2/.local/hj/worktrees/deploy-88e && git status --short
```
(아무것도 안 나와야 한다)
```
mkdir -p src/f1tenth_ros/f1tenth_stack/models/hj_1208K && cp ../../261208/deploy_1208K/* src/f1tenth_ros/f1tenth_stack/models/hj_1208K/
```
```
git add src/f1tenth_ros/f1tenth_stack/models/hj_1208K && git commit -m "Add 12/8 qualifying-map K policies (K0, K2, K3, K9)"
```
```
git push
```

## B. Jetson — 준비
```
cd ~/Autonomous-Driving-2026-team2 && git log -1 --oneline && git status --short
```
```
git fetch origin hj/deploy-88e && git checkout origin/hj/deploy-88e -- src/f1tenth_ros/f1tenth_stack/models/hj_1208K && git reset -q -- src/f1tenth_ros/f1tenth_stack/models/hj_1208K
```
```
cd src/f1tenth_ros/f1tenth_stack/models/hj_1208K && sha256sum -c SHA256SUMS && cd ~/Autonomous-Driving-2026-team2
```
VESC 값 확인(읽기만):
```
grep -n -E 'speed_to_erpm_gain|speed_max' src/f1tenth_ros/f1tenth_stack/config/vesc.yaml
```
- 기대값: 3350, 30000. 6 m/s는 20,100 ERPM, 8 m/s는 26,800 ERPM으로 speed_max 30,000(< 32,000) 아래다. 값이 다르면 멈추고 알린다.

이전 노드가 남아 있지 않은지 확인한다(비어 있어야 한다):
```
ros2 node list
```

### 터미널마다 공통 (launch·키보드·bag 창 모두)
```
source /opt/ros/foxy/setup.bash && source ~/Autonomous-Driving-2026-team2/install/setup.bash
```
```
P=/home/team2/Autonomous-Driving-2026-team2; M=$P/src/f1tenth_ros/f1tenth_stack/models/hj_1208K; V=$P/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml; PY=/home/team2/venv/torch210/bin/python
```

### 주행마다 이 줄만 바꾼다 (예: K0, 상한 3, 바퀴 띄움)
```
POL=driving_policy_97s_B9_0140m_off.ts; ACC=2.0; DEC=3.0; LIM=3.0; DRY=true
```

### launch (응답 보정 없음)
```
ros2 launch f1tenth_stack bringup_launch.py project_root:=$P agent_python:=$PY vesc_config:=$V policy_file:=$M/$POL speed_limit:=$LIM max_acceleration:=$ACC max_deceleration:=$DEC enable_speed_limiter:=true left_turn_assist:=false keyboard_control:=true dry_run:=$DRY
```
- 키보드 창: `ros2 run f1tenth_stack agent_keyboard`. `l`은 시작, `s`는 정지다. 이 창은 항상 열어 둔다.
- bag 창: `l`을 누르기 전에 켜고 5초 기다린다. 태그는 주행마다 바꾼다.
```
ros2 bag record -a -o ~/hj1208K_K0_lim3_$(date +%H%M)
```
- 확인 창: `ros2 topic hz /agent/prediction` (약 40 Hz).

## C. 순서
| # | 무엇 | 줄 | 통과 기준 | 실패하면 |
|---|---|---|---|---|
| 0 | 출발 전 | — | 배터리 셀 전압 기록. 트랙 벽이 12/1과 같음. 출발 위치·방향이 12/3과 같음. 사람은 트랙 밖 | — |
| 1 | K0 로드 (바퀴 띄움) | `POL=driving_policy_97s_B9_0140m_off.ts; ACC=2.0; DEC=3.0; LIM=3.0; DRY=true` | 로그에 `Incompatible`, `violates`, `exceeded scan_timeout` 없음. prediction 약 40 Hz | 멈추고 로그를 가져온다 |
| 2 | K0 상한 3, 2랩 | `LIM=3.0; DRY=false` | 무접촉, 랩 약 20 s | **K 모델 전부 중단**(트랙이 지도와 다르다는 뜻). 88e-real로 |
| 3 | K0 상한 4, 3랩 | `LIM=4.0` | 무접촉, 랩 17–18 s 근처 | 상한 3에서 멈춘다 |
| 4 | K0 상한 5, 3랩 | `LIM=5.0` | 무접촉, 랩 약 15.3 s | 상한 4에서 멈춘다 |
| 5 | **K0 상한 6, 10랩** | `LIM=6.0` | 10랩 무접촉, 랩 약 15 s → **예선 후보** | 상한 5에서 10랩 |
| 6 | (선택, ⚠️) K2 로드 → 주행 | `POL=driving_policy_98c_K2_S2_0080m_off.ts; ACC=3.0; DEC=4.0; LIM=5.0` 로 2랩 → `LIM=6.0` 로 5–10랩 | 무접촉, 랩 약 14.2 s | K0 6/2/3으로 돌아간다 |
| 7 | (선택, ⚠️) K3 | `POL=driving_policy_98a_K3_sacS1_0040m_off.ts; ACC=3.0; DEC=4.0` 로 `LIM=6.0` → `7.0` → `8.0` | 무접촉, 상한 8에서 랩 약 13.8 s | 직전 통과로 |
| 8 | (선택, ⚠️) K9 | `POL=driving_policy_99d_K9_A7_0039m_off.ts; ACC=4.0; DEC=4.0` 로 `LIM=6.0` → `8.0` | 무접촉, 상한 8에서 랩 약 13.3 s | 직전 통과로 |

- 새 파일(6·7·8)은 처음에 `DRY=true`로 로드만 확인하고 나서 바닥에 내린다.
- 한 단계에서는 한 가지만 바꾼다. 6은 가속·감속만 바꾸고 상한은 6 그대로다. 7은 상한만 올린다. 8은 가속만 올린다.
- 주행 뒤에는 접촉 여부·위치, 이상한 소리, 직선 흔들림, 헤어핀 진입 속도를 메모한다. bag만으로는 접촉을 확정할 수 없다.
- 단계를 바꿀 때는 launch를 `Ctrl-C`로 끄고 `ros2 node list`가 비었는지 본 다음 다시 띄운다.

## D. 끝나고 — PC 분석
노트북 `pull_from_jetson.sh`로 bag을 `~/workspace/2026-2-rccar/rc_backup/bags/`에 옮긴 뒤:
```
cd ~/workspace/2026-2-rccar/Autonomous-Driving-2026-team2/.local/hj/261204/runkit && python3 analyze_run.py ~/workspace/2026-2-rccar/rc_backup/bags/hj1208K_* --out out_1208K
```

## E. 되돌리기 (Jetson)
```
rm -r ~/Autonomous-Driving-2026-team2/src/f1tenth_ros/f1tenth_stack/models/hj_1208K
```
