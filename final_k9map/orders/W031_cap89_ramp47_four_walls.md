# W031 — 지금 차 램프(4/7)에서 노드 상한 8.9를 벽 4종으로 확인(평가만)

| 항목 | 값 |
|---|---|
| 작업 ID | W031 |
| 상태 | 승인(사용자 12/17 04:1x: "푸는거까지 다 봐야지. 나 이제 자리 비울거야 8시까지. 알아서자동으로 잘 돌아가게 해줘." 이 말을 **속도 상한을 푼 결과까지 보겠다**는 뜻으로 읽고, W029가 벽 2종으로만 잰 칸을 벽 4종으로 채우는 평가 지시서를 낸 것은 노트북 Claude의 판단이다. 학습은 없다. 사용자가 연구실에 다른 작업을 직접 지시하면 그 작업이 먼저다) |
| 작성 | 노트북 Claude, 2026-12-17 05:58 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W029(05:51 끝)에서 노드 상한 8 → 8.9의 이득이 0.14–0.21초로 나왔다. 그런데 지금 차의 램프(가속 4, 감속 7)는 벽 2종(`x`, `e`) 12회로만 쟀다. 벽 2종으로 고른 모델이 벽 4종에서 뒤집힌 일이 세 번 있었다(`S3`, `B4`, `U2`). 실차 시험 후보(`A8`, `S6`, `A5`)가 램프 4/7·상한 8.9를 벽 4종에서도 버티는지 잰다. 배포 코드는 바꾸지 않는다 |
| 코드 버전 | 커밋 **`f2c2ce88c1a5083df1e2224f83606dd006cee6b6`**(`overlay_added` 79). `tools/w031.sh` SHA256 `cb97cdbc24400b52cc6e18a0d432d535ce0dc445efdf4b55b2f9e14936b6fd93`, `overlay/files/src/f1tenth/mzK_w026.py` SHA256 `bec4231b4aa2e4289bd9fad66b0c0afa2024e17776dcd889ee7d52daaa1c0bde`(그대로), `overlay/files/src/f1tenth/mzK_w024.py` SHA256 `3b7d1fd5a2b24da06d29638ef938c9f26144c1835fabd1613a90379c9f428982`(그대로) |
| 입력(읽기만) | 저장소 `lab/reports/W030_files/models/`의 `w030_cap8_ramp4-7_A8_sim_only.ts`(`c20313727372f25384b56bfb3069ec1243aef15e947ebfe1fb7e33902be7e7fd`), `w030_cap8_ramp4-7_S6_sim_only.ts`(`3621a0b04d4241ac308e9f3d4724cf93e9782061aa4e4f03fa1c3add02973a97`), `w030_cap8_ramp4-7_A5_sim_only.ts`(`3a8929aacbc55ed3f7cbdd3233ca49ac11c998bb302e832b35df6bb3b7764b39`). `deploy/models/final_out_R21_Oc5_S_r5.ts`(`583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344`). `B8`은 `lab/reports/W025_files/drivers.txt`에 적힌 연구실 경로(`45ce0a791f34f144524134e7b8acc2bc7bccd8b8fc0ccb34e451bdf83f431685`) |
| 조합 | 모터는 지금 차(`car`, 30A)만. 시뮬 차량 모델의 속도 제한 12m/s(`W26_VMAX=12`, W026·W029와 같다). 램프 4/7. 노드 상한 8과 8.9 × 차량 3종(FN·FE·FC) × 벽 4종(`x`, `e`, `n`, `d`) × 시드 2 = 모델마다 상한별 24회. 모델 5개(`A8`, `S6`, `A5`, `B8`, `refR21`)면 240회 |
| 시드 | 301985, 301986(새 시드). 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 시작 뒤 25분(스크립트 자체 예산 20분). 예상 4–5분. 시작 전 대기는 최대 360분 |
| 자원 상한 | 학습 없음, GPU는 추론만. 시뮬 워커 4(`WK=4`). 새 폴더 ≤ 1GB |
| 결과 경로 | `~/projects/final_k9map_runs/W031/out/w031/`, 보고 `final_k9map/lab/reports/W031.md`, 사본 `final_k9map/lab/reports/W031_files/` |

## 배경

- W029(05:38–05:51, 936회 오류 0), `v_max` 12:

