# W024 — 제한을 푼 조건에서 시뮬 최단 랩 모델(교사 재탐색 → DAgger → 잔차 SAC)

| 항목 | 값 |
|---|---|
| 작업 ID | W024 |
| 상태 | 승인(사용자 12/17 01:43: "지금까지의 데이터들을 이용하고, bc 및 가감속 최대 속도 상한에 얽매이지 말고, 논문을 조사하든 뭘 하든 해서 시도해볼만한 모든걸 적용해보고 시뮬레이션 상에서 어떻게든 9초~8초의 모델을 만들어봐. 학습은 연구실걸로 시키자.", 02:0x: "시뮬레이터가 8이상에서 못자르게 해야하는거 아닌가? 더 빠를수도 있자너") |
| 작성 | 노트북 Claude, 2026-12-17 02:1x KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 실차에 맞춘 시뮬에서 속도 상한·램프 제한·모방학습 한계를 풀었을 때 랩이 어디까지 줄어드는지 잰다. 결과마다 필요한 차 변경을 구분해 보고한다. 실차 후보를 정하는 작업이 아니다 |
| 코드 버전 | 커밋 **`97383804a8b60af3918b6a78043b95e96ad24c53`**(`overlay_added` 76). `tools/w024.sh` SHA256 `d2a8f85a41906ec785a72d426574cd014b07840d9210217a09ae12797204c033`, `overlay/files/src/f1tenth/mzK_w024.py` SHA256 `3b7d1fd5a2b24da06d29638ef938c9f26144c1835fabd1613a90379c9f428982` |
| 입력(읽기만) | 저장소 `rl/w024/R21_S_r5.pt`(SHA256 `52a96681611f5260a6add92b10cbf3bb66ab8c9fcfffc585159e9dd1b97439a3`), `deploy/models/final_out_R21_Oc5_S_r5.ts`(`583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344`), 레이스라인 `overlay/…/FinalIsland_20261216_out/w024_F.npz`(`fbe9e4939edb4ee2762a6fbb04d313958c2ca652a0cc35aeda4d87dda955161b`). 연구실 `~/projects/final_k9map_runs/W020/out/dagger/dSs/{students/S_r8.pt,ts/S_r8.ts}`(TS SHA256 `2f862b142992881e4856cf566218dbd825f9f15c67e3565d86c8f50ad56b41ff`, 없으면 지름길 단계만 건너뛴다), K 패키지의 SAC 설정 `.local/hj/disposable/261207/99d/sac/A7/cfg.json` |
| 조합 | 학습·평가 모두 상한 10 / 램프 12/9(노드 가속·감속 제한). 모터 두 가지: `car` 가속 3.3m/s²(지금 차), `amp` 6.5m/s²(VESC 모터 전류 상한을 올린 경우) |
| 시드 | 단독 평가 301961, 301962. 2대 301941, 301942. DAgger `seed_base` 301940000(외곽), 301950000(지름길). SAC 301780, 환경 301700–301939. 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 240분(스크립트 자체 예산 210분, 남은 시간이 모자라면 뒤 단계를 건너뛴다). 예상 150–190분 |
| 자원 상한 | 시뮬 워커 4(`WK=4`). 학습 프로세스는 한 번에 1개: DAgger(GPU ≤ 2.4GB) 또는 SAC(학습 1 + 환경 워커 3, GPU 2GB). 새 폴더 ≤ 15GB |
| 결과 경로 | `~/projects/final_k9map_runs/W024/out/w024/`, 보고 `final_k9map/lab/reports/W024.md`, 사본 `final_k9map/lab/reports/W024_files/` |

## 배경

- **지금:** 실차 R21은 11.7–11.8초다. 다른 팀은 9–10초다.
- **시뮬 차량 조건(W023b와 같다):** 조향 3종(`FN`·`FE`·`FC` = W023b의 N·E·C3), 지면 속도 = 명령 × 0.96(바퀴 0.94 × 지면/바퀴 1.02), 바퀴 감속 9, 시간 상수 0.28초, 지연 0.04초. 실차 다섯 주행의 랩을 평균 오차 0초로 재현한 조건이다.
- **계산상 한계(레이스라인 F, 지연 없는 계획 계산, 감속 9):**

| 속도 상한 | 지금 모터(3.3) | 전류 상한을 올린 모터(6.5) |
|---|---|---|
| 7.67(지금: 명령 8 × 0.96) | 9.95초 | 9.48초 |
| 8 | 9.89초 | 9.38초 |
| 10 | 9.78초 | 9.12초 |

  - 조향 `FC`(k 1.18, Ku 0.12) 기준이다. 실측 접지 한계(Ku 0.135)로는 각각 0.35–0.45초 느리다(10.30 / 10.17, 9.86 / 9.56).
  - 실제 모델은 이 계산보다 느리다(바퀴 지연, 벽 여유, 차량 편차).
