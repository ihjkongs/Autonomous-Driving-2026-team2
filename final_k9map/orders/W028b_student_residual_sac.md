# W028b — 빠른 학생(A8·B2·S3) 위에 잔차 SAC 얹기(W028 대체)

| 항목 | 값 |
|---|---|
| 작업 ID | W028b(W028을 시작 전에 대체한다) |
| 상태 | 승인(사용자 12/17 03:5x: "일단 다 해봐 s3 랑 k0019이거 섞은것도 해본다고 했던거같은데 그게 27dlsrk?", 04:1x: "푸는거까지 다 봐야지. 나 이제 자리 비울거야 8시까지. 알아서자동으로 잘 돌아가게 해줘." 루프 지시: "다음 지시서의 입력이나 기준을 바꿔야 하면 아직 시작하지 않은 지시서만 고쳐서 push하고, 실행 중인 지시서는 바꾸지 마." **W028을 이 지시서로 바꾼 것, 기반 모델에 A8·B2를 넣은 것, 학습 순서, 아직 시작하지 않고 대기만 하는 W028 스크립트를 끝내 달라는 것은 노트북 Claude의 판단이다.** 사용자가 연구실에 다른 작업을 직접 지시하면 그 작업이 먼저다) |
| 작성 | 노트북 Claude, 2026-12-17 04:41 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W024에서 R21을 1.14초 줄인 잔차 SAC(`K0019m`)를 W024·W024L의 빠른 학생 위에 얹어, 더 빠르면서 벽 여유 기준을 넘고 다른 차와도 깨끗한 모델이 나오는지 본다. 실차 후보를 정하는 작업이 아니다. 등록과 실차 시험은 사용자가 따로 승인한다 |
| 코드 버전 | 커밋 **`ad068666f6b93a2cc741b07968099a78917719b4`**(`overlay_added` 79). `tools/w028b.sh` SHA256 `1184201f670f023777721c48d93ef92796a21df5eaf9aaed70ddb0a0176f4352`, `overlay/files/src/f1tenth/mzK_w028b.py` SHA256 `439a2df8076c62ceb02fdc35d548b73dbb23bb6c9b847c874d6df731eee8a129`(새 파일), `mzK_w028.py` SHA256 `fa1fc3e80a872fc7b9a4fff5ca63386fdea228213eb03e1d25ef6f591db25270`(그대로), `mzK_w026.py` SHA256 `bec4231b4aa2e4289bd9fad66b0c0afa2024e17776dcd889ee7d52daaa1c0bde`(그대로), `mzK_w024.py` SHA256 `3b7d1fd5a2b24da06d29638ef938c9f26144c1835fabd1613a90379c9f428982`(그대로) |
| 입력(읽기만) | 저장소 `lab/reports/W024L_files/models/w024l_out_30A_A8_sim_only.ts`(A8, SHA256 `c20313727372f25384b56bfb3069ec1243aef15e947ebfe1fb7e33902be7e7fd`). W024L 실행 폴더의 B2 `out/dagger/dB/ts/S_r2.ts`(`ee1cd36215af903359b54ca8a3c393b6532ba92693d2d0f75e61741936f1b146`). W024 실행 폴더의 S3 `out/dagger/dW/ts/S_r3.ts`(`676b0a307fbadfec13c28cc7b58d7690b838327d99bb1893188482b30b3f4ce9`). 저장소 `lab/reports/W024_files/models/w024_out_sac_K0019m.ts`(`d5fa9bce0593e56a0a9fde3eb5401daf0a237f2c8f726946111fd345022a84a8`), `deploy/models/final_out_R21_Oc5_S_r5.ts`(`583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344`). 패키지의 SAC 설정 틀 `.local/hj/disposable/261207/99d/sac/A7/cfg.json`(W024와 같다) |
| 조합 | 모터는 지금 차(`car`, 30A)만. 학습은 노드 상한 10, 램프 12/9(W024와 같다). 학습 셋: `Q` = A8 + 속도 더하기 +0.5m/s, `R` = B2 + 속도 더하기 +0.5m/s, `P` = S3 + W024의 SAC 그대로(+2m/s). 평가는 상한 10(램프 12/9), 상한 8(램프 12/9, 4/7), 2대 주행 상한 8, 마지막으로 시뮬의 8m/s 제한을 푼 상태에서 상한 8과 8.9 |
| 시드 | SAC 학습 301700–301939(W024와 같다). 혼자 주행: 상한 10은 301975, 301976, 상한 8은 301977, 301978. 2대 301943, 301944(W024·W024L·W025·W027과 같다). 8m/s 제한을 푼 단계는 301981, 301982(W029와 같다). 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 시작 뒤 135분(스크립트 자체 예산 125분)과 08:00 KST(`END_AT`) 중 먼저 오는 쪽. 예상 90–95분(SAC 20분 × 3, 평가 30분). 시작 전 대기는 최대 360분 |
| 자원 상한 | 학습 프로세스 1개(SAC 워커 3, GPU는 프로세스당 2GB 이하로 제한됨: `gpu_frac` 0.25). 평가는 시뮬 워커 4(`WK=4`). 새 폴더 ≤ 4GB |
| 결과 경로 | `~/projects/final_k9map_runs/W028b/out/w028b/`, 보고 `final_k9map/lab/reports/W028b.md`, 사본 `final_k9map/lab/reports/W028b_files/` |

