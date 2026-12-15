# 본선 실차 명령서 (외곽 모델 + 근접 정지)

작성: 노트북 Claude, 2026-12-16 00:20 KST.

개정: 00:53 KST. 모델별 등록 상한과 상태 문구를 추가했다. 등록 상한보다 높은 `--speed`는 `check`·`start`가 거부한다.

개정: 01:21 KST. 학습 순서가 W005c·W005b2로 바뀐 것을 반영했다(교사 최고 6m/s).

개정: 01:39 KST. 4.2와 6에 녹화 점검 도구 `final_bag_check.py`(직선 흔들림 숫자, 근접 정지 횟수)를 추가했다.

개정: 01:52 KST. W005c 결과(A2 예정 S_r7, 시뮬 랩 10.35초, 최고 6.1m/s, 직선 흔들림 X9의 약 1.6배)를 0절에 반영했다.

개정: 02:09 KST. 녹화 점검 도구가 지도 없이 랩타임도 낸다(LiDAR 장면 재방문). 4.2에 반영했다.

개정: 02:24 KST. 본선 측량 녹화로 근접 정지 오탐을 확인한 결과를 0절에 넣었다(`review/closestop_final_survey.md`).

개정: 02:41 KST. W005b2 결과(앞차 학생이 2대 관문 미통과)와 W008 개정(B 보충 판정, "최선" 기본 후보)을 0절·4.3에 반영했다.

개정: 02:52 KST. W007 판정을 통과한 A2(W005c S_r7)를 W008 전에 미리 등록했다(기본 모델 아님). 1절 검사에 A2를 넣었다.

개정: 03:11 KST. W008 결과로 B(W005b2 S_r7)를 등록하고 **기본 모델로 정했다.** B도 2대 관문은 통과하지 못했다("2대 관문 미통과 최선 후보"). 0절·1절·2절·4.3·4.4를 고쳤다.

개정: 03:37 KST. X9 설명과 상태 문구를 W007 판정 결과로 고쳤다. 노트북에서 기본 모델(B)과 모델별 상한 거부를 확인했다. 4.5 기록표를 넣었다.

개정: 04:06 KST. 처음부터 다시 읽고 고쳤다: 시험 순서 안내(2절 → 1절·4.1), 1절 기존 폴더 브랜치, 4.4 X9 조건, 6절 설명. 출력 문구(`[READY]`, `[RECORD]`, 녹화 이름)는 코드와 대조했다.

- **아직 실차·ROS에서 실행해 보지 않았다.** 노트북에서 확인한 것은 다음뿐이다:
  - 모델 검사(`preflight_final.py`): K9·X9·A2·B 파일로 통과했고, 노트북 계산시간은 p95 10ms 이하였다.
  - 모델 선택·상한 거부(`final_profile`): `--model` 없으면 B, 등록 상한을 넘는 `--speed`는 거부
  - 가짜 노드로 근접 정지 끼우기 동작
- 그래서 1절(받기·검사) → 4.1(바퀴 띄움) → 4.2 순서로 차례로 확인한다.

## 0. K9 예선 실행과 다른 점

| 항목 | K9 예선(`k9_trial/race.sh`) | 본선(`final_k9map/deploy/final.sh`) |
|---|---|---|
| 모델 | K9 A7 고정 | `release_final.json`에 등록된 모델. `--model`로 고른다. |
| 근접 정지 | 없음 | 기본으로 켜짐. `--no-closestop`으로 끈다. |
| 차량 설정·노드 코드 | `k9_trial/configs`, `src/` | **같은 파일을 그대로 쓴다**(수정 없음, 해시 검사). |
| 기본 상한/가속/감속 | 8/4/7 | 8/4/7. `--speed --accel --decel`로 바꾼다. |
| 녹화 이름 | `drive_k9_limit…` | `drive_final_<모델>_cs<on/off>_limit…_a…_d…_cpu_<시각>` |

**등록된 모델**(`release_final.json`):

