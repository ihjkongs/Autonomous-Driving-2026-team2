# W026 — 시뮬 차량 모델의 8m/s 제한을 풀고 다시 재기, 이어 학습

| 항목 | 값 |
|---|---|
| 작업 ID | W026 |
| 상태 | 승인(사용자 12/17 02:0x: "시뮬레이터가 8이상에서 못자르게 해야하는거 아닌가? 더 빠를수도 있자너", 01:43: "…시뮬레이션 상에서 어떻게든 9초~8초의 모델을 만들어봐. 학습은 연구실걸로 시키자." W024가 이 요청을 다 지키지 못했다. 차량 모델의 속도 제한 8.0m/s가 남아 있었다. 그것을 고쳐 다시 하는 작업이다) |
| 작성 | 노트북 Claude, 2026-12-17 03:28 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | 시뮬이 지면 속도 8.0m/s에서 가속을 끊지 않게 하고, (1) 교사 랩이 얼마나 줄어드는지, (2) 지금까지의 학생이 8m/s를 넘는 속도에서도 완주하는지 잰 뒤, (3) 그 조건에서 이어 학습한다. 실차 후보를 정하는 작업이 아니다 |
| 코드 버전 | 커밋 **`84570e7506f58d184c616f106d05389d7482203c`**(`overlay_added` **77**). `tools/w026.sh` SHA256 `3743dbbd073e122c10977ba1d8af1dfedd77a8833fee2117f4f5ad92cf5d19b7`, `overlay/files/src/f1tenth/mzK_w026.py` SHA256 `bec4231b4aa2e4289bd9fad66b0c0afa2024e17776dcd889ee7d52daaa1c0bde`(새 파일), `mzK_w024.py` SHA256 `3b7d1fd5a2b24da06d29638ef938c9f26144c1835fabd1613a90379c9f428982`(그대로) |
| 입력(읽기만) | 저장소 `deploy/models/final_out_R21_Oc5_S_r5.ts`(SHA256 `583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344`), 레이스라인 `w024_F.npz`(W024와 같음). 연구실 `~/projects/final_k9map_runs/W024/out/`의 `w024/cfg_dW.json`, 학생 `dW/ts/S_r3–8.ts`와 `dW/students/S_r3–8.pt`, `~/projects/final_k9map_runs/W024L/out/`의 학생 `dA`·`dB`(`ts/S_r2–8.ts`, `students/S_r2–8.pt`). 있는 것만 쓰고 SHA256을 `drivers.txt`에 적는다 |
| 조합 | 모터는 지금 차(`car`, 3.3m/s², 30A)만. 노드 상한 10, 램프 12/9. 차량 모델 `v_max` 8(패키지 값, W024가 달린 조건)과 12(제한 풀림) |
| 시드 | 교사 301961. 학생 선택 301961, 301962(W024·W024L과 같은 시드: 바로 비교). 확인 301969, 301970. 상한 8 확인 301965, 301966. DAgger `seed_base` 301990000. 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 시작 뒤 110분(스크립트 자체 예산 90분, 남은 시간이 40분보다 적으면 학습을 건너뛴다). 예상 35–50분. 시작 전 대기는 최대 240분 |
| 자원 상한 | 시뮬 워커 4(`WK=4`). 학습 프로세스 1개(DAgger, GPU ≤ 2.4GB). 새 폴더 ≤ 8GB |
| 결과 경로 | `~/projects/final_k9map_runs/W026/out/w026/`, 보고 `final_k9map/lab/reports/W026.md`, 사본 `final_k9map/lab/reports/W026_files/` |

## 배경

- **발견(노트북, 03:2x, W024 결과 파일에서):** W024는 노드 상한을 10으로 풀었지만 주행의 59–86%가 최고 지면 속도 8.00–8.01m/s에서 멈췄고 그보다 빠른 주행이 하나도 없다. 전류 상한을 올린 모터(`amp`)에서도 같다.
- **원인:** 패키지의 차량 모델 설정 `configs/task/dynamic.yaml`에 `v_max: 8.0`이 있다. 시뮬 엔진(`f1tenth_gym`의 `accl_constraints`)은 지면 속도가 `v_max` 이상이면 가속을 0으로 만든다. `mzK_w024.py`는 "cap above 8" 차단 세 곳과 교사의 코너 속도 표만 풀었다. 노트북이 "엔진은 8에서 자르지 않는다"고 본 것이 틀렸다.
- **영향:**
  - W024·W024L 결과는 "지면 속도 8.0m/s 이하"의 결과다. 실차의 노드 상한 8은 지면 약 7.67m/s(명령 × 0.96)이므로, **상한 8로 쓰는 경우(W025)는 영향이 없다.**
  - 시뮬의 "상한 10" 랩은 실차 노드 상한 약 8.3에 해당한다. 실차에서 노드 상한을 8.3보다 올려 쓰는 근거가 되지 못한다.
  - 계획 계산으로는 지금 모터에서 제한을 풀면 0.1초쯤 줄어든다(지면 상한 8.0 → 9.89초, 상한 10 → 9.78초, 직선 끝 약 9.4m/s).
