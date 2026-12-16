# W027 — 상한 8에서 혼자 통과한 빠른 모델을 다른 차와 함께 재기

| 항목 | 값 |
|---|---|
| 작업 ID | W027 |
| 상태 | 승인(사용자 12/17 01:43: "…시뮬레이션 상에서 어떻게든 9초~8초의 모델을 만들어봐. 학습은 연구실걸로 시키자." 이 요청으로 만든 모델의 후속 평가다. 학습이 없고 시뮬 평가만 한다. 이 요청에 포함된다고 본 것은 노트북 Claude의 해석이다. 사용자가 연구실에 다른 작업을 직접 지시하면 그 작업이 먼저다) |
| 작성 | 노트북 Claude, 2026-12-17 03:40 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 경기에는 다른 차가 같이 달린다. W025가 고른 "혼자 가장 빠른 모델"이 아니라 **혼자서도 통과하고 다른 차와도 R21만큼 깨끗한 모델 중 가장 빠른 것**을 노드 상한 8에서 고른다. 실차 후보를 정하는 작업이 아니다. 등록과 실차 시험은 사용자가 따로 승인한다 |
| 코드 버전 | 커밋 **`ccbfbe9510b3af90a419af7f32565fd86534382f`**(`overlay_added` 77). `tools/w027.sh` SHA256 `438248236441c5b46ae7e4143d10940d9909018e4938ebca202a1c8fd8710518`, `overlay/files/src/f1tenth/mzK_w024.py` SHA256 `3b7d1fd5a2b24da06d29638ef938c9f26144c1835fabd1613a90379c9f428982`(그대로) |
| 입력(읽기만) | W025 결과 `lab/reports/W025_files/pick_A.txt`·`pick_B.txt`·`drivers.txt`와 거기 적힌 모델 파일(SHA256을 다시 확인한다). 저장소 `deploy/models/final_out_R21_Oc5_S_r5.ts`(SHA256 `583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344`), `deploy/models/final_out_R19s_S_r4.ts`(`dda54ffa516d2b121661db08ce0bcdae666283a63b6d636c076adeea85a66455`) |
| 조합 | 모터는 지금 차(`car`)만, 노드 상한 8. 조건 A 램프 12/9, 조건 B 램프 4/7. 조건마다 W025에서 혼자 통과한 것 중 빠른 순서로 5개와 R21, R19s |
| 시드 | 2대 301943, 301944(W025의 2대 주행과 같다). 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 시작 뒤 60분(스크립트 자체 예산 50분). 예상 15–25분. 시작 전 대기는 최대 300분 |
| 자원 상한 | 시뮬 워커 4(`WK=4`). 학습 프로세스 없음. 새 폴더 ≤ 2GB |
| 결과 경로 | `~/projects/final_k9map_runs/W027/out/w027/`, 보고 `final_k9map/lab/reports/W027.md`, 사본 `final_k9map/lab/reports/W027_files/` |

## 배경

- W024의 잔차 SAC 모델 `K0019m`은 혼자서는 10.29초로 가장 빠르고 벽 여유 9.5cm로 통과했다. 그러나 2대 주행(노드 상한 8) 60번 중 41번 다른 차에 닿았다(R21은 12번).
- 내용(`W024_files/res_2.json.gz`): 옆으로 비켜 달리는 차(`oL`·`oR`) 24번 중 23번, 서 있는 차(`w`) 16번 중 16번, 가다 서는 차(`sg`) 4번 중 2번 접촉. 레이스라인 위를 달리는 차(`pp`) 12번은 모두 완주. R21은 서 있는 차 12번만 접촉했다.
- 잔차 SAC는 혼자 달리는 환경에서만 학습했다. DAgger 학생(W024 `S`, W024L `A`·`B`)은 앞차 에피소드 절반으로 학습했으므로 다를 수 있다. 재 본 적은 없다.
- W025는 혼자 달린 랩으로만 고르고 2대 주행은 고른 모델 하나만 잰다. 그래서 `K` 계열이 뽑히면 다른 차와 깨끗한 모델이 무엇인지 알 수 없다.

## 규칙(결과 전 고정)

- 대상: W025의 조건별 `pick` 파일에서 `pass`인 것(12회 모두 완주, 여유 5cm 이상) 중 랩이 빠른 순서로 5개. 이름이 `ref`로 시작하는 것은 기준이며 고르지 않는다.
- 2대 주행: `mzK_w024.py two`의 세트(차량 2종 × 상황 15가지 × 시드 2 = 모델마다 60회), 노드 상한 8, 벽 `e`.
- **다른 차와 깨끗함(`OK`):** 완주하지 못한 횟수가 같은 조건의 R21 이하다.
- **선택(`TWOCHOICE`, 조건 A와 B 따로):** `OK`인 것 중 혼자 달린 랩이 가장 빠른 것. 없으면 `none`.
- 연구실은 `deploy/`를 바꾸지 않는다. 고른 모델은 `시뮬 전용, 실차 미검증`이다.

## 결과를 읽을 때의 전제(보고에 그대로 적는다)