| 램프 | 벽 | 모델 | 상한 8 | 상한 8.9 |
|---|---|---|---|---|
| 4/7 | 2종 12회 | `A8` | 10.42초, 12/12, 10.9cm | 10.23초, 12/12, 10.9cm |
| 4/7 | 2종 12회 | `A5` | 10.45초, 12/12, 10.2cm | 10.27초, 12/12, 10.2cm |
| 4/7 | 2종 12회 | `B8` | 10.40초, 12/12, 6.5cm | 10.19초, 12/12, 11.3cm(`UNLOCKCHOICE`) |
| 12/9 | 4종 24회 | `A8` | 10.30초, 24/24, 6.5cm | 10.16초, 24/24, 7.6cm(유일한 통과) |
| 12/9 | 4종 24회 | `A5` | 10.30초, 24/24, 5.9cm | 10.16초, 23/24, 3.7cm |
| 12/9 | 4종 24회 | `B8` | 10.27초, 24/24, 5.5cm | 10.04초, 20/24, 1.6cm |

- W030(05:26–05:37, 램프 4/7, 벽 4종 24회, `v_max` 8, 상한 8): `S6` 10.34초 6.3cm, `A8` 10.42초 6.9cm, `A5` 10.45초 8.7cm, R21 11.37초 11.7cm. 세 모델 모두 `CAR_OK`.
- 노트북은 W030 결과에 미리 정한 규칙을 적용해 `A8`을 실차 시험 모델로 제안했다(등록은 사용자 승인 대기, `review/W030_REVIEW.md`).
- `S6`은 W029의 대상이 아니어서 상한 8.9 값이 없다.

## 규칙(결과 전 고정)

- **통과(`pass`):** 24회 모두 완주하고 최소 벽 여유 5cm 이상(W029·W030과 같다).
- **`UNLOCK4 A8 YES`:** `A8`이 상한 8과 8.9를 모두 통과하고, 상한 8.9의 랩이 상한 8보다 0.10초 이상 빠르다. 아니면 `NO`.
- **`UNLOCK4CHOICE`:** 상한 8.9에서 통과한 것 중 랩이 가장 빠른 것(이름이 `ref`로 시작하는 것은 고르지 않는다).
- `YES`여도 실차에 쓰려면 실행 도구 변경(사용자 승인)과 실차 상한 8 확인이 먼저다. `NO`면 지금 차 램프에서는 상한을 풀 근거가 없다고 본다.
- 점검: R21은 상한 8과 8.9의 랩이 같아야 한다(±0.02초). 다르면 보고에 적는다.
- 연구실은 `deploy/`를 바꾸지 않고 모델을 등록하지 않는다. 나온 결과는 모두 `시뮬 전용, 실차 미검증`이다.

## 결과를 읽을 때의 전제(보고에 그대로 적는다)

- 실차는 명령 8m/s를 넘겨 달려 본 적이 없다. 새 모델은 실차에서 한 번도 달리지 않았다.
- 시뮬에는 타이어 포화가 없고, 첫 굽이 벽 여유는 시뮬이 실차보다 10–20cm 크게 나온다. 실차 R21은 상한 8에서 첫 굽이를 8번 중 5번 스쳤다.
- 혼자 주행만 본다. 2대 주행 시뮬은 노드 상한이 8로 고정이라 상한 8.9로는 재지 못한다.

## 실행 순서

