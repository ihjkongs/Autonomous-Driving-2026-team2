# W033 — W032가 달린 SAC 모델을 지금 차 램프(4/7)·노드 상한 8.9·벽 4종으로 확인(평가만)

| 항목 | 값 |
|---|---|
| 작업 ID | W033 |
| 상태 | 승인(사용자 12/17 04:1x: "푸는거까지 다 봐야지. 나 이제 자리 비울거야 8시까지. 알아서자동으로 잘 돌아가게 해줘." 이 말을 **속도 상한을 푼 결과까지 보겠다**는 뜻으로 읽고, W028b의 가장 빠른 SAC 모델에 비어 있는 "지금 차 램프에서 상한 8.9" 칸을 채우는 평가 지시서를 낸 것은 노트북 Claude의 판단이다. 학습은 없다. 사용자가 연구실에 다른 작업을 직접 지시하면 그 작업이 먼저다) |
| 작성 | 노트북 Claude, 2026-12-17 07:12 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W028b의 잔차 SAC 모델 `P20`이 상한 10·램프 12/9에서 9.89초, 상한 8·램프 12/9에서 10.06초로 통과했다(둘 다 벽 4종 24/24, `A8`보다 0.23–0.30초 빠름). W028b는 상한 8.9를 램프 12/9에서만 재고, W031은 램프 4/7을 `A8`·`S6`·`A5`·`B8`로만 잰다. 그래서 SAC 모델에는 **지금 차 램프(가속 4, 감속 7)에서 상한 8.9** 값이 없다. W032가 달린 SAC 모델(= "`A8`보다 낫다"는 규칙을 넘은 모델)을 그 조건에서 `A8`·R21과 함께 잰다. 그런 모델이 없으면 아무것도 달리지 않고 바로 끝난다. 배포 코드는 바꾸지 않는다 |
| 코드 버전 | 커밋 **`d7cd3aead073984e11b80da2b85ea88dc9012b4a`**(`overlay_added` 79). `tools/w033.sh` SHA256 `071b6bfa508466db1ba5d43db2012f7f0cfafb6f6cbf62f8b0810b5ee7334c4e`, `overlay/files/src/f1tenth/mzK_w026.py` SHA256 `bec4231b4aa2e4289bd9fad66b0c0afa2024e17776dcd889ee7d52daaa1c0bde`(그대로), `overlay/files/src/f1tenth/mzK_w024.py` SHA256 `3b7d1fd5a2b24da06d29638ef938c9f26144c1835fabd1613a90379c9f428982`(그대로) |
| 입력(읽기만) | `lab/reports/W032_files/drivers.txt`(W032가 달린 모델의 이름·SHA256·연구실 경로. 스크립트가 SHA256을 다시 확인한다). 저장소 `lab/reports/W030_files/models/w030_cap8_ramp4-7_A8_sim_only.ts`(`c20313727372f25384b56bfb3069ec1243aef15e947ebfe1fb7e33902be7e7fd`), `deploy/models/final_out_R21_Oc5_S_r5.ts`(`583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344`). 전송 자료 `k9_knowhow_pkg_261210.tar.gz` |
| 조합 | 모터는 지금 차(`car`, 30A)만. 시뮬 차량 모델의 속도 제한 12m/s(`W26_VMAX=12`, W026·W029·W031과 같다). 램프 4/7. 노드 상한 8과 8.9 × 차량 3종(FN·FE·FC) × 벽 4종(`x`, `e`, `n`, `d`) × 시드 2 = 모델마다 상한별 24회. SAC 모델 최대 3개 + `refA8` + `refR21` = 최대 240회 |
| 시드 | 301989, 301990(새 시드). 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 시작 뒤 25분(스크립트 자체 예산 20분). 예상 4–5분. 시작 전 대기는 최대 360분 |
| 자원 상한 | 학습 없음, GPU는 추론만. 시뮬 워커 4(`WK=4`). 새 폴더 ≤ 1GB |
| 결과 경로 | `~/projects/final_k9map_runs/W033/out/w033/`, 보고 `final_k9map/lab/reports/W033.md`, 사본 `final_k9map/lab/reports/W033_files/` |

## 배경

- W028b(05:52:40 시작, 도는 중)의 혼자 주행 결과(30A 모터, 벽 4종 24회, 시뮬 `v_max` 8):

| 조건 | `P20`(`S3` + SAC) | `Plast` | `Qlast`(`A8` + SAC) | `Q20` | `A8` | R21 |
|---|---|---|---|---|---|---|
| 상한 10, 램프 12/9(07:02) | 9.89초, 8.6cm | 9.96초, 8.4cm | 10.03초, 7.7cm | 10.04초, 8.0cm | 10.19초, 8.1cm | 11.14초, 10.3cm |
| 상한 8, 램프 12/9(07:06) | 10.06초, 8.8cm | 10.08초, 9.7cm | 10.14초, 8.1cm | 10.15초, 7.9cm | 10.29초, 6.9cm | 11.15초, 10.6cm |

  - 위 칸은 모두 24/24 완주다. `B2` 위의 `R` 모델은 여유 0–4.4cm로 탈락했다.