## 배경

- W028(04:08 작성)은 S3 위에만 SAC를 얹고 벽 2종으로 평가하는 계획이었다. 그 뒤에 나온 W024L 결과(04:22)로 기반과 평가를 바꾼다:

| 모델 | 상한 10 랩(벽 2종 12회) | 최소 벽 여유 | 벽 4종 24회 확인 | 2대 주행 미완주(상한 8) |
|---|---|---|---|---|
| `S3`(W024 학생) | 10.16초 | 4.5cm | **15/24 완주**(벽 `n` 3/6, `d` 0/6) | 재지 않음 |
| `A8`(S3에서 30A로 이어 학습, 교사 `Ta01`) | 10.20초 | 7.4cm | **24/24, 6.7cm** | 12/60(R21 12/60) |
| `B2`(같은 학습의 다른 가지, 교사 `Ta02`) | **9.93초** | 3.2cm(기준 5cm 미달) | 재지 않음 | 재지 않음 |
| `K0019m`(R21 + 잔차 SAC) | 10.29초 | 9.5cm | 재지 않음 | 41/60 |
| R21 | 11.43초 | 10.3cm | 24/24, 10.5cm | 12/60 |

- S3는 벽 2종에서는 버티지만 벽 4종에서는 버티지 못한다. 그래서 평가를 벽 4종으로 바꾼다.
- A8은 버티고 다른 차와도 R21만큼 깨끗하다. 지금 가장 쓸 만한 기반이다.
- B2는 10초 아래로 나온 유일한 모델이지만 벽 여유가 1.8cm 모자라다. 잔차 SAC의 보상은 벽 여유가 10cm 아래로 내려가면 깎는다(R21 위에서 9cm대를 지켰다). 그래서 B2 위에 얹으면 속도는 지키고 여유만 키울 수 있다고 본다. 재 본 적은 없다.
- `K0019m`은 다른 차와 60번 중 41번 닿았다. 모두 앞차 접촉이고 닿을 때 속도는 중앙값 2.0m/s였다(R21의 12번은 0.21–0.55m/s). SAC 환경에는 다른 차가 없고 잔차는 기반 모델의 속도에 최대 +2m/s를 더한다. 앞차 때문에 기반 모델이 줄인 속도에도 더한 것으로 본다(추정). A8과 B2는 이미 빨라 더할 곳이 적으므로 +0.5m/s로 줄인다.
- 30A 조건만 쓴다(사용자 12/17 02:47 "전류 상한은 풀지마.").
- 노트북에서 확인한 것(주행 없이): A8 파일이 SAC 기반으로 읽히고, 잔차 0일 때 A8 자신의 출력과 차이가 0이다. `mzK_w028b.py`의 `check`, 교사·속도 계획 만들기, 설정 만들기(`Q`: `+0.5/-1.5`). 스크립트 흐름은 가짜 도구로 시험했다. SAC 학습 자체는 노트북에서 돌리지 않았다(W024가 R21 위에서 돌린 경로와 같다).

## 규칙(결과 전 고정)

- 학습 순서와 설정(각 20분, `SACH` 0.34시간, 체크포인트 400초마다):

| 이름 | 기반 | 교사(시작 속도·시범 주행용) | 속도 더하기 / 빼기 | 조향 더하기 |
|---|---|---|---|---|
| `Q` | A8 | `Ta01` | +0.5 / −1.5m/s | ±0.12rad |
| `R` | B2 | `Ta02` | +0.5 / −1.5m/s | ±0.12rad |
| `P` | S3(사용자가 말한 조합) | `Ta02` | +2 / −1.5m/s(W024와 같다) | ±0.12rad |