- `K9ref`: 예선 K9 파일 그대로다. **바퀴 띄움 시험(실행 경로·근접 정지)에만 쓴다.**
  - **등록 상한은 2m/s다.** `--speed`를 2보다 높게 주면 거부된다.
  - 연구실 W004 외곽 시뮬에서 K9는 3번 모두 23–24초에 벽에 부딪혔다.
  - **트랙 위에서 달리지 않는다.**
- `X9`: K9 계보의 시작 학생이다(메타데이터 상한 6m/s, 출력 최고 약 5m/s). **비상 대체용이다.**
  - 같은 시뮬(dev 시드)에서 8 plant × 2시드 모두 완주했다. PF 10랩 2/2, 랩 14.7초, 최소 여유 6.5cm 이상이다.
  - 판정 시드(W007 `X9f`)도 통과했다: D1 5/5(랩 14.73초), D2 23/24, TM6 6/6.
  - B·A2가 실차에서 완주하지 못할 때만 쓴다. 앞차 학습은 없다.
  - **등록 상한은 6m/s다.**
- `B`: **기본 모델이다(03:07 등록).** `--model`을 빼면 B로 실행된다. 아래 명령에는 확인을 위해 `--model B`를 그대로 적었다.
  - 정체: W005b2에서 앞차가 있는 시뮬로 배운 학생 S_r7이다. 최고 6m/s 교사로 배웠다.
  - `check`의 `[INFO]` 상태 줄은 **"기본 모델(2대 관문 미통과 최선 후보)"**로 시작한다. W008 규칙대로 B·A2 모두 2대 관문을 넘지 못해, 2대 완주가 많은 B가 기본이 됐다.
  - 단독 판정(판정 시드, W008 2b)은 통과했다: D1 5/5(랩 10.35초, 최소 여유 15.4cm), D2 23/24, TM6 6/6. 랩타임은 A2와 같다.
  - **2대 판정(W008, 근접 정지 켬, 40회):** 완주 18/40, 앞차 접촉 22. 벽 0, 거짓 정지 0, 단독 랩 손실 0.
    - 완주한 장면: 앞차 없음, 3·4m/s 앞차, 반대편에서 5m/s로 출발한 차, PF 차량 모델의 2m/s 앞차
    - **닿은 장면: 서 있는 차 5종 전부(PF·TM 모두), TM 차량 모델의 2m/s 앞차.** 위치와 속도는 4.3의 표에 있다.
    - 근접 정지를 꺼도 결과가 같았다. 근접 정지는 직전 명령 2m/s 이하에서만 작동하므로 2–5m/s로 다가가는 접촉은 막지 못한다.
  - 노트북 모델 검사를 통과했다. 예선 녹화 입력에서 속도 1.10–7.29m/s, 조향 최대 0.48, CPU p95 7.5ms였다.
  - 직선 흔들림(시뮬 hp_rms 0.065)은 X9(0.040)의 약 1.6배다. 교사의 흔들림(0.0645)을 따라 한 것으로 본다. 4.2에서 단계마다 본다.
  - 등록 상한은 8이다. 6m/s를 넘는 출력이 실제로 나오는지는 녹화로 확인한다.
- `A2`: **단독 대체(02:52 등록).** W005c 단독 학생 S_r7이다(B와 이름은 같지만 다른 모델이다).
  - W007 단독 판정 통과: D1 5/5(10.35초, 여유 15.1cm), D2 24/24, TM6 6/6. 노트북 모델 검사 통과(속도 1.36–6.20m/s).
  - 앞차 학습이 없다. W008 2대 판정에서 완주 4/40, 앞차 접촉 36이었다. **3·4m/s 앞차에도 닿는다.**
  - B가 단독 주행에서 문제(벽 접촉, 큰 흔들림)를 보일 때만 쓴다.
- 기본 모델은 `B`다. 이 문서의 명령은 모두 `--model`을 적는다.
- `check`·`start`는 모델의 상태 문구를 `[INFO] 모델 … 상태:` 줄로 출력한다.

**근접 정지:**