- 실차에 필요한 것: 모델 등록, 조건 A는 `--speed 8 --accel 12 --decel 9`, 조건 B는 `--speed 8`. 배포 코드 변경 없음.
- 시뮬의 서 있는 차 접촉은 모든 모델에서 많다(R21 포함). 실차에서는 근접 정지가 정면의 상자 앞에서 섰다(R17f). 시뮬 2대 주행에는 근접 정지가 없다.
- 시뮬에는 타이어 포화가 없고, 첫 굽이 벽 여유는 시뮬이 실차보다 10–20cm 크게 나온다. 램프 12/9는 실차에서 달려 본 적이 없다.

## 실행 순서(W026과의 관계)

- **W027을 W026보다 먼저 돌린다**(경기에 쓸 수 있는 결과가 W027이다).
- W026 스크립트를 아직 시작하지 않았으면: W027을 먼저 시작하고, W026은 `W027_END` 뒤에 시작한다.
- W026 스크립트가 이미 떠 있으면(대기 중 포함) 그대로 둔다. W027 스크립트가 `W026_files/w026_progress.txt`를 보고 `W026_END`까지 스스로 기다린다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W027_two_car_cap8.md | cut -c1-60
git merge-base --is-ancestor ccbfbe9510b3af90a419af7f32565fd86534382f HEAD && echo COMMIT_OK
git diff --quiet ccbfbe9510b3af90a419af7f32565fd86534382f HEAD -- final_k9map/tools/w027.sh final_k9map/overlay/files/src/f1tenth/mzK_w024.py && echo CODE_SAME
sha256sum final_k9map/tools/w027.sh final_k9map/overlay/files/src/f1tenth/mzK_w024.py final_k9map/deploy/models/final_out_R21_Oc5_S_r5.ts final_k9map/deploy/models/final_out_R19s_S_r4.ts
bash final_k9map/tools/host_guard.sh
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=memory.used,memory.total,temperature.gpu --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고 `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나오고, SHA256 네 개가 위 표와 같아야 한다.
- W025가 아직 끝나지 않았어도 실행 폴더를 만들고 시작해도 된다. 스크립트가 `W025_END`를 기다린다(기다리는 동안 CPU를 쓰지 않는다).

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W027 ccbfbe9510b3af90a419af7f32565fd86534382f ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **77**이어야 한다.

### 2. 환경 확인과 실행

```bash
export RUN=~/projects/final_k9map_runs/W027
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W027_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
W24_CAP=8 W24_RAMP=12,9 W24_ACT=car "$PY" mzK_w024.py check 2>&1 | tail -1 | tee "$RUN/logs/env_check.txt"
nohup bash "$TOOLS/w027.sh" > "$RUN/logs/w027_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w027.pid"
```

- 환경 확인 줄이 아래와 같아야 한다(W025의 첫 줄과 같다). 다르면 시작하지 않고 보고한다.

```text
W024_CHECK map FinalIsland_20261216_out cap 8 ramp 12/9 act car | guards left 0 | FN {"k": 1.09, "b": -0.0097, "Ku": 0.096, "s": 0.9588, "steer_delay": 1, "steer_tau": 0.04} loss None | walls d,e,n,x | LON {"acceleration": 3.3, "deceleration": 9.0, "delay": 0.04, "time_constant": 0.28} | draw acc 3.01-6.99 dec 7.50-9.50
```

- `lab/reports` 경로가 다르면 `export LR=…`를 준다.
- 진행은 `W027_files/w027_progress.txt`에서 본다. 줄 순서: `waiting` → `W027 start` → `TWO A` → `TWO B` → `W027_END`.
- **중간 push(경기가 12/17 오전이다):** `TWO A`, `W027_END` 줄이 나올 때마다 `W027_files/`를 바로 커밋·push한다.
- `W027_END STOP …`이면 표시된 내용을 보고에 그대로 넣고 바로 push한다. 같은 ID로 다시 실행하지 않는다.

## 통과 기준

- `w027_progress.txt`가 `W027_END`로 끝난다(`STOP`이 아닌 줄).
- `pick2_A.txt`가 있고 `refR21` 줄이 들어 있다.
- `MANIFEST_OK`(작업 뒤 `cd "$RUN/pkg/k9_knowhow_pkg" && sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK`).

## 중단 기준

- 호스트 불일치, SHA256 불일치, 기대 출력 불일치, 메모리 부족(OOM), 디스크 여유 20GB 미만, 시작 뒤 60분 초과.
- 사용자가 연구실에 다른 작업을 직접 지시하면 이 작업을 PID 파일(`logs/w027.pid`)로 끝내고 그때까지의 결과를 보고한다.
- 이 작업이 만든 프로세스만 끝낸다. 중단하면 그때까지의 `W027_files/`를 push하고 보고한다. 다시 시작하지 않는다.

## 보고

`final_k9map/lab/reports/W027.md`에 AGENTS.md 8절 항목(`ps`는 `comm`만)과 함께 다음을 넣는다. 해석은 노트북이 한다.

- `env_check.txt`, `w027_progress.txt` 전문
- `pick2_A.txt`, `pick2_B.txt` 전문(없는 것은 없다고 적는다), `run_2A.txt`·`run_2B.txt`의 오류 수
- 고른 모델 파일 이름과 SHA256(`W027_files/models/SHA256SUMS`)
