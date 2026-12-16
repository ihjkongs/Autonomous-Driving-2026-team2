# W032 — W028b의 SAC 모델 중 A8보다 나은 것을 실차 시험 상한(6, 5)에서 확인(평가만, 해당 모델이 없으면 바로 끝)

| 항목 | 값 |
|---|---|
| 작업 ID | W032 |
| 상태 | 승인(사용자 12/17 03:5x: "일단 다 해봐 s3 랑 k0019이거 섞은것도 해본다고 했던거같은데", 04:1x: "푸는거까지 다 봐야지. 나 이제 자리 비울거야 8시까지. 알아서자동으로 잘 돌아가게 해줘." 이 말을 **SAC 결과가 좋으면 실차에 쓸 수 있는지까지 08:00 전에 보겠다**는 뜻으로 읽고 평가 지시서를 낸 것은 노트북 Claude의 판단이다. 학습은 없다. 사용자가 연구실에 다른 작업을 직접 지시하면 그 작업이 먼저다) |
| 작성 | 노트북 Claude, 2026-12-17 06:25 KST |
| 실행 호스트 | 연구실 WSL DESKTOP-G6LDQDH |
| 목적 | W028b는 SAC 모델을 상한 8(두 램프)과 2대 주행으로만 잰다. 실차 시험은 상한 5 → 6 순서로 한다. W028b 지시서의 "A8보다 낫다고 보는 기준"을 넘는 모델이 나오면, 그 모델이 지금 차 램프(4/7)의 상한 6·5·8을 벽 4종에서 버티는지와 `A8`보다 빠른지를 같은 주행 조건에서 잰다. **기준을 넘는 모델이 없으면 아무것도 달리지 않고 바로 끝난다.** 배포 코드는 바꾸지 않는다 |
| 코드 버전 | 커밋 **`31d8b3f98fd4b497b4299aeb193db3521db711cc`**(`overlay_added` 79). `tools/w032.sh` SHA256 `21b73ba5206d45954e089629ac2e3e17ae9bb10b091f712dacf041dd26c10e5d`, `overlay/files/src/f1tenth/mzK_w024.py` SHA256 `3b7d1fd5a2b24da06d29638ef938c9f26144c1835fabd1613a90379c9f428982`(그대로) |
| 입력(읽기만) | `lab/reports/W028b_files/`의 `pick_c8a.txt`, `pick_c8b.txt`, `pick2_c8a.txt`, `pick2_c8b.txt`, `drivers.txt`(W028b 실행 폴더의 SAC 모델 경로와 SHA256). 저장소 `lab/reports/W030_files/models/w030_cap8_ramp4-7_A8_sim_only.ts`(`c20313727372f25384b56bfb3069ec1243aef15e947ebfe1fb7e33902be7e7fd`), `deploy/models/final_out_R21_Oc5_S_r5.ts`(`583d4ffe8e3b062036d08262a52adb20e6d3b01e998a05e960482ef1697f6344`) |
| 조합 | 모터는 지금 차(`car`, 30A)만, 램프 4/7, 시뮬 차량 모델은 패키지 그대로(지면 8.0m/s 제한, W030과 같다). 노드 상한 6 → 5 → 8 순서, 차량 3종(FN·FE·FC) × 벽 4종(`x`, `e`, `n`, `d`) × 시드 2 = 모델마다 상한별 24회. 모델은 기준을 넘은 것(최대 3개) + `refA8` + `refR21` |
| 시드 | 301987, 301988(새 시드). 판정 시드 3099xx는 쓰지 않는다 |
| 시간 상한 | 시작 뒤 30분(스크립트 자체 예산 25분). 예상: 해당 모델이 없으면 1분 안, 있으면 6–8분. 시작 전 대기는 최대 360분 |
| 자원 상한 | 학습 없음, GPU는 추론만. 시뮬 워커 4(`WK=4`). 새 폴더 ≤ 1GB |
| 결과 경로 | `~/projects/final_k9map_runs/W032/out/w032/`, 보고 `final_k9map/lab/reports/W032.md`, 사본 `final_k9map/lab/reports/W032_files/` |

## 배경

- W028b(05:52:40 시작)는 `A8`·`B2`·`S3` 위에 잔차 SAC를 20분씩 얹고, 상한 10 → 상한 8(램프 12/9와 4/7, 벽 4종) → 2대 주행(상한 8) → 8m/s 제한을 푼 상한 8·8.9 순서로 평가한다. 상한 6·5는 재지 않는다.
- W030(05:37 끝, 램프 4/7, 벽 4종 24회): `A8` 상한 8 10.42초 6.9cm, 상한 6 11.35초 10.9cm, 상한 5 12.39초 10.9cm. R21 11.37 / 12.00 / 12.98초.
- 노트북은 `A8`을 실차 시험 모델로 제안해 두었다(등록은 사용자 승인 대기, `review/W030_REVIEW.md`). 실차에서 현실적인 상한은 6이다(실차 R21이 상한 8에서 첫 굽이를 8번 중 5번 스쳤고, 새 모델은 그 굽이에 더 빨리 들어간다).