- 범퍼 앞 0.5m·좌우 ±0.15m 상자를 조향 방향으로 휘게 그린다. 빔 8개 이상이 3프레임(0.075초) 연속으로 잡히고, 직전 속도 명령이 2m/s 이하이면 0으로 멈춘다.
- 상자가 0.2초 비면 풀린다. 가속 제한에 따라 다시 출발한다.
- 2m/s보다 빠를 때는 작동하지 않는다. 그 속도의 감속은 모델이 맡는다.
- 작동하면 `/agent/assist_status`가 `blocked_close`가 되고, 주행 창 로그에 `Close-range stop engaged`가 나온다.
- **본선 트랙 확인(노트북, 녹화 재생):** 12/15 측량 녹화(Model5, 1.5m/s)의 외곽 정방향 약 4랩·역방향 약 3랩 동안 상자에 빔이 한 번도 들어오지 않았다(작동 0회).
  - 작동은 지름길 분기점(아래 직선 x≈−2.5에서 왼쪽으로 꺾을 때)과 지름길 통로 안에서만 났다.
  - 측량선은 중앙에 가깝다. 본선 모델이 느리게 달릴 때의 선에서는 확인하지 못했다.
  - 단독 주행에서 작동하면 지도에 없는 물체(사람, 상자, 호스 끝)를 먼저 의심한다.

## 1. 처음 한 번: 받기·빌드·검사 (Jetson SSH)

기존 K9 주행·키보드·녹화 창을 모두 Ctrl+C로 끝낸 뒤 실행한다. 기존 폴더(`~/Autonomous-Driving-2026-team2`의 main, 예선 `~/Autonomous-Driving-k9-trial`의 `trial/k9-20261213`)는 건드리지 않는다. 새 폴더 `~/Autonomous-Driving-final-k9map`을 같은 저장소의 worktree로 만든다(예선 K9 README와 같은 방식).

```bash
cd ~/Autonomous-Driving-2026-team2
git fetch origin research/final-k9map-20261215
git worktree add --track -b research/final-k9map-20261215 ~/Autonomous-Driving-final-k9map origin/research/final-k9map-20261215
cd ~/Autonomous-Driving-final-k9map
bash k9_trial/run.sh build
bash final_k9map/deploy/final.sh check --model K9ref --speed 2
bash final_k9map/deploy/final.sh check --model X9 --speed 6
bash final_k9map/deploy/final.sh check --model A2
bash final_k9map/deploy/final.sh check --model B
```

- `check`는 모터 명령을 보내지 않는다. 다음 항목을 확인한다:
  - 파일 해시
  - 설치 경로
  - 모델 출력 범위
  - 근접 정지 자체시험
  - CPU 계산시간 p95 ≤ 25ms
- `[OK] 검사 결과:`가 나와야 한다. 실패하면 출력 전문을 노트북에 보낸다.

## 2. 업데이트 (모델 등록 뒤마다)

```bash
cd ~/Autonomous-Driving-final-k9map && git pull --ff-only origin research/final-k9map-20261215
bash final_k9map/deploy/final.sh check --model B
```

- 파이썬 파일만 바뀌었으면 다시 빌드할 필요가 없다. `src/`는 바뀌지 않는다.
- B의 `[INFO]` 상태 줄이 "기본 모델(2대 관문 미통과 최선 후보)"로 시작하면 정상이다(W008 결과).

## 3. 창 구성

**창1 (주행 준비):**

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 3
```

`[READY] … 모델 B CPU · 근접정지 on · 상한3 / 가속4 / 감속7 · L 입력 대기`를 확인한다.

**창2 (녹화, 시험 때만):**

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh record
```

**창3 (키보드):** L 출발 / S 정지

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh key
```

근접 정지 상태를 따로 보고 싶을 때(선택):

```bash
cd ~/Autonomous-Driving-final-k9map && source /opt/ros/foxy/setup.bash && source install/setup.bash && ROS_DOMAIN_ID=2 ros2 topic echo /agent/assist_status
```

## 4. 시험 순서

### 4.1 바퀴 띄움: 실행 경로와 근접 정지 (모델 K9ref, 상한 2)

상한을 2로 둬야 정지 조건(직전 명령 ≤ 2m/s)이 성립한다.

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model K9ref --speed 2
```