- **고친 것:** 새 파일 `mzK_w026.py`가 `hj_collect_cnn_recovery_data.config_for`를 메모리에서 감싸 `v_max`를 `W26_VMAX`(12)로 바꾼다. 주행 함수 세 개가 이 함수를 호출할 때마다 불러오므로 모두 적용된다. 패키지 파일은 바꾸지 않는다. 나머지는 `mzK_w024.py` 그대로다.

## 규칙(결과 전 고정)

- **통과**(W024·W024L과 같다): 맞춘 차량 3종 × 벽 2종(`x`, `e`) × 시드의 모든 주행이 완주이고 최소 벽 여유가 5cm 이상이다. 랩은 차량 3종의 랩 중앙값 평균이다.
- **교사(T):** W024에서 통과한 여섯(`Ta00`·`Ta01`·`Ta02`·`Tb00`·`Tb01`·`Tb02`)을 `v_max` 8과 12에서 잰다. 학습용 교사는 `v_max` 12에서 통과하고 여유가 9cm 이상인 것 중 가장 빠른 것. 없으면 통과한 것 중 여유가 가장 큰 것. 통과가 없으면 학습을 건너뛴다.
- **기존 학생(S):** W024 `S3`–`S8`, W024L `A2`–`A8`·`B2`–`B8`를 `v_max` 12에서 잰다. 통과한 것 중 가장 빠른 것, 없으면 모두 완주한 것 중 여유가 가장 큰 것(`RELAXED`)을 학습 시작 모델로 쓴다. 그것도 없으면 `S3`.
- **이어 학습(D):** 위 시작 모델과 교사로 `v_max` 12, `car`만(`p_car` 1.0), 6회차 × 80에피소드. 나머지 설정은 W024 `cfg_dW.json`과 같다.
- **새 학생(U):** 2–6회차를 같은 벽·시드로 재고 같은 규칙으로 고른다(`pass` → `RELAXED` → `none`).
- 확인(새 시드와 벽 4종, 그리고 노드 상한 8)은 보고만 하고 선택에 쓰지 않는다. 이름이 `ref`로 시작하는 것은 고르지 않는다.
- `v_max` 12 교사 주행에서 8.05m/s를 넘는 주행이 하나도 없으면 제한이 풀리지 않은 것이므로 바로 멈춘다(`W026_END STOP`).
- 연구실은 `deploy/`를 바꾸지 않는다. 이 작업의 모델은 모두 `시뮬 전용, 실차 미검증`이다.

## 결과를 읽을 때의 전제(보고에 그대로 적는다)