- **W028b가 끝난 뒤에 돈다.** 스크립트가 `W028b_files/w028b_progress.txt`의 `W028b_END` 줄을 스스로 기다리므로 지금 띄워도 된다(기다리는 동안 CPU를 쓰지 않는다). **W028b는 건드리지 않는다.**
- W028b는 08:00(`END_AT`)에 스스로 끊으므로 이 작업은 늦어도 08:00쯤 시작한다.
- W028b가 `END` 줄 없이 죽었으면 `touch "$RUN/logs/GO"`로 대기를 끝낼 수 있다. 다른 학습·시뮬이 돌고 있지 않을 때만 쓴다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W031_cap89_ramp47_four_walls.md | cut -c1-60
git merge-base --is-ancestor f2c2ce88c1a5083df1e2224f83606dd006cee6b6 HEAD && echo COMMIT_OK
git diff --quiet f2c2ce88c1a5083df1e2224f83606dd006cee6b6 HEAD -- final_k9map/tools/w031.sh final_k9map/overlay/files/src/f1tenth/mzK_w026.py final_k9map/overlay/files/src/f1tenth/mzK_w024.py && echo CODE_SAME
sha256sum final_k9map/tools/w031.sh final_k9map/overlay/files/src/f1tenth/mzK_w026.py final_k9map/overlay/files/src/f1tenth/mzK_w024.py final_k9map/deploy/models/final_out_R21_Oc5_S_r5.ts final_k9map/lab/reports/W030_files/models/w030_cap8_ramp4-7_A8_sim_only.ts final_k9map/lab/reports/W030_files/models/w030_cap8_ramp4-7_S6_sim_only.ts final_k9map/lab/reports/W030_files/models/w030_cap8_ramp4-7_A5_sim_only.ts
bash final_k9map/tools/host_guard.sh
uptime
free -h
df -h ~ /mnt/c
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고 `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나오고, SHA256 일곱 개가 위 표와 같아야 한다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W031 f2c2ce88c1a5083df1e2224f83606dd006cee6b6 ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **79**여야 한다.

### 2. 환경 확인과 실행

```bash
export RUN=~/projects/final_k9map_runs/W031
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W031_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
W26_VMAX=12 W24_CAP=8.9 W24_RAMP=4,7 W24_ACT=car "$PY" mzK_w026.py check 2>&1 | tail -2 | tee "$RUN/logs/env_check.txt"
nohup bash "$TOOLS/w031.sh" > "$RUN/logs/w031_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w031.pid"
```

- 환경 확인은 W028b가 도는 동안 해도 된다(모델을 불러오지 않는 짧은 계산이다). 두 줄이 아래와 같아야 한다. 다르면 시작하지 않고 보고한다. 첫 줄 끝의 `draw acc 3.01-6.99`는 난수 구현에 따라 끝자리가 0.01 다를 수 있다(이 작업은 그 값을 쓰지 않는다). `cap 8.9 ramp 4/7 act car`, `v_max 12 (package 8)`, `3.00 (package 0.00)`은 같아야 한다.

```text
W024_CHECK map FinalIsland_20261216_out cap 8.9 ramp 4/7 act car | guards left 0 | FN {"k": 1.09, "b": -0.0097, "Ku": 0.096, "s": 0.9588, "steer_delay": 1, "steer_tau": 0.04} loss None | walls d,e,n,x | LON {"acceleration": 3.3, "deceleration": 9.0, "delay": 0.04, "time_constant": 0.28} | draw acc 3.01-6.99 dec 7.50-9.50
W026_CHECK v_max 12 (package 8) | allowed acceleration at 8.5 m/s for a request of 3: 3.00 (package 0.00) | cap 8.9
```

- `lab/reports` 경로가 다르면 `export LR=…`를 준다.
- 진행은 `W031_files/w031_progress.txt`에서 본다. 줄 순서: `waiting` → `W031 start` → `DRIVERS` → `ALONE limit 8 ramp 4/7` → `ALONE limit 8.9 ramp 4/7` → `GAIN` → `W031_END`.
- `DRIVERS B8 not found or changed, left out`이 나오면 `B8` 없이 그대로 진행하고 보고에 적는다.
- **push:** `W031_END` 줄이 나오면 `W031_files/`를 바로 커밋·push한다(사용자가 08:00에 돌아온다).
- `W031_END STOP …`이면 표시된 내용을 보고에 그대로 넣고 바로 push한다. 같은 ID로 다시 실행하지 않는다.

## 통과 기준

- `w031_progress.txt`가 `W031_END`로 끝난다(`STOP`이 아닌 줄).
- `gain.txt`에 `UNLOCK4 A8 YES` 또는 `UNLOCK4 A8 NO` 줄이 있고 `GAIN4 refR21` 줄이 있다.
- `run_*.txt`의 오류 수가 0이다.
- `MANIFEST_OK`(작업 뒤 `cd "$RUN/pkg/k9_knowhow_pkg" && sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK`).

## 중단 기준

- 호스트 불일치, SHA256 불일치, 기대 출력 불일치, 메모리 부족(OOM), 디스크 여유 20GB 미만, 시작 뒤 25분 초과.
- 사용자가 연구실에 다른 작업을 직접 지시하면 이 작업을 PID 파일(`logs/w031.pid`)로 끝내고 그때까지의 결과를 보고한다.
- 이 작업이 만든 프로세스만 끝낸다. 중단하면 그때까지의 `W031_files/`를 push하고 보고한다. 다시 시작하지 않는다.

## 보고

`final_k9map/lab/reports/W031.md`에 AGENTS.md 8절 항목(`ps`는 `comm`만)과 함께 다음을 넣는다. 해석은 노트북이 한다.

- `env_check.txt`, `w031_progress.txt`, `gain.txt`, `peak_speed.txt` 전문
- `pick_c8_r4-7.txt`, `pick_c89_r4-7.txt` 전문, `run_*.txt`의 오류 수
- 상한 8.9에서 통과하지 못한 모델이 있으면 완주하지 못한 주행의 벽 종류와 위치(s)