1. L을 누른다. 바퀴가 돈다.
2. 범퍼 앞 30–40cm, 정면에 상자나 판(폭 20cm 이상)을 둔다. 바퀴가 멈춰야 한다. 로그에 `Close-range stop engaged`가 나온다.
3. 치운다. 약 0.2초 뒤 바퀴가 다시 돈다.
4. 범퍼 앞 70cm 이상, 또는 옆으로 25cm 이상 비켜 둔다. 멈추지 않아야 한다.
5. S를 누른다. Ctrl+C로 창1을 끝낸다.

### 4.2 단독 주행 (본선 모델, 근접 정지 켬)

- 상한을 3 → 4 → 5 → 6 → 8 순서로 올리고, 단계마다 5랩을 녹화한다.
- 단계마다 창1을 Ctrl+C로 끝내고 상한만 바꿔 다시 시작한다.

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 3
```

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 8
```

**단계마다 적을 것:**

- 벽 접촉, 완주 랩 수
- 랩타임(스톱워치. 녹화 점검의 `랩` 줄로도 확인한다)
- **앞차가 없는데 근접 정지가 작동한 횟수**(로그의 `Close-range stop engaged`)
- **아래 직선에서 좌우로 흔들리는지**(눈으로 보고 영상으로 남긴다).
  - B·A2 모두 시뮬 직선 흔들림이 X9의 약 1.6배로, 시뮬 선택 기준(1.5배)을 넘었다. 교사(최고 6m/s)의 흔들림을 따라 한 것으로 본다.
  - 흔들림이 커지는 상한이 있으면 그 아래 상한을 쓴다.
- **녹화를 끝낸 뒤(녹화 창 Ctrl+C) 숫자로 확인한다.** Jetson에서 읽기만 하는 도구다. 녹화 폴더 이름은 녹화 창의 `[RECORD]` 줄이나 `bash final_k9map/deploy/final.sh list`로 본다.

```bash
cd ~/Autonomous-Driving-final-k9map && ~/venv/torch210/bin/python final_k9map/tools/final_bag_check.py ~/drive_final_B_cson_limit3_a4_d7_cpu_YYYYMMDD_HHMMSS
```

  - `근접 정지 래퍼: 켜짐`이어야 한다. `근접 정지 작동` 횟수가 앞차 없이 1 이상이면 아래 비교 주행을 한다.
  - `랩` 줄: 출발 2–12초 뒤의 한 장면을 기준으로, 같은 장면을 다시 지난 시각 사이를 잰다. 첫 랩(출발 가속)은 빠지므로 5랩을 달리면 보통 4랩이 나온다.
    - 예선 녹화에서 위치 추정 궤적과 비교해 랩마다 0.08초 안에서 맞았다.
    - `구분`이 2보다 작으면 믿지 않는다. `확인:` 줄은 정지·손으로 재출발·통과 놓침이 낀 랩이다.
  - `직선 흔들림 hp_rms`: 시뮬과 같은 식(조향 − 0.525초 이동평균)을 조향 평균 0.06rad 이하·명령 1.5m/s 이상 구간에 적용한 값이다. 트랙 위치를 모르므로 시뮬 숫자와 1:1로 비교하지 않는다.
  - 참고(예선 트랙, 이 도구로 계산): K9 상한 3은 0.034, K9 상한 8은 0.058–0.097(이 상태로 완주 랩 있음), G3(최대 명령 5.05)은 0.027.
  - 같은 모델의 앞 단계보다 1.5배 이상 커지거나 0.10을 넘으면 그 아래 상한을 후보로 둔다. 시뮬 선택 기준(X9의 1.5배)을 옮긴 잠정 기준이고, 실차로 검증된 경계는 아니다.

