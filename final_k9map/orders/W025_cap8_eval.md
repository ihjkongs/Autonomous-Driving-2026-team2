# W025 — W024 계열 모델을 지금 차의 노드 한도(상한 8)에서 재는 평가

| 항목 | 값 |
|---|---|
| 작업 ID | W025 |
| 상태 | 승인(사용자 12/17 01:43: "지금까지의 데이터들을 이용하고, bc 및 가감속 최대 속도 상한에 얽매이지 말고, 논문을 조사하든 뭘 하든 해서 시도해볼만한 모든걸 적용해보고 시뮬레이션 상에서 어떻게든 9초~8초의 모델을 만들어봐. 학습은 연구실걸로 시키자." 이 요청으로 만든 W024·W024L 모델의 후속 평가다. 학습이 없고 시뮬 평가만 한다. 이 요청에 포함된다고 본 것은 노트북 Claude의 해석이다. 사용자가 연구실에 다른 작업을 직접 지시하면 그 작업이 먼저다) |
| 작성 | 노트북 Claude, 2026-12-17 03:04 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W024·W024L 모델 가운데 **배포 코드를 바꾸지 않고** 실차에 올릴 수 있는 설정(노드 속도 상한 8)에서 가장 빠른 것을 고른다. 실차 후보를 정하는 작업이 아니다. 등록과 실차 시험은 사용자가 따로 승인한다 |
| 코드 버전 | 커밋 **`64ffe065b87bb0fec0c6afacb603683e30ad21e3`**(`overlay_added` 76). `tools/w025.sh` SHA256 `bd234c1c094255c98175b6103db0de105a54eb84080e3ffe3abd4c73de566e16`, `overlay/files/src/f1tenth/mzK_w024.py` SHA256 `3b7d1fd5a2b24da06d29638ef938c9f26144c1835fabd1613a90379c9f428982`(W024와 같은 파일, 바꾸지 않았다) |
| 입력(읽기만) | 저장소 `deploy/models/final_out_R21_Oc5_S_r5.ts`(SHA256 `583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344`), `deploy/models/final_out_R19s_S_r4.ts`(`dda54ffa516d2b121661db08ce0bcdae666283a63b6d636c076adeea85a66455`). 연구실 `~/projects/final_k9map_runs/W024/out/`의 학생 `dW/ts/S_r3–8.ts`와 SAC 내보내기 `w024/sac/K*.ts`, `~/projects/final_k9map_runs/W024L/out/`의 학생 `dA/ts/S_r2–8.ts`·`dB/ts/S_r2–8.ts`. 있는 것만 쓰고, 쓴 파일의 SHA256을 `drivers.txt`에 적는다 |
| 조합 | 모터는 지금 차(`car`, 3.3m/s², 30A)만. 조건 A: 상한 8, 램프 12/9. 조건 B: 상한 8, 램프 4/7. 고른 모델만 추가로 상한 10 램프 12/9, 상한 8 램프 8/8, 상한 6 램프 12/9, 상한 6 램프 4/7 |
| 시드 | 선택 301965, 301966. 확인 301967, 301968. 2대 301943, 301944. 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 시작 뒤 75분(스크립트 자체 예산 60분, 남은 시간이 모자라면 뒤 단계를 건너뛴다). 예상 25–40분. 시작 전 대기는 최대 180분 |
| 자원 상한 | 시뮬 워커 4(`WK=4`). 학습 프로세스 없음. 새 폴더 ≤ 2GB |
| 결과 경로 | `~/projects/final_k9map_runs/W025/out/w025/`, 보고 `final_k9map/lab/reports/W025.md`, 사본 `final_k9map/lab/reports/W025_files/` |

## 배경

- W024·W024L 학생은 상한 10, 램프 12/9로 학습했다. 실차 노드는 상한 8까지만 받는다(`deploy/tools/final_profile.py`, 고정 파일). 가속·감속 제한은 0보다 큰 값이면 받는다.
- 학생 모델 파일(TorchScript)은 속도를 m/s로 직접 낸다(1.1–10으로 자름). 노드 상한이 8이면 8에서 잘린다. 그래서 등록만 하면 `--speed 8 --accel 12 --decel 9`나 기본 램프 4/7로 돌릴 수 있다.
- 이 조건에서 랩과 벽 여유가 어떻게 되는지 잰 적이 없다. 계획 계산으로는 상한 10 → 8에서 0.1–0.2초 느려진다. W023b에서 R19s는 램프 4/7(11.96초)이 가장 빠른 조합 8/6(11.71초)보다 0.25초 느렸다.
- 램프 12/9는 실차에서 달려 본 적이 없다. 11/10에 램프 제한 없이 달렸을 때 VESC 과전류 차단이 있었다. 그래서 램프 4/7(조건 B)도 같이 잰다.
- W024 `STUDENT outer` 결과(02:46): 상한 10에서 학생 `S3`–`S8`은 `car` 랩 10.02–10.21초지만 벽 여유 5cm를 넘지 못했다(`S3` 4.5cm, 12/12 완주). 상한 8에서는 굽이 진입 속도가 낮아 여유가 달라질 수 있다.

