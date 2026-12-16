# W030 — 지금 차 설정에서 실차 시험 후보 확인(램프 4/7, 상한 5·6·8, 평가만)

| 항목 | 값 |
|---|---|
| 작업 ID | W030 |
| 상태 | 승인(사용자 12/17 04:1x: "푸는거까지 다 봐야지. 나 이제 자리 비울거야 8시까지. 알아서자동으로 잘 돌아가게 해줘." 이 말을 **08:00에 돌아왔을 때 실차에 무엇을 먼저 올릴지 답이 준비돼 있어야 한다**는 뜻으로도 읽고 평가 지시서를 낸 것과, 이 작업을 W029·W028b보다 앞에 둔 것은 노트북 Claude의 판단이다. 학습은 없다. 모델 등록도 없다. 사용자가 연구실에 다른 작업을 직접 지시하면 그 작업이 먼저다) |
| 작성 | 노트북 Claude, 2026-12-17 04:46 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 실차는 지금 램프 4/7(가속 4, 감속 7)로 달리고, 새 모델은 상한 5 → 6 → 8 순서로 올려 시험한다. W025 조건 B(상한 8, 램프 4/7)에서 빠른 학생들이 그 조건 전부에서 버티는지, 다른 차와 깨끗한지를 같은 기준으로 한 표에 모은다. 배포 코드 변경이 없는 조건만 본다 |
| 코드 버전 | 커밋 **`8f11b6d4b409a8fea6d0eb35ad53425f12d0550c`**(`overlay_added` 79). `tools/w030.sh` SHA256 `93fb0ba14b00e5affb28b3f1cf43b86405d0a6ff007ff5efeda4a21eabdd50cf`, `overlay/files/src/f1tenth/mzK_w024.py` SHA256 `3b7d1fd5a2b24da06d29638ef938c9f26144c1835fabd1613a90379c9f428982`(그대로) |
| 입력(읽기만) | `lab/reports/W025_files/pick_B.txt`, `drivers.txt`(모델 경로와 SHA256). `lab/reports/W027_files/pick2_B.txt`(있으면 2대 주행 결과를 가져다 쓴다). 저장소 `deploy/models/final_out_R21_Oc5_S_r5.ts`(`583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344`) |
| 조합 | 모터는 지금 차(`car`, 30A)만. 램프 4/7. 혼자 주행은 상한 8, 6, 5 × 벽 4종. 2대 주행은 상한 8, 벽 `e` |
| 시드 | 혼자 301983, 301984(새 시드). 2대 301943, 301944(W024·W025·W027과 같다). 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 시작 뒤 45분(스크립트 자체 예산 40분). 예상 11–15분. 시작 전 대기는 최대 360분 |
| 자원 상한 | 학습 없음, GPU는 추론만. 시뮬 워커 4(`WK=4`). 새 폴더 ≤ 1GB |
| 결과 경로 | `~/projects/final_k9map_runs/W030/out/w030/`, 보고 `final_k9map/lab/reports/W030.md`, 사본 `final_k9map/lab/reports/W030_files/` |

## 배경

- W025(04:43 끝)가 지금 차의 노드 설정에서 W024 계열 25개를 혼자 달렸다. 조건 B(상한 8, 램프 4/7, 벽 2종 12회)에서 빠른 순서:

| 모델 | 랩 | 최소 벽 여유 | 비고 |
|---|---|---|---|
| `S6` | 10.32초 | 6.6cm | W025의 선택. 벽 4종 확인 24/24, 7.1cm. 2대 주행 미완주 12/60(R21 12/60) |
| `B2` | 10.33초 | 11.7cm | 벽 4종·2대 주행은 아직(2대는 W027이 달린다) |
| `B3` | 10.35초 | 7.4cm | |
| `S5` | 10.35초 | 8.1cm | |
| `K0019m` | 10.36초 | 11.4cm | W024에서 2대 주행 41/60 미완주 |
| `A8` | 10.42초 | 10.1cm | W024L의 선택(상한 10, 벽 4종 24/24). 램프 4/7의 2대 주행은 아직 |
| `A5` | 10.43초 | 10.3cm | |
| R21 | 11.70초 | 11.8cm | 실차 실측: 상한 8에서 11.72초 |

- 같은 조건에서 R21의 시뮬 랩(11.70초)이 실차 실측(상한 8에서 11.72초)과 맞는다. 그래서 이 조건의 시뮬 랩은 실차 랩의 예상값으로 쓸 만하다. 벽 여유는 그렇지 않다(시뮬이 첫 굽이에서 10–20cm 크게 나온다).
- W025의 램프 12/9 선택 `B4`는 벽 2종에서 7.0cm였으나 벽 4종 확인에서 0.0cm가 나왔다. 벽 2종 결과만으로 고르면 안 된다는 뜻이다. `S3`도 같았다(W024L).
- W025는 상한 6을 두 선택(`B4`, `S6`)에 대해서만, 상한 5는 재지 않았다. 실차 시험은 낮은 상한부터 시작하므로 후보마다 재 둔다.
- W027은 조건마다 빠른 5개만 2대 주행을 한다. 램프 4/7에서는 `S6`·`B2`·`B3`·`S5`·`K0019m`이고 `A8`·`A5`는 빠진다.