## 규칙(결과 전 고정)

- **대상(`QUALIFY`):** W028b 지시서의 기준 그대로다. W028b의 결과 파일에서 읽는다.
  - 상한 8에서 두 램프 모두 혼자 통과(`pick_c8a.txt`와 `pick_c8b.txt`에서 `pass`)
  - 두 램프 모두 같은 파일의 `refA8`보다 랩이 0.05초 이상 빠르다
  - 2대 주행이 `OK`다(`pick2_c8a.txt`·`pick2_c8b.txt` 중 그 모델이 나온 줄이 모두 `OK`이고, 한 줄 이상 있다)
- 대상이 없으면 `W032_END no W028b model meets the rule … A8 stays`로 끝난다. W028b가 08:00에 스스로 끊겨 파일이 없을 때도 같다(`QUALMISSING` 줄에 없는 파일이 적힌다).
- 대상이 셋을 넘으면 램프 4/7 랩이 빠른 순서로 셋만 달린다(`NMAX`).
- **통과(`pass`):** 24회 모두 완주하고 최소 벽 여유 5cm 이상. **`LOW_OK`:** 상한 8·6·5 모두 통과.
- **`SACCAR`:** `LOW_OK`이고 상한 6에서 `refA8`보다 0.05초 이상 빠른 것 중 상한 6 랩이 가장 빠른 것. 없으면 `none`.
- **노트북이 결과를 쓰는 법(지금 정한다):** `SACCAR`가 `none`이면 제안은 `A8` 그대로다. `SACCAR`가 있으면 그 모델을 **둘째 실차 시험 후보**로 사용자에게 알린다. 첫 시험 모델은 `A8` 그대로 둔다(SAC 모델은 다른 차가 없는 환경에서 20분 학습했고, 평가가 W028b와 이 작업 한 번씩뿐이다. `A8`은 W024L·W025·W026·W029·W030에서 상한 10·8.9·8·6·5, 두 램프, 벽 4종의 평가를 통과했다).
- 연구실은 `deploy/`를 바꾸지 않고 모델을 등록하지 않는다. 나온 결과는 모두 `시뮬 전용, 실차 미검증`이다.

## 결과를 읽을 때의 전제(보고에 그대로 적는다)

- SAC 학습 환경에는 다른 차가 없다. 2대 주행은 W028b가 상한 8에서만 쟀다. 상한 6·5의 2대 주행은 재지 않는다(시뮬 2대 주행의 노드 상한이 8로 고정이다).
- 시뮬에는 타이어 포화가 없고, 첫 굽이 벽 여유는 시뮬이 실차보다 10–20cm 크게 나온다.
- 새 모델은 실차에서 한 번도 달리지 않았다. 실차에 쓰려면 모델 등록(사용자 승인)이 필요하다.

## 실행 순서

- **W028b → W031 → W032 순서다.** 스크립트가 `W028b_END`와 `W031_END` 줄을 스스로 기다리므로 지금 띄워도 된다(기다리는 동안 CPU를 쓰지 않는다). **W028b와 W031은 건드리지 않는다.**
- W031이 `END` 줄 없이 죽었으면 `export SKIP="W031"`을 주고 띄우거나, 이미 떠 있으면 `touch "$RUN/logs/GO"`로 대기를 끝낸다. 다른 학습·시뮬이 돌고 있지 않을 때만 쓴다.

## 실행 명령

### 0. 선행 조건

```bash
cd ~/projects/Autonomous-Driving-final-k9map
git pull --ff-only || git pull --rebase
grep -m1 '^| 상태 |' final_k9map/orders/W032_sac_low_limits.md | cut -c1-60
git merge-base --is-ancestor 31d8b3f98fd4b497b4299aeb193db3521db711cc HEAD && echo COMMIT_OK
git diff --quiet 31d8b3f98fd4b497b4299aeb193db3521db711cc HEAD -- final_k9map/tools/w032.sh final_k9map/overlay/files/src/f1tenth/mzK_w024.py && echo CODE_SAME
sha256sum final_k9map/tools/w032.sh final_k9map/overlay/files/src/f1tenth/mzK_w024.py final_k9map/deploy/models/final_out_R21_Oc5_S_r5.ts final_k9map/lab/reports/W030_files/models/w030_cap8_ramp4-7_A8_sim_only.ts
bash final_k9map/tools/host_guard.sh
uptime
free -h
df -h ~ /mnt/c
ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8
```

- 상태 줄이 `승인`으로 시작하고 `COMMIT_OK`, `CODE_SAME`, 호스트 `[OK]`가 나오고, SHA256 네 개가 위 표와 같아야 한다.