단독 주행 중 근접 정지가 한 번이라도 작동하면 같은 상한으로 비교 주행을 한다.

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model B --speed 8 --no-closestop
```

마지막에 정한 상한으로 **10랩 연속**을 녹화한다.

### 4.3 앞차 시험 (디텍션 박스를 단 조교차, 모델 B, 근접 정지 켬)

**시뮬에서 B가 닿은 장면(W008, 판정 시드 2개 × PF·TM 차량 모델):**

| 장면 | 앞차 위치 | 닿을 때 우리 차 위치 | 닿을 때 우리 속도(시뮬) |
|---|---|---|---|
| 아래 직선에 서 있는 차 | 지름길 분기 바로 뒤(x≈−1.5) | 그 약 0.6m 뒤 | 2.5–3.4m/s |
| 첫 왼쪽 90° 코너 출구에 서 있는 차 | 코너를 돈 직후(1.0, 2.5) | 코너 안(1.0, 1.9) | 4.3–5.1m/s |
| 왼쪽 끝 회전부 출구에 서 있는 차 | 아래 직선 시작(x≈−15.3, 출발선 약 7m 전) | 그 약 0.6m 뒤 | 1.9–2.1m/s(근접 정지가 0.2초 작동했지만 닿음) |
| 2m/s로 달리는 앞차(TM 차량 모델만) | 위쪽 구간 | (−9.5, 3.9) | 2.3–3.0m/s |

- "서 있는 차"는 2초 또는 5초 서 있다가 출발하는 차다. 경기에서 상대가 사고로 멈췄다가 그 자리에서 다시 출발하는 경우에 해당한다.
- B는 3·4m/s 앞차, 반대편에서 5m/s로 출발한 차에는 시뮬에서 닿지 않았다.
- 실차에서도 같은지는 모른다. 아래 순서로 확인한다. 매번 녹화하고, 닿기 전에 S를 누를 준비를 한다.

1. **느린 앞차:** 앞차가 3m/s, 다음에 2m/s로 앞에서 달린다. 우리 차가 속도를 낮추고 닿지 않아야 한다.
2. **서 있는 차, 아래 직선:** 지름길 분기 바로 뒤(오른쪽으로 계속 가는 외곽 쪽)에 세워 둔다. 우리 차가 0.5m 안팎 뒤에서 서야 한다. 앞차가 출발하면 다시 출발해야 한다.
3. **서 있는 차, 첫 코너 출구:** 아래 직선 끝 왼쪽 90° 코너를 돈 직후에 세워 둔다. **시뮬에서 가장 빠르게(4–5m/s) 닿은 장면이다.**
4. **서 있는 차, 왼쪽 끝 회전부 출구:** 회전부를 빠져나와 아래 직선에 들어선 직후에 세워 둔다.

- 상한은 3에서 시작해 4 → 5 → 4.2에서 정한 값으로 올린다. 닿는 상한이 나오면 그 위로 올리지 않는다.
- 조교차가 부딪히면 안 되는 상황이면, 처음 몇 번은 같은 폭(약 20–28cm)·LiDAR 높이의 부딪혀도 되는 상자로 대신할 수 있다. 시뮬 앞차 모양과 다르므로 결과는 참고로만 쓴다.
- **경기 상한 정하기:** 단독 랩타임 이득과 서 있는 차에 닿을 위험을 같이 본다. 접촉 2회가 1랩 패널티다.
  - 서 있는 차에 닿는 상한보다 낮은 상한이 단독 5랩도 완주하면 그 상한을 쓰는 것을 먼저 검토한다.
  - B는 최고 6m/s 교사로 배웠으므로, 상한 6과 8의 랩타임 차이는 작을 것으로 본다(녹화의 `랩` 줄로 확인).

### 4.4 대체 모델

B가 단독 주행에서 문제(벽 접촉, 큰 흔들림)를 보이면 A2로 4.2를 반복한다. A2는 앞차가 있으면 시뮬에서 거의 다 닿았으므로(2대 완주 4/40) 4.3은 상한 3에서만 확인한다.

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model A2 --speed 3
```