## 규칙(결과 전 고정)

- **후보:** W025 조건 B의 선택(`S6`)과, 조건 B에서 통과하고 최소 벽 여유가 10cm 이상인 학생 중 빠른 순서로 3개(`NCAND` 3, `MINCLR` 10). 지금 `pick_B.txt`로는 `B2`·`A8`·`A5`다. 잔차 SAC 모델(`K…`)은 넣지 않는다. 기준은 `refR21`.
- **혼자 통과(`pass`):** 차량 3종(FN·FE·FC) × 벽 4종(`x`, `e`, `n`, `d`) × 시드 2 = 24회 모두 완주하고 최소 벽 여유 5cm 이상. 상한 8, 6, 5에서 각각 본다.
- **2대 주행:** 상한 8, 램프 4/7, 벽 `e`, W024와 같은 세트(모델마다 60회). W027의 `pick2_B.txt`에 이미 있는 후보는 그 결과를 쓰고(같은 세트·시드·조건이다), 없는 후보만 R21과 함께 달린다. **깨끗함(`OK`):** 완주하지 못한 횟수가 같은 작업에서 달린 R21 이하다.
- **`CAR_OK`:** 상한 8·6·5 모두 혼자 통과하고 2대 주행이 `OK`다. 2대 주행을 못 했으면 `alone_only`다.
- **`CARCHOICE`:** `CAR_OK` 중 상한 8의 랩이 가장 빠른 것. **`CARSAFE`:** `CAR_OK` 중 상한 8의 최소 벽 여유가 가장 큰 것. 둘 다 없으면 `none`.
- 이 결과는 노트북이 사용자에게 실차 시험 후보를 제안할 때 쓴다. 연구실은 모델을 등록하지 않고 `deploy/`를 바꾸지 않는다. 나온 결과는 모두 `시뮬 전용, 실차 미검증`이다.

## 결과를 읽을 때의 전제(보고에 그대로 적는다)

- 시뮬에는 타이어 포화가 없고, 첫 굽이 벽 여유는 시뮬이 실차보다 10–20cm 크게 나온다. 실차에서 R21은 상한 8일 때 첫 굽이에서 8번 중 5번 스쳤다(상한 6은 접촉 0).
- 2대 주행 시뮬에는 노드의 근접 정지(전방 50°)가 들어 있다. 노드 상한은 8로 고정이다(상한 5·6의 2대 주행은 재지 않는다).
- 후보 모델은 최대 속도 10으로 학습했다. 실차에서는 노드가 상한으로 자른다(상한 8 이하에서 배포 코드 변경 없음, 모델 등록만 필요).

## 실행 순서

- 목표 순서: W026 → W027 → **W030** → W029 → W028b. 이 지시서가 W029·W028b 지시서의 "실행 순서"보다 우선한다.
- W030은 기본값 그대로 띄운다(W024L·W025·W026·W027의 `END` 줄을 기다린다).
- **W029는 W030 뒤에 돌게 띄운다.** W029 지시서의 2번 명령 묶음에서 `nohup` 줄 앞에 아래 한 줄을 넣는다.

```bash
export AHEAD="W024L W025 W026 W027 W030"
```