- 시간이 모자라면 뒤의 학습부터 뺀다(학습 뒤에 평가 25분이 남아야 시작한다). `P`가 마지막인 이유: S3가 벽 4종에서 버티지 못했고 A8이 S3를 이어 학습한 모델이기 때문이다.
- 모델 이름은 학습 이름 + 분이다: `Q06`·`Q13`·`Q20`·`Qlast`, `R06`·…, `P06`·….
- **혼자 통과(`pass`):** 차량 3종(FN·FE·FC) × 벽 4종(`x`, `e`, `n`, `d`) × 시드 2 = 24회 모두 완주하고 최소 벽 여유 5cm 이상.
- **혼자 선택(`SCHOICE`):** 통과한 것 중 랩이 가장 빠른 것. 없으면 모두 완주한 것 중 여유가 가장 큰 것(`RELAXED`), 그것도 없으면 `none`. 이름이 `ref`로 시작하는 것(`refS3`, `refA8`, `refB2`, `refK19`, `refR21`)은 기준이며 고르지 않는다. 조건마다 따로 고른다: 상한 10 램프 12/9(`pick_c10.txt`), 상한 8 램프 12/9(`pick_c8a.txt`), 상한 8 램프 4/7(`pick_c8b.txt`).
- 상한 8 평가 대상: 상한 10 결과에서 학습마다 2개(통과한 것 먼저, 그다음 랩 순서)와 기준 다섯.
- **2대 주행:** 상한 8, 벽 `e`, W024와 같은 세트(모델마다 60회). 대상은 상한 8에서 혼자 통과한 것 중 학습마다 가장 빠른 1개와 R21. A8은 같은 세트·시드의 W024L 결과(12/60)와 비교한다.
- **다른 차와 깨끗함(`OK`):** 완주하지 못한 횟수가 같은 조건의 R21 이하다. **선택(`TWOCHOICE`):** `OK`인 것 중 혼자 달린 랩이 가장 빠른 것. 없으면 `none`.
- **8m/s 제한을 푼 단계:** 위 선택들과 학습마다 상한 8에서 가장 좋은 1개를, 차량 모델 속도 제한 12m/s에서 상한 8과 8.9로 달린다(램프 12/9, 벽 4종 24회, `refA8`·`refR21` 포함). W029와 같은 벽·시드라 그대로 비교한다.
- **A8보다 낫다고 보는 기준(노트북이 실차 시험 후보로 제안할지 정할 때 쓴다):** 상한 8에서 두 램프 모두 혼자 통과하고, 같은 조건의 `refA8`보다 0.05초 이상 빠르고, 2대 주행이 `OK`다. 하나라도 빠지면 A8을 그대로 둔다.
- 연구실은 `deploy/`를 바꾸지 않는다. 나온 모델은 모두 `시뮬 전용, 실차 미검증`이다.

## 결과를 읽을 때의 전제(보고에 그대로 적는다)

- 앞의 세 단계(상한 10, 상한 8, 2대 주행)는 시뮬 차량 모델의 지면 속도가 8.0m/s에서 잘린다(W024와 같다). 마지막 단계만 12m/s다.
- 실차에 필요한 것: 모델 등록. 상한 8 이하에서는 배포 코드 변경이 없다(모델 최대 속도 10, 노드가 상한으로 자른다). 램프 12/9 조건은 `--accel 12 --decel 9`가 필요하고 실차에서 달려 본 적이 없다. 상한 8.9는 실행 도구 변경이 따로 필요하다.
- 시뮬에는 타이어 포화가 없고, 첫 굽이 벽 여유는 시뮬이 실차보다 10–20cm 크게 나온다.
- SAC 학습 환경에는 다른 차가 없다. 2대 주행 결과가 `NO`인 모델은 다른 차가 있는 경기에 쓸 수 없다.
- 2대 주행 시뮬에는 노드의 근접 정지(전방 50°)가 들어 있다.

## 실행 순서

- `orders/W030_car_candidates.md`(04:4x 추가)가 W029 앞에 W030을 넣는다: W027 → W030 → W029 → W028b. 이 작업은 바꿀 것이 없다(W029의 `END` 줄을 기다린다).
- W024L → W025 → W026 → W027 → W029 → **W028b** 순서다. 스크립트가 앞 다섯 작업의 `END` 줄을 스스로 기다리므로 지금 띄워도 된다(기다리는 동안 CPU를 쓰지 않는다). W029를 먼저 띄운다.
- W029가 먼저인 이유: 평가만 15–20분이고 08:00 전에 답이 있어야 한다.
- 앞의 작업 중 하나가 `END` 줄 없이 죽었으면 그 작업을 빼고 기다리게 할 수 있다: 띄울 때 `export SKIP="W029"`처럼 주거나, 이미 떠 있으면 `touch "$RUN/logs/GO"`로 대기를 끝낸다. 다른 학습·시뮬이 돌고 있지 않을 때만 쓴다.