- 상한 8·램프 4/7, 2대 주행, 상한 8.9(램프 12/9)는 이 지시서를 쓰는 시각에 아직 도는 중이다. 이 지시서의 대상은 그 결과로 W032가 정한다(이 지시서는 결과를 보지 않고 썼다).
- W029: `A8`의 상한 8 → 8.9 이득은 램프 4/7·벽 2종에서 0.19초, 램프 12/9·벽 4종에서 0.14초였다. W031이 램프 4/7·벽 4종으로 `A8`을 다시 잰다(시드 301985·301986). 이 작업의 `refA8`은 다른 시드로 잰 둘째 표본이다.

## 규칙(결과 전 고정)

- **대상:** `W032_files/drivers.txt`에 적힌 모델을 위에서부터 최대 3개(`NMAX=3`). 파일이 없거나 비어 있으면(W032가 "규칙을 넘은 모델 없음"으로 끝났을 때) 아무것도 달리지 않고 `W033_END no model …`으로 끝난다. 이것은 정상 종료다.
- **통과(`pass`):** 24회 모두 완주하고 최소 벽 여유 5cm 이상(W029·W030·W031과 같다).
- **`UNLOCK5 <모델> YES`:** 그 모델이 상한 8과 8.9를 모두 통과하고, 상한 8.9의 랩이 상한 8보다 0.10초 이상 빠르다. 아니면 `NO`.
- **`UNLOCK5CHOICE`:** `YES`인 모델 중 상한 8.9 랩이 가장 빠른 것. 없으면 `none`.
- **이 결과의 쓰임:** 속도 상한 8.9 해제를 나중에 검토할 때의 참고값이다. 실차 시험 모델 제안(`A8`을 1순위, W032의 `SACCAR`가 있으면 둘째 후보)은 이 결과로 바뀌지 않는다. `YES`여도 실차에 쓰려면 실행 도구 변경(사용자 승인)과 그 모델의 실차 상한 8 확인이 먼저다.
- 점검: R21은 상한 8과 8.9의 랩이 같아야 한다(±0.02초). 다르면 보고에 적는다.
- 연구실은 `deploy/`를 바꾸지 않고 모델을 등록하지 않는다. 나온 결과는 모두 `시뮬 전용, 실차 미검증`이다.

## 결과를 읽을 때의 전제(보고에 그대로 적는다)

- 실차는 명령 8m/s를 넘겨 달려 본 적이 없다. SAC 모델과 `A8`은 실차에서 한 번도 달리지 않았다.
- 시뮬에는 타이어 포화가 없고, 첫 굽이 벽 여유는 시뮬이 실차보다 10–20cm 크게 나온다. 실차 R21은 상한 8에서 첫 굽이를 빠른 통과 8번 중 5번 스쳤다.
- 혼자 주행만 본다. 2대 주행 시뮬은 노드 상한이 8로 고정이라 상한 8.9로는 재지 못한다.
- R21 위의 SAC 모델 `K0019m`은 다른 차와 60번 중 41번 닿았다(W024). SAC 모델의 2대 결과는 W028b의 `pick2_c8a.txt`·`pick2_c8b.txt`를 본다.

## 실행 순서

