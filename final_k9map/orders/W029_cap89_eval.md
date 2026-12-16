# W029 — 노드 상한 8과 8.9 비교(시뮬의 8m/s 제한을 푼 상태, 평가만)

| 항목 | 값 |
|---|---|
| 작업 ID | W029 |
| 상태 | 승인(사용자 12/17 04:1x: "푸는거까지 다 봐야지. 나 이제 자리 비울거야 8시까지. 알아서자동으로 잘 돌아가게 해줘." 이 말을 **속도 상한을 푼 결과까지 08:00 전에 보겠다**는 뜻으로 읽고 평가 지시서를 낸 것은 노트북 Claude의 판단이다. 학습은 없다. 사용자가 연구실에 다른 작업을 직접 지시하면 그 작업이 먼저다) |
| 작성 | 노트북 Claude, 2026-12-17 04:41 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 실차의 속도 명령은 두 곳에서 잘린다: 실행 도구가 상한 8까지만 받고, VESC 드라이버 설정이 8.955m/s에서 자른다. 실행 도구 한 줄을 고치면 상한 8.9까지 쓸 수 있다. 그 변경이 랩타임을 얼마나 줄이는지를 빠른 모델들로 잰다. 배포 코드는 바꾸지 않는다. 변경은 사용자가 결과를 보고 따로 승인한다 |
| 코드 버전 | 커밋 **`ad068666f6b93a2cc741b07968099a78917719b4`**(`overlay_added` 79). `tools/w029.sh` SHA256 `270e38ea42d6bdfaa1115dc06a26f97537ee37ea1bd43468e4ed25f92fa4413a`, `overlay/files/src/f1tenth/mzK_w026.py` SHA256 `bec4231b4aa2e4289bd9fad66b0c0afa2024e17776dcd889ee7d52daaa1c0bde`(그대로), `overlay/files/src/f1tenth/mzK_w024.py` SHA256 `3b7d1fd5a2b24da06d29638ef938c9f26144c1835fabd1613a90379c9f428982`(그대로) |
| 입력(읽기만) | `lab/reports/W025_files/pick_A.txt`, `drivers.txt`(모델 경로와 SHA256). W026 실행 폴더의 학생 `out/dagger/dU/ts/S_r*.ts`. 저장소 `lab/reports/W024L_files/models/w024l_out_30A_A8_sim_only.ts`(`c20313727372f25384b56bfb3069ec1243aef15e947ebfe1fb7e33902be7e7fd`), `lab/reports/W024_files/models/w024_out_sac_K0019m.ts`(`d5fa9bce0593e56a0a9fde3eb5401daf0a237f2c8f726946111fd345022a84a8`), `deploy/models/final_out_R21_Oc5_S_r5.ts`(`583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344`) |
| 조합 | 모터는 지금 차(`car`, 30A)만. 시뮬 차량 모델의 속도 제한은 12m/s(`W26_VMAX=12`, W026과 같다). 노드 상한 8과 8.9 × 램프 12/9(벽 4종)와 4/7(벽 2종) |
| 시드 | 301981, 301982(새 시드). 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 시작 뒤 50분(스크립트 자체 예산 45분). 예상 15–20분. 시작 전 대기는 최대 360분 |
| 자원 상한 | 학습 없음, GPU는 추론만. 시뮬 워커 4(`WK=4`). 새 폴더 ≤ 1GB |
| 결과 경로 | `~/projects/final_k9map_runs/W029/out/w029/`, 보고 `final_k9map/lab/reports/W029.md`, 사본 `final_k9map/lab/reports/W029_files/` |

## 배경

- 실차에서 속도 명령이 잘리는 곳(노트북이 코드로 확인):

| 곳 | 지금 값 | 바꾸려면 |
|---|---|---|
| 실행 도구 `deploy/tools/final_profile.py`의 `checked_cap` | 상한 1.1–8만 받는다 | 한 줄 수정(제안 `review/cap_unlock/cap89.patch`, 적용 안 함) |
| VESC 드라이버 설정 `speed_max` | 30000 ERPM = 명령 8.955m/s | VESC 설정 변경. 이 지시서는 다루지 않는다 |

- 지면 속도는 명령의 약 0.96배다. 상한 8이면 7.67m/s, 상한 8.9면 8.54m/s다.
- W024·W024L·W025의 시뮬은 차량 모델이 지면 8.0m/s에서 잘랐다. 상한 8 평가에는 영향이 없지만(7.67m/s) 상한 8.9를 재려면 이 제한을 풀어야 한다. `mzK_w026.py`가 메모리에서만 12m/s로 올린다(패키지 파일은 그대로).
- 계획 계산으로는 상한을 8에서 10으로 올려도 0.1초쯤 준다(30A 모터라 직선에서 가속이 3.3m/s²에 묶인다). 주행 시뮬로 잰 적은 없다.
- W025 조건 A(상한 8, 램프 12/9, 벽 2종, 04:27): 통과한 것 중 빠른 순서로 `B4` 10.23초, `B8`·`B6` 10.27초, `B5`·`A5` 10.29초, `B7`·`A8` 10.30초. R21은 11.43초.
- W024L 확인(상한 10, 벽 4종 24회): `A8` 24/24 완주, 최소 여유 6.7cm. `S3`는 15/24.