## 실행 명령

### 0-a. 대기 중인 W028 정리(W029와 이 작업을 띄우기 전에)

W028은 `폐기`로 바꿨다. 연구실이 04:24에 띄운 W028 스크립트는 앞 작업을 기다리며 자고 있을 뿐, 시뮬도 학습도 시작하지 않았다. 그대로 두면 W027이 끝날 때 W029와 동시에 시작한다.

```bash
P=~/projects/final_k9map_runs/W028/logs/w028.pid
F=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W028_files/w028_progress.txt
grep -c "W028 start" "$F"
ps -o pid,etime,comm -p "$(cat "$P")"
```

- **`W028 start`가 0줄이고 그 PID가 `bash`로 살아 있으면** 아래로 끝낸다. `ps`에 아무 줄도 없어야 한다.

```bash
kill "$(cat "$P")"
sleep 25
ps -o pid,etime,comm -p "$(cat "$P")"
echo "$(date '+%F %T') W028 ended before its start: replaced by W028b (order status 폐기)" >> "$F"
```

- **`W028 start`가 이미 있으면** W028을 끝내지 않는다. 그대로 끝까지 돌리고, W029와 W028b를 띄울 때 둘 다 아래 줄을 먼저 준다(W028이 끝난 뒤에 돌게 된다).

```bash
export AHEAD="W024L W025 W026 W027 W028"
```

  W028b에는 `export AHEAD="W024L W025 W026 W027 W028 W029"`를 준다.