B·A2가 모두 실차에서 완주하지 못하면 X9로 4.2를 반복한다. 상한 6까지만 올린다. X9도 앞차 학습이 없다.

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model X9 --speed 3
```

### 4.5 기록표 (단계마다 한 줄, 노트북에 사진이나 글로 보낸다)

랩타임·흔들림·근접 정지 횟수는 녹화를 끝낸 뒤 `final_bag_check.py` 출력에서 옮긴다.

| 시각 | 모델 | 상한 | 가속/감속 | 앞차 | 완주 랩 | 벽·앞차 접촉 | 근접 정지(앞차 없이) | 랩타임(도구) | hp_rms | 녹화 이름 |
|---|---|---|---|---|---|---|---|---|---|---|
|  | B | 3 | 4/7 | 없음 |  |  |  |  |  |  |
|  | B | 4 | 4/7 | 없음 |  |  |  |  |  |  |
|  | B | 5 | 4/7 | 없음 |  |  |  |  |  |  |
|  | B | 6 | 4/7 | 없음 |  |  |  |  |  |  |
|  | B | 8 | 4/7 | 없음 |  |  |  |  |  |  |
|  | B |  | 4/7 | 느린 앞차 3m/s |  |  |  |  |  |  |
|  | B |  | 4/7 | 느린 앞차 2m/s |  |  |  |  |  |  |
|  | B |  | 4/7 | 서 있는 차: 아래 직선 |  |  |  |  |  |  |
|  | B |  | 4/7 | 서 있는 차: 첫 코너 출구 |  |  |  |  |  |  |
|  | B |  | 4/7 | 서 있는 차: 왼쪽 끝 회전부 출구 |  |  |  |  |  |  |

- 앞차 줄의 "근접 정지" 칸에는 앞차 뒤에서 섰는지(예/아니오)를 적는다.
- 앞차 시험에서 닿았으면, 닿을 때의 상한과 위치를 적는다.

## 5. 가감속 값

- 기본은 K9 예선과 같은 8/4/7이다.
- 12/15 838 설정(가속 3 / 감속 8)으로 바꾸려면 `--accel 3 --decel 8`을 붙인다.
- 둘 중 무엇이 낫다는 근거는 아직 없다. 바꿀 때는 한 번에 하나만 바꾸고 녹화한다.

## 6. 녹화 보내기와 노트북 분석

- 녹화 폴더 `~/drive_final_*`와 `~/drive_final_*_settings`는 기존 방식대로 노트북 `~/projects/`로 옮긴다.
- 노트북에서 근접 정지 작동을 다시 계산하려면 아래처럼 `녹화이름:odom:라벨`을 준다(라벨은 아무 이름):

```bash
cd ~/projects && /home/jiwon/venv/torch210/bin/python Autonomous-Driving-final-k9map/final_k9map/tools/closestop_bag_replay.py /tmp/closestop_check.json drive_final_B_cson_limit8_a4_d7_cpu_YYYYMMDD_HHMMSS:odom:run1
```

- 노트북에서 여러 녹화를 한 번에 보려면(직선 흔들림, 명령 속도, 바퀴 환산 속도, 근접 정지 작동):

```bash
cd ~/projects && /home/jiwon/venv/torch210/bin/python Autonomous-Driving-final-k9map/final_k9map/tools/final_bag_check.py drive_final_B_cson_limit3_a4_d7_cpu_YYYYMMDD_HHMMSS drive_final_B_cson_limit8_a4_d7_cpu_YYYYMMDD_HHMMSS --json /tmp/final_bag_check.json
```

## 7. 안 되면

- `[FAIL] Deploy file changed after freeze`: 노트북이 등록한 뒤 코드가 바뀌었다. `git pull`로 최신을 받는다. 그래도 나오면 노트북에 알린다.
- `등록된 모델이 아닙니다`: `release_final.json`에 그 모델이 없다. `--model K9ref --speed 2`로 실행 경로만 시험할 수 있다.
- `모델 …의 등록 상한은 … m/s입니다`: 그 모델에 등록된 상한보다 `--speed`가 높다(K9ref 2, X9 6, A2·B 8). `--speed`를 낮춘다.
- 주행 창이 `agent_node` 종료로 멈춘다: `final_k9map/deploy/local/sessions/<시각>/launch.log` 끝 40줄을 노트북에 보낸다.
- 근접 정지를 의심하면 같은 조건으로 `--no-closestop`을 실행해 비교한다.