## 규칙(결과 전 고정)

- 모델: W025 `pick_A.txt`에서 통과한 것 중 빠른 순서로 5개(`NTOP`), `A8`(W024L의 선택, 위 5개에 없어도 넣는다), W026 학생 전부(`U2`, `U3`, …), 기준 `refR21`·`refK19`.
- **통과(`pass`):** 모두 완주하고 최소 벽 여유 5cm 이상. 램프 12/9는 차량 3종(FN·FE·FC) × 벽 4종(`x`, `e`, `n`, `d`) × 시드 2 = 24회, 램프 4/7은 벽 2종(`x`, `e`) 12회.
- **선택(`UNLOCKCHOICE`):** 램프마다 상한 8.9에서 통과한 것 중 랩이 가장 빠른 것. 이름이 `ref`로 시작하는 것은 고르지 않는다.
- **상한을 풀 값이 있다고 보는 기준:** 같은 램프에서 `UNLOCKCHOICE`의 랩이 상한 8에서 통과한 가장 빠른 랩보다 **0.10초 이상** 빠르다. 그보다 작으면 경기 날 아침에 배포 코드를 바꿀 이유가 못 된다고 본다.
- 점검: R21은 최대 출력이 8인 모델이라 상한 8과 8.9의 랩이 같아야 한다(±0.02초). 다르면 보고에 적는다.
- 연구실은 `deploy/`를 바꾸지 않는다. 나온 결과는 모두 `시뮬 전용, 실차 미검증`이다.

## 결과를 읽을 때의 전제(보고에 그대로 적는다)

- 실차는 명령 8m/s를 넘겨 달려 본 적이 없다. VESC 펌웨어가 따로 ERPM을 제한하는지 모른다.
- 시뮬에는 타이어 포화가 없고, 첫 굽이 벽 여유는 시뮬이 실차보다 10–20cm 크게 나온다.
- 상한 8.9 결과를 실차에 쓰려면 실행 도구 변경(사용자 승인), 모델 등록(사용자 승인), 실차 단계 시험(6 → 8 → 8.9)이 필요하다.
- 혼자 주행만 본다. 다른 차와의 주행은 W027과 W028b가 상한 8에서 본다.

## 실행 순서