## 규칙(결과 전 고정, `mzK_w024.pick`을 `car` 한 모터로)

- **통과:** 맞춘 차량 3종(`FN`·`FE`·`FC`) × 벽 2종(밤 `x`, 저녁 `e`) × 시드 301965·301966 = 12회 모두 완주이고 최소 벽 여유가 5cm 이상이다. 랩은 차량 3종의 랩 중앙값 평균이다.
- **선택(조건 A와 B 따로):** 통과한 것 중 랩이 가장 빠른 것. 없으면 모두 완주한 것 중 여유가 가장 큰 것(`RELAXED`). 그것도 없으면 `none`.
- 이름이 `ref`로 시작하는 것(R21, R19s)은 비교 기준이며 고르지 않는다.
- 다른 노드 설정, 확인(새 시드와 벽 4종 `x`·`e`·`n`·`d`), 2대 주행은 보고만 하고 선택에 쓰지 않는다.
- 연구실은 `deploy/`를 바꾸지 않는다. 고른 모델은 `시뮬 전용, 실차 미검증`이다.

## 결과를 읽을 때의 전제(보고에 그대로 적는다)

| 결과 | 실차에서 필요한 것 |
|---|---|
| 조건 A(상한 8, 램프 12/9) | 모델 등록, `--speed 8 --accel 12 --decel 9`. 배포 코드 변경 없음 |
| 조건 B(상한 8, 램프 4/7) | 모델 등록, `--speed 8`. 배포 코드 변경 없음 |
| 상한 10 | 실차 노드 상한 약 8.3에 해당한다(아래 참고). 노드 상한 10의 근거가 아니다 |