### 1. 실행 폴더

```bash
cd ~/projects/final_k9map_inputs
bash ~/projects/Autonomous-Driving-final-k9map/final_k9map/tools/stage_job.sh W032 31d8b3f98fd4b497b4299aeb193db3521db711cc ~/projects/final_k9map_inputs/k9_knowhow_pkg_261210.tar.gz
```

`overlay_added`가 **79**여야 한다.

### 2. 환경 확인과 실행

```bash
export RUN=~/projects/final_k9map_runs/W032
export TOOLS=~/projects/Autonomous-Driving-final-k9map/final_k9map/tools
export OUTF=~/projects/Autonomous-Driving-final-k9map/final_k9map/lab/reports/W032_files
export PY=$HOME/venv/final/bin/python
export WK=4
source "$RUN/pkg/k9_knowhow_pkg/files/env_pkg.sh"
export MZK_MAP=FinalIsland_20261216_out
export MZK_W=$RUN/out/dagger
mkdir -p "$MZK_W" "$OUTF"
cd "$SRC"
W24_CAP=6 W24_RAMP=4,7 W24_ACT=car "$PY" mzK_w024.py check 2>&1 | tail -1 | tee "$RUN/logs/env_check.txt"
nohup bash "$TOOLS/w032.sh" > "$RUN/logs/w032_stdout.txt" 2>&1 &
echo $! > "$RUN/logs/w032.pid"
```

- 환경 확인은 W028b가 도는 동안 해도 된다(짧은 계산이다). 한 줄이 아래와 같아야 한다. 다르면 시작하지 않고 보고한다. 줄 끝의 `draw acc 3.01-6.99`는 난수 구현에 따라 끝자리가 0.01 다를 수 있다(이 작업은 그 값을 쓰지 않는다). `cap 6 ramp 4/7 act car`와 `guards left 0`은 같아야 한다.

```text
W024_CHECK map FinalIsland_20261216_out cap 6 ramp 4/7 act car | guards left 0 | FN {"k": 1.09, "b": -0.0097, "Ku": 0.096, "s": 0.9588, "steer_delay": 1, "steer_tau": 0.04} loss None | walls d,e,n,x | LON {"acceleration": 3.3, "deceleration": 9.0, "delay": 0.04, "time_constant": 0.28} | draw acc 3.01-6.99 dec 7.50-9.50
```

- `lab/reports` 경로가 다르면 `export LR=…`를 준다.
- 진행은 `W032_files/w032_progress.txt`에서 본다. 줄 순서: `waiting` → `W032 start` → `QUALIFY` → (대상이 있을 때만) `MODELS` → `ALONE limit 6` → `ALONE limit 5` → `ALONE limit 8` → `W032_END`.
- `MODELS: file of … not found or changed, left out`이 나오면 그 모델 없이 그대로 진행하고 보고에 적는다.
- **push:** `W032_END` 줄이 나오면 `W032_files/`를 바로 커밋·push한다(사용자가 08:00에 돌아온다).
- `W032_END STOP …`이면 표시된 내용을 보고에 그대로 넣고 바로 push한다. 같은 ID로 다시 실행하지 않는다.

## 통과 기준

- `w032_progress.txt`가 `W032_END`로 끝난다(`STOP`이 아닌 줄). `no W028b model meets the rule`로 끝나는 것도 통과다.
- `qualify.txt`에 `QUALIFY` 줄이 있다. 대상이 있었으면 `low_table.txt`에 `SACCAR` 줄과 `LOW refA8` 줄이 있다.
- `run_*.txt`의 오류 수가 0이다(달린 경우).
- `MANIFEST_OK`(작업 뒤 `cd "$RUN/pkg/k9_knowhow_pkg" && sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST_OK`).

## 중단 기준

- 호스트 불일치, SHA256 불일치, 기대 출력 불일치, 메모리 부족(OOM), 디스크 여유 20GB 미만, 시작 뒤 30분 초과.
- 사용자가 연구실에 다른 작업을 직접 지시하면 이 작업을 PID 파일(`logs/w032.pid`)로 끝내고 그때까지의 결과를 보고한다.
- 이 작업이 만든 프로세스만 끝낸다. 중단하면 그때까지의 `W032_files/`를 push하고 보고한다. 다시 시작하지 않는다.

## 보고

`final_k9map/lab/reports/W032.md`에 AGENTS.md 8절 항목(`ps`는 `comm`만)과 함께 다음을 넣는다. 해석은 노트북이 한다.

- `env_check.txt`, `w032_progress.txt`, `qualify.txt` 전문
- 달렸으면 `low_table.txt`, `pick_L6.txt`, `pick_L5.txt`, `pick_L8.txt`, `drivers.txt` 전문과 `run_*.txt`의 오류 수, 저장소에 복사한 모델(`W032_files/models/SHA256SUMS`)