- **지금까지 묶여 있던 것:**
  - 속도 상한 8: 시뮬 주행 함수가 8을 넘는 상한을 거부했고, 교사의 코너 속도표도 8에서 끝났다.
  - 노드 램프 제한 4/7.
  - 학생이 명령을 계획 속도의 1/1.035배로 내도록 학습됐다. 실차는 명령의 0.96배로 달리므로 계획보다 7% 느리다.
  - 모방학습만 써서 교사보다 빨라질 수 없다.

## 이 작업이 푸는 것(모두 실행 중 메모리에서만 바꾼다. 패키지 파일은 그대로다)

- 속도 상한 10: `mzK_opp.drive_opp`, `hj_sim99da.drive98`, `hj_env99da.Env97s.reset`의 `cap above 8` 검사 한 줄을 빼고, 교사 코너 속도표를 10까지 늘린다. 학생의 속도 출력 범위는 1–10이다.
- 램프 12/9: 명령은 사실상 램프 제한이 없다. 바퀴는 모터 한계(3.3 또는 6.5)로 제한된다.
- 교사: 계획 가속 3.3·6.5 × 계획 감속 5·7·8.5 × 접지 여유(계획 Ku × 1.0·0.92·0.85) 18종을 맞춘 차량에서 달려 고른다.
- DAgger: 맞춘 차량 중심의 무작위화(속도 배율 0.935–0.985). 교사가 속도 배율로 나눠 명령하므로 학생이 0.94 게인을 스스로 보정한다(ERPM 게인은 3350 그대로).
- 잔차 SAC(`hj_sac99da`, 보상 = 진행 거리): 고른 학생 위에 조향 ±0.12rad, 속도 −1.5…+2.0m/s 보정을 강화학습으로 얹는다. W013과 같은 설정이고 차량·제한만 위 조건이다.
- 지름길: 지름길 교사가 외곽 교사보다 0.15초 이상 빠르고 통과할 때만 학습한다.

## 규칙(결과 전 고정, `mzK_w024.pick`)

- 한 모터에서 **통과:** 맞춘 차량 3종 × 벽 2종 × 시드의 모든 주행이 완주이고 최소 벽 여유가 5cm 이상이다. 그 모터의 랩은 차량 3종의 랩 중앙값 평균이다.
- **점수:** 두 모터 랩의 평균. **`CHOICE`:** 두 모터 모두 통과한 것 중 점수가 가장 작은 것.
  - 학생·SAC는 그런 모델이 없으면 `car`만 통과한 것 중 가장 빠른 것(`ONLY_car`), 그다음 `amp`만(`ONLY_amp`).
  - 그래도 없으면 모든 주행을 완주한 것 중 여유가 가장 큰 것(`RELAXED`). 없으면 `none`.
- 이름이 `ref`로 시작하는 것(R21 등)은 비교 기준이며 고르지 않는다.
- 2대 주행(`TWO`)은 상한 8, 맞춘 차량에서 한 번 돌려 보고만 한다. 선택에는 쓰지 않는다.
- 연구실은 `deploy/`를 바꾸지 않는다. 이 작업의 모델은 모두 `시뮬 전용, 실차 미검증`이다.

## 결과를 읽을 때의 전제(보고에 그대로 적는다)

| 결과 | 실차에서 필요한 변경 |
|---|---|
| `car` 랩 | 모델 교체, 노드 속도 상한 8 → 10(배포 코드와 VESC ERPM 상한 30000 = 8.96m/s), 노드 램프 4/7 → 12/9 |
| `amp` 랩 | 위에 더해 VESC 모터 전류 상한(지금 30A) 상향 |
| 지름길 랩 | 위에 더해 지름길 주행 |