- **`orders/W030_car_candidates.md`(04:4x 추가)의 "실행 순서"가 아래보다 우선한다: W027 → W030 → W029 → W028b. W029는 `export AHEAD="W024L W025 W026 W027 W030"`을 주고 띄운다.**
- W024L → W025 → W026 → W027 → **W029** → W028b 순서다. 스크립트가 앞 네 작업의 `END` 줄을 스스로 기다리므로 지금 띄워도 된다(기다리는 동안 CPU를 쓰지 않는다).
- **띄우기 전에 W028b 지시서의 `0-a`(대기 중인 W028 정리)를 먼저 한다.** W028이 이미 시작했으면 끝내지 말고 이 작업을 `export AHEAD="W024L W025 W026 W027 W028"`로 띄운다.
- W028b보다 먼저 도는 이유: 평가만 15–20분이고, 사용자가 돌아오는 08:00 전에 답이 있어야 하는 항목이다. W028b는 이 작업의 `W029_END` 줄을 기다린다.
- 앞의 작업 중 하나가 `END` 줄 없이 죽었으면 그 작업을 빼고 기다리게 할 수 있다: 띄울 때 `export SKIP="W027"`처럼 주거나, 이미 떠 있으면 `touch "$RUN/logs/GO"`로 대기를 끝낸다. 다른 학습·시뮬이 돌고 있지 않을 때만 쓴다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W029_cap89_eval.md | cut -c1-60
git merge-base --is-ancestor ad068666f6b93a2cc741b07968099a78917719b4 HEAD && echo COMMIT_OK
git diff --quiet ad068666f6b93a2cc741b07968099a78917719b4 HEAD -- final_k9map/tools/w029.sh final_k9map/overlay/files/src/f1tenth/mzK_w026.py final_k9map/overlay/files/src/f1tenth/mzK_w024.py && echo CODE_SAME
sha256sum final_k9map/tools/w029.sh final_k9map/overlay/files/src/f1tenth/mzK_w026.py final_k9map/overlay/files/src/f1tenth/mzK_w024.py final_k9map/deploy/models/final_out_R21_Oc5_S_r5.ts final_k9map/lab/reports/W024_files/models/w024_out_sac_K0019m.ts final_k9map/lab/reports/W024L_files/models/w024l_out_30A_A8_sim_only.ts
bash final_k9map/tools/host_guard.sh
uptime
free -h
df -h ~ /mnt/c
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고 `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나오고, SHA256 여섯 개가 위 표와 같아야 한다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W029 ad068666f6b93a2cc741b07968099a78917719b4 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **79**여야 한다.

### 2. 환경 확인과 실행

```bash
export RUN=~/projects/final_k9map_runs/W029
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W029_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
W26_VMAX=12 W24_CAP=8.9 W24_RAMP=12,9 W24_ACT=car "$PY" mzK_w026.py check 2>&1 | tail -2 | tee "$RUN/logs/env_check.txt"
nohup bash "$TOOLS/w029.sh" > "$RUN/logs/w029_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w029.pid"
```

- 환경 확인 두 줄이 아래와 같아야 한다. 다르면 시작하지 않고 보고한다. 첫 줄 끝의 `draw acc 3.01-6.99`는 난수 구현에 따라 끝자리가 0.01 다를 수 있다(이 작업은 그 값을 쓰지 않는다). `cap 8.9 ramp 12/9 act car`, `v_max 12 (package 8)`, `3.00 (package 0.00)`은 같아야 한다.

```text
W024_CHECK map FinalIsland_20261216_out cap 8.9 ramp 12/9 act car | guards left 0 | FN {"k": 1.09, "b": -0.0097, "Ku": 0.096, "s": 0.9588, "steer_delay": 1, "steer_tau": 0.04} loss None | walls d,e,n,x | LON {"acceleration": 3.3, "deceleration": 9.0, "delay": 0.04, "time_constant": 0.28} | draw acc 3.01-6.99 dec 7.50-9.50
W026_CHECK v_max 12 (package 8) | allowed acceleration at 8.5 m/s for a request of 3: 3.00 (package 0.00) | cap 8.9
```

- `lab/reports` 경로나 W026 실행 폴더가 다르면 `export LR=…`, `export P6=…`를 준다.
- 진행은 `W029_files/w029_progress.txt`에서 본다. 줄 순서: `waiting` → `W029 start` → `DRIVERS` → `ALONE limit 8 ramp 12/9` → `ALONE limit 8.9 ramp 12/9` → `ALONE limit 8 ramp 4/7` → `ALONE limit 8.9 ramp 4/7` → `GAIN` → `W029_END`.
- `DRIVERS` 줄에 `left out`이 붙은 모델은 파일이 없거나 SHA256이 달라 뺀 것이다. 그대로 진행하고 보고에 적는다. W026이 학생을 만들지 못했으면 `U` 모델 없이 돈다.
- **중간 push(경기가 12/17 오전이다):** `ALONE limit 8.9 ramp 12/9` 줄과 `W029_END` 줄이 나올 때마다 `W029_files/`를 바로 커밋·push한다.
- `W029_END STOP …`이면 표시된 내용을 보고에 그대로 넣고 바로 push한다. 같은 ID로 다시 실행하지 않는다.

## 통과 기준

- `w029_progress.txt`가 `W029_END`로 끝난다(`STOP`이 아닌 줄).
- `gain.txt`에 `UNLOCKCHOICE ramp 12/9` 줄이 있고 `refR21` 줄이 있다.
- `run_*.txt`의 오류 수가 0이다.
- `MANIFEST_OK`(작업 뒤 `cd "$RUN/pkg/k9_knowhow_pkg" && sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK`).

## 중단 기준

- 호스트 불일치, SHA256 불일치, 기대 출력 불일치, 메모리 부족(OOM), 디스크 여유 20GB 미만, 시작 뒤 50분 초과.
- 사용자가 연구실에 다른 작업을 직접 지시하면 이 작업을 PID 파일(`logs/w029.pid`)로 끝내고 그때까지의 결과를 보고한다.
- 이 작업이 만든 프로세스만 끝낸다. 중단하면 그때까지의 `W029_files/`를 push하고 보고한다. 다시 시작하지 않는다.

## 보고

`final_k9map/lab/reports/W029.md`에 AGENTS.md 8절 항목(`ps`는 `comm`만)과 함께 다음을 넣는다. 해석은 노트북이 한다.

- `env_check.txt`, `w029_progress.txt`, `gain.txt`, `peak_speed.txt` 전문
- `pick_c8_r12-9.txt`, `pick_c89_r12-9.txt`, `pick_c8_r4-7.txt`, `pick_c89_r4-7.txt` 전문(없는 것은 없다고 적는다), `run_*.txt`의 오류 수
- `drivers.txt`(모델 이름, SHA256, 경로, 출처)와 저장소에 복사한 모델(`W029_files/models/SHA256SUMS`)