- `v_max` 12 결과를 실차에서 쓰려면 모델 등록에 더해 노드 속도 상한 8 → 10(배포 코드 `final_profile.py`)과 램프 12/9가 필요하다. VESC ERPM 상한 30000은 8.96m/s다.
- 실차에서 8m/s를 넘겨 달린 기록이 없다. 시뮬의 조향·접지 모델을 맞춘 실차 자료는 바퀴 속도 6.7m/s 이하뿐이다. 시뮬에는 타이어 포화가 없고, 첫 굽이 벽 여유는 시뮬이 실차보다 10–20cm 크게 나온다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W026_vmax_unlocked.md | cut -c1-60
git merge-base --is-ancestor 84570e7506f58d184c616f106d05389d7482203c HEAD && echo COMMIT_OK
git diff --quiet 84570e7506f58d184c616f106d05389d7482203c HEAD -- final_k9map/tools/w026.sh final_k9map/overlay/files/src/f1tenth/mzK_w026.py final_k9map/overlay/files/src/f1tenth/mzK_w024.py && echo CODE_SAME
sha256sum final_k9map/tools/w026.sh final_k9map/overlay/files/src/f1tenth/mzK_w026.py final_k9map/overlay/files/src/f1tenth/mzK_w024.py final_k9map/deploy/models/final_out_R21_Oc5_S_r5.ts
bash final_k9map/tools/host_guard.sh
uptime
free -h
df -h ~ /mnt/c
nvidia-smi --query-gpu=memory.used,memory.total,temperature.gpu --format=csv
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고 `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나오고, SHA256 네 개가 위 표와 같아야 한다.
- **03:4x 추가(시작 전 수정): `orders/W027_two_car_cap8.md`가 있으면 W027을 먼저 돌리고 이 작업은 `W027_END` 뒤에 시작한다.** 이미 이 작업의 스크립트를 띄웠으면 그대로 둔다(W027이 스스로 기다린다).
- 앞 작업이 돌고 있어도 실행 폴더를 만들고 시작해도 된다. 스크립트가 `W024_END`, `W024L_END`, `W025_END`가 진행 파일에 나올 때까지 기다린 뒤 시작한다(기다리는 동안 CPU를 쓰지 않는다).

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W026 84570e7506f58d184c616f106d05389d7482203c ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **77**이어야 한다.

### 2. 환경 확인과 실행

```bash
export RUN=~/projects/final_k9map_runs/W026
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W026_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
W26_VMAX=12 W24_CAP=10 W24_RAMP=12,9 W24_ACT=car "$PY" mzK_w026.py check 2>&1 | tail -2 | tee "$RUN/logs/env_check.txt"
W26_VMAX=8 W24_CAP=10 W24_RAMP=12,9 W24_ACT=car "$PY" mzK_w026.py check 2>&1 | tail -1 | tee -a "$RUN/logs/env_check.txt"
nohup bash "$TOOLS/w026.sh" > "$RUN/logs/w026_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w026.pid"
```

- 환경 확인 세 줄이 아래와 같아야 한다(노트북에서 같은 코드로 확인, 주행 없음). 다르면 시작하지 않고 보고한다.

```text
W024_CHECK map FinalIsland_20261216_out cap 10 ramp 12/9 act car | guards left 0 | FN {"k": 1.09, "b": -0.0097, "Ku": 0.096, "s": 0.9588, "steer_delay": 1, "steer_tau": 0.04} loss None | walls d,e,n,x | LON {"acceleration": 3.3, "deceleration": 9.0, "delay": 0.04, "time_constant": 0.28} | draw acc 3.01-6.99 dec 7.50-9.50
W026_CHECK v_max 12 (package 8) | allowed acceleration at 8.5 m/s for a request of 3: 3.00 (package 0.00) | cap 10
W026_CHECK v_max 8 (package 8) | allowed acceleration at 8.5 m/s for a request of 3: 0.00 (package 0.00) | cap 10
```

- 앞 작업이 취소됐으면 `export SKIP_W024L=1`이나 `export SKIP_W025=1`을 주고 시작한다. W024L 실행 폴더나 `lab/reports` 경로가 다르면 `export PL=…`, `export LR=…`를 준다.
- 진행은 `W026_files/w026_progress.txt`에서 본다. 줄 순서: `waiting` → `W026 start` → `CHECK` → `TEACHER` → `DRIVERS` → `STUDENT existing` → `DAGGER dU start` → `DAGGER dU end` → `STUDENT new` → `CONFIRM` → `NODE LIMIT 8` → `W026_END`.
- **중간 push(경기가 12/17 오전이다):** `TEACHER`, `STUDENT existing`, `STUDENT new`, `W026_END` 줄이 나올 때마다 `W026_files/`를 바로 커밋·push한다. 보고서 글은 `W026_END` 뒤에 쓴다.
- `W026_END STOP …`이면 표시된 파일의 오류를 보고에 그대로 넣고 바로 push한다. 같은 ID로 다시 실행하지 않는다.

## 통과 기준

- `w026_progress.txt`가 `W026_END`로 끝난다(`STOP`이 아닌 줄).
- `pick_T8.txt`, `pick_T12.txt`, `pick_S12.txt`가 있고 `peak_speed.txt`의 `PEAK T12` 줄에서 8.05m/s를 넘는 주행 비율이 0보다 크다.
- `MANIFEST_OK`(작업 뒤 `cd "$RUN/pkg/k9_knowhow_pkg" && sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK`).

## 중단 기준

- 호스트 불일치, SHA256 불일치, 기대 출력 불일치, 메모리 부족(OOM), GPU 메모리 부족, 디스크 여유 20GB 미만, 시작 뒤 110분 초과.
- 사용자가 연구실에 다른 작업을 직접 지시하면 이 작업을 PID 파일(`logs/w026.pid`, DAgger는 `out/dagger/dU/dagger.pid`)로 끝내고 그때까지의 결과를 보고한다.
- 이 작업이 만든 프로세스만 끝낸다. 중단하면 그때까지의 `W026_files/`를 push하고 보고한다. 다시 시작하지 않는다.

## 보고

`final_k9map/lab/reports/W026.md`에 AGENTS.md 8절 항목(`ps`는 `comm`만)과 함께 다음을 넣는다. 해석은 노트북이 한다.

- `env_check.txt`, `w026_progress.txt`, `peak_speed.txt`, `drivers.txt` 전문
- `pick_T8.txt`, `pick_T12.txt`, `pick_S12.txt`, `pick_U.txt`, `pick_CU.txt`, `pick_C8.txt` 전문(없는 것은 없다고 적는다)
- DAgger 라운드별 줄(`progress_dU.txt`), `dagger_dU_tail.txt`, `cfg_dU.json`
- 고른 모델 파일 이름과 SHA256(`W026_files/models/SHA256SUMS`)