- W029를 이미 기본값으로 띄웠고 아직 시작 전(`w029_progress.txt`에 `W029 start` 줄 없음)이면: PID 파일(`~/projects/final_k9map_runs/W029/logs/w029.pid`)로 끝내고, 같은 실행 폴더에서 위 줄을 넣어 2번 명령 묶음을 다시 실행한다(`stage_job.sh`는 다시 하지 않는다). 기다리기만 했고 결과물이 없으므로 JOB_ID 재사용이 아니다. `w029_progress.txt`에 `waiting` 줄이 두 번 남는 것은 괜찮다.
- 그렇게 할 수 없으면 W029는 그대로 두고 W030을 맨 뒤에 띄운다: `export AHEAD="W024L W025 W026 W027 W029 W028b"`. 어느 쪽으로 했는지 `lab/STATE.md`와 보고에 적는다.
- W028b는 바꿀 것이 없다(W029의 `END` 줄을 기다리므로 W030 → W029 뒤에 돈다).
- W028 정리(W028b 지시서 `0-a`)는 이 작업을 띄우기 전에 먼저 한다. W028이 이미 시작했으면 W030도 `export AHEAD="W024L W025 W026 W027 W028"`로 띄운다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W030_car_candidates.md | cut -c1-60
git merge-base --is-ancestor 8f11b6d4b409a8fea6d0eb35ad53425f12d0550c HEAD && echo COMMIT_OK
git diff --quiet 8f11b6d4b409a8fea6d0eb35ad53425f12d0550c HEAD -- final_k9map/tools/w030.sh final_k9map/overlay/files/src/f1tenth/mzK_w024.py && echo CODE_SAME
sha256sum final_k9map/tools/w030.sh final_k9map/overlay/files/src/f1tenth/mzK_w024.py final_k9map/deploy/models/final_out_R21_Oc5_S_r5.ts
bash final_k9map/tools/host_guard.sh
uptime
free -h
df -h ~ /mnt/c
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고 `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나오고, SHA256 세 개가 위 표와 같아야 한다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W030 8f11b6d4b409a8fea6d0eb35ad53425f12d0550c ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **79**여야 한다.

### 2. 환경 확인과 실행

```bash
export RUN=~/projects/final_k9map_runs/W030
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W030_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
W24_CAP=8 W24_RAMP=4,7 W24_ACT=car "$PY" mzK_w024.py check 2>&1 | tail -1 | tee "$RUN/logs/env_check.txt"
nohup bash "$TOOLS/w030.sh" > "$RUN/logs/w030_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w030.pid"
```

- 환경 확인 한 줄이 아래와 같아야 한다. 다르면 시작하지 않고 보고한다. 끝의 `draw acc 3.01-6.99`는 난수 구현에 따라 끝자리가 0.01 다를 수 있다(이 작업은 그 값을 쓰지 않는다). `cap 8 ramp 4/7 act car`, `guards left 0`, `walls d,e,n,x`, `LON`의 `"acceleration": 3.3`은 같아야 한다.

```text
W024_CHECK map FinalIsland_20261216_out cap 8 ramp 4/7 act car | guards left 0 | FN {"k": 1.09, "b": -0.0097, "Ku": 0.096, "s": 0.9588, "steer_delay": 1, "steer_tau": 0.04} loss None | walls d,e,n,x | LON {"acceleration": 3.3, "deceleration": 9.0, "delay": 0.04, "time_constant": 0.28} | draw acc 3.01-6.99 dec 7.50-9.50
```

- `lab/reports` 경로가 다르면 `export LR=…`를 준다.
- 진행은 `W030_files/w030_progress.txt`에서 본다. 줄 순서: `waiting` → `W030 start` → `CANDIDATES` → `ALONE limit 8` → `ALONE limit 6` → `ALONE limit 5` → `TWO` → `TABLE` → `W030_END`.
- `CANDIDATES` 줄은 `S6(W025_choice) B2(…) A8(…) A5(…)`여야 한다. 다르면 그대로 진행하고 보고에 적는다(`pick_B.txt`로 정한 규칙의 결과다).
- **중간 push(경기가 12/17 오전이다):** `ALONE limit 8` 줄과 `W030_END` 줄이 나올 때마다 `W030_files/`를 바로 커밋·push한다. `W030_files/models/`의 모델 파일(각 2.5MB)도 같이 push한다.
- `W030_END STOP …`이면 표시된 내용을 보고에 그대로 넣고 바로 push한다. 같은 ID로 다시 실행하지 않는다.

## 통과 기준

- `w030_progress.txt`가 `W030_END`로 끝난다(`STOP`이 아닌 줄).
- `car_table.txt`에 `refR21` 줄과 후보마다 한 줄, `CARCHOICE`·`CARSAFE` 줄이 있다.
- `run_*.txt`의 오류 수가 0이다.
- `MANIFEST_OK`(작업 뒤 `cd "$RUN/pkg/k9_knowhow_pkg" && sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK`).

## 중단 기준

- 호스트 불일치, SHA256 불일치, 기대 출력 불일치, 메모리 부족(OOM), 디스크 여유 20GB 미만, 시작 뒤 45분 초과.
- 사용자가 연구실에 다른 작업을 직접 지시하면 이 작업을 PID 파일(`logs/w030.pid`)로 끝내고 그때까지의 결과를 보고한다.
- 이 작업이 만든 프로세스만 끝낸다. 중단하면 그때까지의 `W030_files/`를 push하고 보고한다. 다시 시작하지 않는다.

## 보고

`final_k9map/lab/reports/W030.md`에 AGENTS.md 8절 항목(`ps`는 `comm`만)과 함께 다음을 넣는다. 해석은 노트북이 한다.

- W029를 어떻게 띄웠는지(처음부터 W030 뒤 / 끝내고 다시 띄움 / 그대로 두고 W030을 맨 뒤로)
- `env_check.txt`, `w030_progress.txt`, `car_table.txt`, `two_src.txt` 전문
- `pick_L8.txt`, `pick_L6.txt`, `pick_L5.txt` 전문, `run_*.txt`의 오류 수
- `drivers.txt`(모델 이름, SHA256, 경로, 후보가 된 이유)와 저장소에 복사한 모델(`W030_files/models/SHA256SUMS`)
