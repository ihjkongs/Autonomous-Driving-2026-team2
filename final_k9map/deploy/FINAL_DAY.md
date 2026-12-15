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

- **아직 실차·ROS에서 실행해 보지 않았다.** 노트북에서 확인한 것은 다음뿐이다:
  - 모델 검사(`preflight_final.py`, K9 파일로 통과, 계산시간 p95 10ms)
  - 가짜 노드로 근접 정지 끼우기 동작
- 그래서 아래 2절(바퀴 띄움)부터 차례로 확인한다.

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
  - 판정 시드(3099xx) 결과는 W007에서 나온다(`X9f`).
  - B·A2가 모두 쓸 수 없을 때만 쓴다. 앞차 학습은 없다.
  - **등록 상한은 6m/s다.**
- `A2`: **등록됨(02:52, 기본 모델 아님).** W007 판정 시드에서 D1 5/5(랩 10.35초, 여유 15.1cm), D2 24/24, TM6 6/6으로 통과했다. 노트북 모델 검사(`preflight_final.py`)도 통과했다(예선 녹화 입력에서 속도 1.36–6.20m/s, 조향 최대 0.48).
  - W008(2대 판정) 결과가 오면 상태 문구를 바꾼다. 앞차 학습이 없어 앞차가 있으면 부적합하다(아래).
- `B`: 연구실 W008이 끝나면 노트북이 등록하고 push한다. 그 전에는 없다.
  - `B` = W005b2 앞차 학생, `A2` = W005c 단독 학생(S_r7)이다.
  - **W005b2 결과(02:32 보고):** 앞차 학생 4개 모두 2대 dev 관문(28회 모두 완주·무접촉)을 통과하지 못했다. 그래서 W008이 2대 dev 성적이 가장 좋은 S_r7(완주 22/28, 앞차 접촉 5)을 B로 보충 판정한다(02:39 개정).
    - 같은 시험에서 A2는 완주 4/28, 앞차 접촉 22였다. **A2는 앞차를 거의 피하지 못한다.**
    - 남은 접촉은 코너를 돌자마자 서 있는 차와 2m/s 앞차에서 났다(접촉 때 2–4m/s).
  - W008에서 B·A2 모두 2대 관문을 통과하지 못하면, 단독 판정을 통과한 모델 중 2대 완주가 많은 쪽이 **"2대 관문 미통과 최선 후보"**로 기본 모델이 된다. `check`의 `[INFO]` 상태 줄에 그 문구가 나온다. 그 경우 4.3 앞차 시험을 꼭 한다.
  - 둘 다 **최고 6m/s 교사**로 배웠다. 모델 출력은 대략 6m/s 이하일 것이고, 상한 6과 8의 차이는 작을 것으로 본다.
  - 등록 상한은 8이다. 6m/s를 넘는 출력이 실제로 나오는지는 녹화로 확인한다.
  - **W005c 결과(01:47 보고):** A2가 될 학생 S_r7은 시뮬 PF 10랩 3/3, 랩 10.35초(X9 14.73초), 최고 6.11m/s, 여유 15cm다.
    - 직선 흔들림(hp_rms 0.063)이 X9(0.040)의 약 1.6배라 엄격 선택에서는 빠졌고, 진동 대체 규칙으로 A2가 된다. 교사 자신의 흔들림(0.0645)을 따라 한 것으로 본다.
    - 그래서 4.2에서 흔들림 숫자를 단계마다 본다. B도 같은 교사로 배우므로 같을 가능성이 크다.
- 기본 모델은 아직 없다. 항상 `--model`을 붙인다.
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

기존 K9 주행·키보드·녹화 창을 모두 Ctrl+C로 끝낸 뒤 실행한다. 기존 폴더(`~/Autonomous-Driving-k9-trial`, main)는 건드리지 않는다.

```bash
cd ~/Autonomous-Driving-2026-team2
git fetch origin research/final-k9map-20261215
git worktree add --track -b research/final-k9map-20261215 ~/Autonomous-Driving-final-k9map origin/research/final-k9map-20261215
cd ~/Autonomous-Driving-final-k9map
bash k9_trial/run.sh build
bash final_k9map/deploy/final.sh check --model K9ref --speed 2
bash final_k9map/deploy/final.sh check --model X9 --speed 6
bash final_k9map/deploy/final.sh check --model A2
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
- `B`가 아직 등록되지 않았으면 "등록된 모델이 아닙니다"가 나온다. 정상이다.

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
  - W004b 교사가 시뮬 직선에서 X9의 약 2배로 조향을 흔들었다.
  - B·A2가 W005b2·W007의 "진동 대체"(`choice_osc`, `d1_osc_only_first`)로 뽑혔으면 특히 본다(`check`의 `[INFO]` 상태 줄에 나온다).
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

### 4.3 앞차 시험 (디텍션 박스를 단 조교차, 본선 모델, 근접 정지 켬)

1. **느린 앞차:** 앞차가 2–3m/s로 앞에서 달린다. 우리 차가 속도를 낮추고 닿지 않아야 한다.
2. **서 있는 차, 직선 끝:** 아래 직선 끝(왼쪽 90° 코너 직전)에 세워 둔다. 우리 차가 0.5m 안팎 뒤에서 서야 한다. 앞차가 출발하면 다시 출발해야 한다.
3. **서 있는 차, 코너 출구:** 그 코너를 돈 직후(오른쪽 벽 쪽)에 세워 둔다. 2와 같이 본다.
   - **시뮬에서 가장 많이 닿은 장면이다**(W005b2: 코너 뒤 정지 차에 3–4m/s로 접촉). 상한 4부터 시작해 한 단계씩 올린다.
   - 닿는 상한이 있으면, 경기에서 그 상한을 쓸지(빠르지만 사고 차에 닿을 수 있음) 낮출지 정한다. 접촉 2회가 1랩 패널티다.

- 상한은 4.2에서 정한 값을 쓴다. 처음에는 4–5에서 시작한다.
- 매번 녹화한다. 접촉하면 바로 S를 누른다.

### 4.4 대체 모델

B에 문제가 있으면 A2로 같은 순서를 반복한다.

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model A2 --speed 3
```

B·A2가 모두 등록되지 않았거나 실차에서 완주하지 못하면 X9로 같은 순서를 반복한다. 상한 6까지만 올린다.

```bash
cd ~/Autonomous-Driving-final-k9map && bash final_k9map/deploy/final.sh start --model X9 --speed 3
```

## 5. 가감속 값

- 기본은 K9 예선과 같은 8/4/7이다.
- 12/15 838 설정(가속 3 / 감속 8)으로 바꾸려면 `--accel 3 --decel 8`을 붙인다.
- 둘 중 무엇이 낫다는 근거는 아직 없다. 바꿀 때는 한 번에 하나만 바꾸고 녹화한다.

## 6. 녹화 보내기와 노트북 분석

- 녹화 폴더 `~/drive_final_*`와 `~/drive_final_*_settings`는 기존 방식대로 노트북 `~/projects/`로 옮긴다.
- 노트북에서 근접 정지 작동을 다시 계산하려면(`ODOM` 자리에 `odom`, 라벨은 자유):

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
- `모델 …의 등록 상한은 … m/s입니다`: 그 모델에 등록된 상한보다 `--speed`가 높다(K9ref 2, X9 6). `--speed`를 낮춘다.
- 주행 창이 `agent_node` 종료로 멈춘다: `final_k9map/deploy/local/sessions/<시각>/launch.log` 끝 40줄을 노트북에 보낸다.
- 근접 정지를 의심하면 같은 조건으로 `--no-closestop`을 실행해 비교한다.