- **03:3x 추가(시작 전 수정):** 패키지 차량 모델에 `v_max: 8.0`이 있어 시뮬의 지면 속도는 8.0m/s를 넘지 못한다(W024·W024L도 같다. `orders/W026_vmax_unlocked.md`). 노드 상한 8(지면 약 7.67m/s)의 결과인 조건 A·B에는 영향이 없다. "상한 10" 줄만 지면 8.0m/s에서 막힌 값이다.
- 시뮬에는 타이어 포화가 없다. 첫 굽이 벽 여유는 시뮬이 실차보다 10–20cm 크게 나온다. 실차 R21 상한 8은 같은 굽이에서 8번 중 5번 닿았다.
- 2대 주행은 맞춘 차량(C3·C4 자리에 FC·FE)과 노드 상한 8로 잰다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W025_cap8_eval.md | cut -c1-60
git merge-base --is-ancestor 64ffe065b87bb0fec0c6afacb603683e30ad21e3 HEAD && echo COMMIT_OK
git diff --quiet 64ffe065b87bb0fec0c6afacb603683e30ad21e3 HEAD -- final_k9map/tools/w025.sh final_k9map/overlay/files/src/f1tenth/mzK_w024.py && echo CODE_SAME
sha256sum final_k9map/tools/w025.sh final_k9map/overlay/files/src/f1tenth/mzK_w024.py final_k9map/deploy/models/final_out_R21_Oc5_S_r5.ts final_k9map/deploy/models/final_out_R19s_S_r4.ts
bash final_k9map/tools/host_guard.sh
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=memory.used,memory.total,temperature.gpu --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고 `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나오고, SHA256 네 개가 위 표와 같아야 한다.
- W024나 W024L이 아직 돌고 있어도 실행 폴더를 만들고 시작해도 된다. 스크립트가 `W024_END`와 `W024L_END`가 진행 파일에 나올 때까지 기다린 뒤 시뮬을 시작한다(기다리는 동안 CPU를 쓰지 않는다).

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W025 64ffe065b87bb0fec0c6afacb603683e30ad21e3 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **76**이어야 한다.

### 2. 환경 확인과 실행

```bash
export RUN=~/projects/final_k9map_runs/W025
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W025_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
W24_CAP=8 W24_RAMP=12,9 W24_ACT=car "$PY" mzK_w024.py check 2>&1 | tail -1 | tee "$RUN/logs/env_check.txt"
W24_CAP=8 W24_RAMP=4,7 W24_ACT=car "$PY" mzK_w024.py check 2>&1 | tail -1 | tee -a "$RUN/logs/env_check.txt"
nohup bash "$TOOLS/w025.sh" > "$RUN/logs/w025_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w025.pid"
```

- 환경 확인 두 줄이 아래와 같아야 한다(노트북에서 같은 코드로 확인, 주행 없음). 다르면 시작하지 않고 보고한다.

```text
W024_CHECK map FinalIsland_20261216_out cap 8 ramp 12/9 act car | guards left 0 | FN {"k": 1.09, "b": -0.0097, "Ku": 0.096, "s": 0.9588, "steer_delay": 1, "steer_tau": 0.04} loss None | walls d,e,n,x | LON {"acceleration": 3.3, "deceleration": 9.0, "delay": 0.04, "time_constant": 0.28} | draw acc 3.01-6.99 dec 7.50-9.50
W024_CHECK map FinalIsland_20261216_out cap 8 ramp 4/7 act car | guards left 0 | FN {"k": 1.09, "b": -0.0097, "Ku": 0.096, "s": 0.9588, "steer_delay": 1, "steer_tau": 0.04} loss None | walls d,e,n,x | LON {"acceleration": 3.3, "deceleration": 9.0, "delay": 0.04, "time_constant": 0.28} | draw acc 3.01-6.99 dec 7.50-9.50
```

- W024L의 실행 폴더나 진행 파일 경로가 `~/projects/final_k9map_runs/W024L`, `lab/reports/W024L_files/w024l_progress.txt`와 다르면 `export PL=<실행 폴더>`, `export LR=<lab/reports 경로>`를 주고 시작한다.
- 진행은 `W025_files/w025_progress.txt`에서 본다. 줄 순서: `waiting` → `W025 start` → `DRIVERS` → `COND A` → `COND B` → `OTHER` 네 줄 → `CONFIRM` → `TWO` → `W025_END`.
- **중간 push(경기가 12/17 오전이다):** `COND A`, `COND B`, `W025_END` 줄이 나올 때마다 `W025_files/`를 바로 커밋·push한다. 보고서 글은 `W025_END` 뒤에 쓴다.
- W024L이 취소돼 `W024L_END`가 나오지 않게 됐으면 `export SKIP_W024L=1`을 주고 시작한다(W024 모델만 잰다).
- `DRIVERS` 줄에 W024L 학생(`A2`… `B8`)이 하나도 없으면 그대로 두고 보고에 적는다(W024 학생만으로 끝난다).
- `W025_END STOP …`이면 표시된 파일의 오류를 보고에 그대로 넣고 바로 push한다. 같은 ID로 다시 실행하지 않는다.

## 통과 기준

- `w025_progress.txt`가 `W025_END`로 끝난다(`STOP`이 아닌 줄).
- `pick_A.txt`와 `pick_B.txt`가 있고 `refR21`, `refR19s`의 랩이 들어 있다. `run_A.txt`와 `run_B.txt`의 오류가 0이다.
- `MANIFEST_OK`(작업 뒤 `cd "$RUN/pkg/k9_knowhow_pkg" && sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK`).

## 중단 기준

- 호스트 불일치, SHA256 불일치, 기대 출력 불일치, 메모리 부족(OOM), 디스크 여유 20GB 미만, 시작 뒤 75분 초과.
- 사용자가 연구실에 다른 작업을 직접 지시하면 이 작업을 PID 파일(`logs/w025.pid`)로 끝내고 그때까지의 결과를 보고한다.
- 이 작업이 만든 프로세스만 끝낸다. 중단하면 그때까지의 `W025_files/`를 push하고 보고한다. 다시 시작하지 않는다.

## 보고

`final_k9map/lab/reports/W025.md`에 AGENTS.md 8절 항목(`ps`는 `comm`만)과 함께 다음을 넣는다. 해석은 노트북이 한다.

- `env_check.txt`, `w025_progress.txt`, `drivers.txt` 전문
- `pick_A.txt`, `pick_B.txt` 전문, `pick_X*.txt`, `pick_CA.txt`, `pick_CB.txt`, `two_A.txt`, `two_B.txt`(없는 것은 없다고 적는다)
- 고른 모델 파일 이름과 SHA256(`W025_files/models/SHA256SUMS`)