- 시뮬에는 타이어 포화가 없다. 램프 제한 없이 달린 11/10 기록에서는 VESC 과전류 차단이 있었다. 첫 굽이 벽 여유는 시뮬이 실차보다 10–20cm 크게 나온다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W024_unlocked_fastest.md | cut -c1-60
git merge-base --is-ancestor 97383804a8b60af3918b6a78043b95e96ad24c53 HEAD && echo COMMIT_OK
git diff --quiet 97383804a8b60af3918b6a78043b95e96ad24c53 HEAD -- final_k9map/tools/w024.sh final_k9map/overlay/files/src/f1tenth/mzK_w024.py && echo CODE_SAME
sha256sum final_k9map/tools/w024.sh final_k9map/overlay/files/src/f1tenth/mzK_w024.py final_k9map/rl/w024/R21_S_r5.pt final_k9map/deploy/models/final_out_R21_Oc5_S_r5.ts final_k9map/overlay/files/src/f1tenth/installation/maps/FinalIsland_20261216_out/w024_F.npz
sha256sum ~/projects/final_k9map_runs/W020/out/dagger/dSs/ts/S_r8.ts
ls -la ~/projects/final_k9map_runs/W020/out/dagger/dSs/students/S_r8.pt
bash final_k9map/tools/host_guard.sh
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=memory.used,memory.total,temperature.gpu --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고 `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나오고, SHA256 다섯 개가 위 표와 같아야 한다.
- W020 `S_r8` 두 파일이 없으면 그대로 진행한다(스크립트가 지름길 단계만 건너뛴다). 파일은 있는데 `S_r8.ts`의 SHA256이 표와 다르면 시작하지 않고 보고한다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W024 97383804a8b60af3918b6a78043b95e96ad24c53 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **76**이어야 한다.

### 2. 환경 확인과 실행

```bash
export RUN=~/projects/final_k9map_runs/W024
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W024_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
sha256sum ../../.local/hj/disposable/261207/99d/sac/A7/cfg.json | cut -c1-64 | tee "$RUN/logs/env_check.txt"
"$PY" mzK_w024.py check 2>&1 | tail -1 | tee -a "$RUN/logs/env_check.txt"
nohup bash "$TOOLS/w024.sh" > "$RUN/logs/w024_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w024.pid"
```

- 환경 확인 두 줄이 아래와 같아야 한다(노트북에서 같은 코드로 확인, 주행 없음). 다르면 시작하지 않고 보고한다.

```text
b994dc3bb0c0978b9dd63e1e1858cba9390b34e2e93b6a57c36bdbda24b79d52
W024_CHECK map FinalIsland_20261216_out cap 10 ramp 12/9 act car | guards left 0 | FN {"k": 1.09, "b": -0.0097, "Ku": 0.096, "s": 0.9588, "steer_delay": 1, "steer_tau": 0.04} loss None | walls d,e,n,x | LON {"acceleration": 3.3, "deceleration": 9.0, "delay": 0.04, "time_constant": 0.28} | draw acc 3.01-6.99 dec 7.50-9.50
```

- 진행은 `W024_files/w024_progress.txt`에서 본다. 줄 순서: `CHECK` → `SMOKE drive` → `SMOKE sac ok` → `TEACHER outer` → `TEACHER shortcut` → `ROUTES` → `DAGGER dW` → `STUDENT outer` → (`DAGGER dWs` → `STUDENT shortcut`) → `SAC start` → `SAC end` → `SAC …CHOICE` → `TWO` → `W024_END`.
- **중간 push(경기가 12/17 오전이다):** `TEACHER outer`, `STUDENT outer`, `SAC …CHOICE`, `W024_END` 줄이 나올 때마다 `W024_files/`를 바로 커밋·push한다. 보고서 글은 `W024_END` 뒤에 쓴다.
- `SMOKE sac ok 0`이면 SAC 단계만 건너뛰고 나머지는 계속된다. 멈추지 않는다. `sac_smoke.txt`를 보고에 넣는다.
- `W024_END STOP …`이면 `run_smoke_car.txt`·`run_smoke_amp.txt`(또는 표시된 파일)의 오류를 보고에 그대로 넣고 바로 push한다. 같은 ID로 다시 실행하지 않는다.

## 통과 기준

- `w024_progress.txt`가 `W024_END`로 끝난다(`STOP`이 아닌 줄).
- `pick_T.txt`와 `pick_S.txt`가 있고 `refR21`의 두 모터 랩이 들어 있다.
- `MANIFEST_OK`(작업 뒤 `cd "$RUN/pkg/k9_knowhow_pkg" && sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK`).

## 중단 기준

- 호스트 불일치, SHA256 불일치, 기대 출력 불일치, 메모리 부족(OOM), GPU 메모리 부족, 디스크 여유 20GB 미만, 240분 초과.
- 이 작업이 만든 프로세스만 PID 파일(`logs/w024.pid`, DAgger는 `out/dagger/<sub>/dagger.pid`)로 끝낸다. SAC는 `out/w024/sac/R/STOP` 파일을 만들면 스스로 끝난다.
- 중단하면 그때까지의 `W024_files/`를 push하고 보고한다. 다시 시작하지 않는다.

## 보고

`final_k9map/lab/reports/W024.md`에 AGENTS.md 8절 항목(`ps`는 `comm`만)과 함께 다음을 넣는다. 해석은 노트북이 한다.

- `env_check.txt`, `w024_progress.txt` 전문
- `pick_T.txt`, `pick_Tsc.txt`, `pick_S.txt`, `pick_Ssc.txt`, `pick_R.txt` 전문(없는 것은 없다고 적는다), `summary.txt`, `two.txt`
- DAgger 라운드별 줄(`progress_dW.txt`, `progress_dWs.txt`), `dagger_*_tail.txt`
- SAC: `sac_smoke.txt`, `sac_setup.txt`, `sac_curve.txt` 표, `sac_tail.txt`
- `W024_files/models/SHA256SUMS`와 각 모델이 어느 단계의 `CHOICE`인지(`ONLY_car`·`RELAXED` 표시 포함)
- 오류 수, 완주하지 못한 주행의 위치, 최대 GPU 메모리·RAM, 벽시계, 실행 폴더 크기
- 위 "결과를 읽을 때의 전제" 표