- 어느 쪽이었는지 `lab/STATE.md`와 보고에 적는다.

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W028b_student_residual_sac.md | cut -c1-60
git merge-base --is-ancestor ad068666f6b93a2cc741b07968099a78917719b4 HEAD && echo COMMIT_OK
git diff --quiet ad068666f6b93a2cc741b07968099a78917719b4 HEAD -- final_k9map/tools/w028b.sh final_k9map/overlay/files/src/f1tenth/mzK_w028b.py final_k9map/overlay/files/src/f1tenth/mzK_w028.py final_k9map/overlay/files/src/f1tenth/mzK_w026.py final_k9map/overlay/files/src/f1tenth/mzK_w024.py && echo CODE_SAME
sha256sum final_k9map/tools/w028b.sh final_k9map/overlay/files/src/f1tenth/mzK_w028b.py final_k9map/overlay/files/src/f1tenth/mzK_w028.py final_k9map/overlay/files/src/f1tenth/mzK_w026.py final_k9map/overlay/files/src/f1tenth/mzK_w024.py final_k9map/deploy/models/final_out_R21_Oc5_S_r5.ts final_k9map/lab/reports/W024_files/models/w024_out_sac_K0019m.ts final_k9map/lab/reports/W024L_files/models/w024l_out_30A_A8_sim_only.ts
sha256sum "$(find ~/projects/final_k9map_runs/W024/out -path '*/dW/ts/S_r3.ts' | sort | head -1)" "$(find ~/projects/final_k9map_runs/W024L/out -path '*/dB/ts/S_r2.ts' | sort | head -1)"
bash final_k9map/tools/host_guard.sh
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=memory.used,memory.total,temperature.gpu --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고 `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나오고, SHA256 열 개가 위 표와 같아야 한다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W028b ad068666f6b93a2cc741b07968099a78917719b4 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **79**여야 한다.

### 2. 환경 확인과 실행

```bash
export RUN=~/projects/final_k9map_runs/W028b
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W028b_files
export PY=$HOME/venv/final/bin/python
export WK=4
export END_AT=$(date -d '2026-12-17 08:00' +%s)
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
W24_CAP=10 W24_RAMP=12,9 W24_ACT=car "$PY" mzK_w028b.py check 2>&1 | tail -2 | tee "$RUN/logs/env_check.txt"
nohup bash "$TOOLS/w028b.sh" > "$RUN/logs/w028b_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w028b.pid"
```

- 환경 확인 두 줄이 아래와 같아야 한다(W028과 같은 줄이다). 다르면 시작하지 않고 보고한다. 둘째 줄의 `3.00-3.60`은 난수 구현에 따라 끝자리가 0.01 다를 수 있다. `all below 3.61 = True`, `plants FC,FE,FN`, `cap 10 ramp 12/9`는 같아야 한다.

```text
W024_CHECK map FinalIsland_20261216_out cap 10 ramp 12/9 act car | guards left 0 | FN {"k": 1.09, "b": -0.0097, "Ku": 0.096, "s": 0.9588, "steer_delay": 1, "steer_tau": 0.04} loss None | walls d,e,n,x | LON {"acceleration": 3.3, "deceleration": 9.0, "delay": 0.04, "time_constant": 0.28} | draw acc 3.01-3.60 dec 7.50-9.50
W028_CHECK SAC episodes: motor acceleration 3.00-3.60 m/s2 in 400 draws (car only: all below 3.61 = True) | plants FC,FE,FN | cap 10 ramp 12/9
```

- `END_AT`은 08:00 KST다. 남은 시간이 모자라면 스크립트가 뒤 학습과 뒤 평가 단계를 스스로 뺀다. 날짜가 바뀌었거나 08:00이 이미 지났으면 `END_AT`을 주지 않는다.
- `lab/reports` 경로나 W024·W024L 실행 폴더가 다르면 `export LR=…`, `export P4=…`, `export PL=…`를 준다.
- 진행은 `W028b_files/w028b_progress.txt`에서 본다. 줄 순서: `waiting` → `W028b start` → `SAC Q start`·`end`·`exported` → `SAC R …` → `SAC P …` → `ALONE limit 10` → `ALONE limit 8 ramp 12/9` → `ALONE limit 8 ramp 4/7` → `TWO limit 8 ramp 12/9` → `TWO limit 8 ramp 4/7` → `NO 8 M/S LIMIT` → `W028b_END`. 시간이 모자라 빠진 단계는 `skipped`로 남는다.
- 학습 설정은 `sac_setup.txt`의 `W028_CFG` 줄에 남는다. `Q`와 `R`은 `speed +0.5/-1.5`, `P`는 `speed +2/-1.5`여야 한다.
- **중간 push(경기가 12/17 오전이다):** `SAC Q exported`, `ALONE limit 10`, `ALONE limit 8 ramp 12/9`, `TWO limit 8 ramp 12/9`, `W028b_END` 줄이 나올 때마다 `W028b_files/`를 바로 커밋·push한다.
- `W028b_END STOP …`이면 표시된 내용을 보고에 그대로 넣고 바로 push한다. 같은 ID로 다시 실행하지 않는다.

## 통과 기준

- `w028b_progress.txt`가 `W028b_END`로 끝난다(`STOP`이 아닌 줄).
- `SAC Q exported`의 모델 수가 1 이상이다(`R`과 `P`는 시간이 모자라면 `skipped`가 될 수 있다).
- `pick_c10.txt`에 기준 다섯 줄(`refS3`, `refA8`, `refB2`, `refK19`, `refR21`)이 있다. `pick2_c8a.txt`가 있으면 `refR21` 줄이 들어 있다.
- `run_*.txt`의 오류 수가 0이다.
- `MANIFEST_OK`(작업 뒤 `cd "$RUN/pkg/k9_knowhow_pkg" && sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK`).

## 중단 기준

- 호스트 불일치, SHA256 불일치, 기대 출력 불일치, 메모리 부족(OOM), 디스크 여유 20GB 미만, GPU 메모리가 이 작업 프로세스에서 2.5GB 초과, 시작 뒤 135분 초과.
- 사용자가 연구실에 다른 작업을 직접 지시하면 이 작업을 PID 파일(`logs/w028b.pid`)로 끝내고 그때까지의 결과를 보고한다.
- 이 작업이 만든 프로세스만 끝낸다. 중단하면 그때까지의 `W028b_files/`를 push하고 보고한다. 다시 시작하지 않는다.

## 보고

`final_k9map/lab/reports/W028b.md`에 AGENTS.md 8절 항목(`ps`는 `comm`만)과 함께 다음을 넣는다. 해석은 노트북이 한다.

- `0-a`에서 W028을 어떻게 했는지(끝냄 / 이미 시작해서 둠)
- `env_check.txt`, `w028b_progress.txt`, `sac_setup.txt` 전문
- `sac_curve_Q.txt`, `sac_curve_R.txt`, `sac_curve_P.txt`(학습 중 통계), 학습이 실패했으면 `sac_tail_*.txt`
- `pick_c10.txt`, `pick_c8a.txt`, `pick_c8b.txt`, `pick2_c8a.txt`, `pick2_c8b.txt`, `pick_u8.txt`, `pick_u89.txt` 전문(없는 것은 없다고 적는다), `run_*.txt`의 오류 수
- `drivers.txt`(모델 이름, SHA256, 경로, 기반)와 저장소에 복사한 모델(`W028b_files/models/SHA256SUMS`)
- 학습 중 GPU 메모리(`sac_curve_*.txt`의 `gpu_mb` 최댓값)