- **W032가 끝난 뒤에 돈다**(W028b → W031 → W032 → W033). 스크립트가 `W032_files/w032_progress.txt`의 `W032_END` 줄을 스스로 기다리므로 지금 띄워도 된다(기다리는 동안 CPU를 쓰지 않는다). **W028b·W031·W032는 건드리지 않는다.**
- W032가 `END` 줄 없이 죽었으면 `touch "$RUN/logs/GO"`로 대기를 끝낼 수 있다. 다른 학습·시뮬이 돌고 있지 않을 때만 쓴다. 그때 `W032_files/drivers.txt`가 없으면 이 작업은 아무것도 달리지 않고 끝난다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W033_sac_cap89_ramp47.md | cut -c1-60
git merge-base --is-ancestor d7cd3aead073984e11b80da2b85ea88dc9012b4a HEAD && echo COMMIT_OK
git diff --quiet d7cd3aead073984e11b80da2b85ea88dc9012b4a HEAD -- final_k9map/tools/w033.sh final_k9map/overlay/files/src/f1tenth/mzK_w026.py final_k9map/overlay/files/src/f1tenth/mzK_w024.py && echo CODE_SAME
sha256sum final_k9map/tools/w033.sh final_k9map/overlay/files/src/f1tenth/mzK_w026.py final_k9map/overlay/files/src/f1tenth/mzK_w024.py final_k9map/deploy/models/final_out_R21_Oc5_S_r5.ts final_k9map/lab/reports/W030_files/models/w030_cap8_ramp4-7_A8_sim_only.ts
bash final_k9map/tools/host_guard.sh
uptime
free -h
df -h ~ /mnt/c
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고 `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나오고, SHA256 다섯 개가 위 표와 같아야 한다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W033 d7cd3aead073984e11b80da2b85ea88dc9012b4a ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **79**여야 한다.

### 2. 환경 확인과 실행

```bash
export RUN=~/projects/final_k9map_runs/W033
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W033_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
W26_VMAX=12 W24_CAP=8.9 W24_RAMP=4,7 W24_ACT=car "$PY" mzK_w026.py check 2>&1 | tail -2 | tee "$RUN/logs/env_check.txt"
nohup bash "$TOOLS/w033.sh" > "$RUN/logs/w033_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w033.pid"
```

- 환경 확인은 다른 작업이 도는 동안 해도 된다(모델을 불러오지 않는 짧은 계산이다). 두 줄이 아래와 같아야 한다(W031의 환경 확인과 같은 줄이다). 다르면 시작하지 않고 보고한다. 첫 줄 끝의 `draw acc 3.01-6.99`는 난수 구현에 따라 끝자리가 0.01 다를 수 있다(이 작업은 그 값을 쓰지 않는다). `cap 8.9 ramp 4/7 act car`, `v_max 12 (package 8)`, `3.00 (package 0.00)`은 같아야 한다.

```text
W024_CHECK map FinalIsland_20261216_out cap 8.9 ramp 4/7 act car | guards left 0 | FN {"k": 1.09, "b": -0.0097, "Ku": 0.096, "s": 0.9588, "steer_delay": 1, "steer_tau": 0.04} loss None | walls d,e,n,x | LON {"acceleration": 3.3, "deceleration": 9.0, "delay": 0.04, "time_constant": 0.28} | draw acc 3.01-6.99 dec 7.50-9.50
W026_CHECK v_max 12 (package 8) | allowed acceleration at 8.5 m/s for a request of 3: 3.00 (package 0.00) | cap 8.9
```

- `lab/reports` 경로가 다르면 `export LR=…`를 준다.
- 진행은 `W033_files/w033_progress.txt`에서 본다. 줄 순서: `waiting` → `W033 start` → `MODELS` → `ALONE limit 8 ramp 4/7` → `ALONE limit 8.9 ramp 4/7` → `GAIN` → `W033_END`. 대상 모델이 없으면 `W033 start` 다음이 바로 `W033_END no model …`이다.
- `MODELS: file of … not found or changed, left out`이 나오면 그 모델 없이 그대로 진행하고 보고에 적는다.
- **push:** `W033_END` 줄이 나오면 `W033_files/`를 바로 커밋·push한다.
- `W033_END STOP …`이면 표시된 내용을 보고에 그대로 넣고 바로 push한다. 같은 ID로 다시 실행하지 않는다.

## 통과 기준

- `w033_progress.txt`가 `W033_END`로 끝난다(`STOP`이 아닌 줄).
- 대상 모델이 있었으면: `gain.txt`에 모델마다 `UNLOCK5 <모델> YES|NO` 줄과 `UNLOCK5CHOICE` 줄, `GAIN5 refA8`·`GAIN5 refR21` 줄이 있고 `run_*.txt`의 오류 수가 0이다.
- 대상 모델이 없었으면: `W033_END no model …` 한 줄이면 된다(통과).
- `MANIFEST_OK`(작업 뒤 `cd "$RUN/pkg/k9_knowhow_pkg" && sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK`).

## 중단 기준

- 호스트 불일치, SHA256 불일치, 기대 출력 불일치, 메모리 부족(OOM), 디스크 여유 20GB 미만, 시작 뒤 25분 초과.
- 사용자가 연구실에 다른 작업을 직접 지시하면 이 작업을 PID 파일(`logs/w033.pid`)로 끝내고 그때까지의 결과를 보고한다.
- 이 작업이 만든 프로세스만 끝낸다. 중단하면 그때까지의 `W033_files/`를 push하고 보고한다. 다시 시작하지 않는다.

## 보고

`final_k9map/lab/reports/W033.md`에 AGENTS.md 8절 항목(`ps`는 `comm`만)과 함께 다음을 넣는다. 해석은 노트북이 한다.

- `env_check.txt`, `w033_progress.txt`, `gain.txt`, `peak_speed.txt`, `drivers.txt` 전문
- `pick_c8_r4-7.txt`, `pick_c89_r4-7.txt` 전문, `run_*.txt`의 오류 수
- 상한 8.9에서 통과하지 못한 모델이 있으면 완주하지 못한 주행의 벽 종류와 위치(s)
